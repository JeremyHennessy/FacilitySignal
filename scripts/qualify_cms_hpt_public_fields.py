"""Qualify an exact source-native HPT enforcement delivery candidate from private Blob.

The 2024-07-30 official CMS dictionary defines these seven fields as an
investigation case ID, institutional location fields, action and action date.
The catalog identifies this edition as public government works. Do not infer
date format, CCN, physical site, current compliance or penalty amounts.
No new publisher retrieval. No raw source file or private DB in the candidate.
"""
import argparse
import json
import os
import re
import tempfile
import unicodedata
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import azure_national_archive as a
from build_combined import require, sha, readonly
from scripts import archive_cms_hpt_enforcement as hpt

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "research/cms_hpt_enforcement_receipt_20261201.json"
SOURCE = "3f221b9685ce5181bda5a61d28c79ba982c3071004f82787543a74272510cee9"
DIRECTORY_MANIFEST = "fa392edb9108636fd4c2293147c7832fc5734759a6524bc2cdb321c8958c343b"
FIELDS = ["source_ordinal", "source_row_sha256", "case_id", "reported_hospital_name",
          "reported_address", "reported_city", "reported_state", "action", "action_date_raw",
          "action_category", "action_date_iso", "action_date_state", "directory_association",
          "directory_candidates"]
SCOPE = ("Historical hospital price transparency action observations, not unique penalties or current compliance. "
         "Case IDs are investigation identifiers; exact institutional directory candidates are not property matches. "
         "Raw action dates are preserved; ambiguous calendar dates are not normalized. Hospital-name layout whitespace is preserved in source strings and normalized only for display. No penalty amounts inferred.")
DATE_STATES = {"ambiguous", "both_same", "mdy_only"}


def pinned():
    e = hpt.hospital.decode(PIN.read_bytes())
    p, q = e["archive"], e["independent_readback"]
    require(p["status"] == q["status"] == "PASS" and p["receipt"] == q["receipt"]
            and p["source_sha256"] == q["source_sha256"] == SOURCE
            and q["publisher_downloads"] == 0 and q["independent_sqlite_reconciliation"] is True, "source receipt pin")
    r = p["receipt"]
    pub = r["publisher"]
    require(r["key"] == hpt.KEY and r["source_sha256"] == SOURCE and r["summary"]["stored_rows"] == hpt.EXPECTED
            and r["public_promotion"] is False and pub["version"] == hpt.VERSION
            and pub["license"] == "https://www.usa.gov/government-works" and pub["dictionary"] == hpt.DICTIONARY,
            "source edition and rights")
    return r


def source_meta(rec):
    p = rec["publisher"]
    return {"source_id": "FS-169", "source_key": hpt.KEY, "name": hpt.TITLE,
            "publisher_version": p["version"], "period": p["period"], "source_sha256": rec["source_sha256"],
            "source_url": p["url"], "source_capture": p["retrieved_at"], "license": p["license"],
            "dictionary": p["dictionary"], "fields": FIELDS}


def public_directories(root=ROOT):
    p = root / "web/public-directory/manifest.json"
    require(sha(p) == DIRECTORY_MANIFEST, "public directory manifest pin")
    states = set(hpt.hospital.decode(p.read_bytes())["jurisdictions"])
    require(len(states) == 56 and all(re.fullmatch(r"[A-Z]{2}", x) for x in states), "jurisdiction scope")
    docs = {}
    for family, (edition, count, digest) in hpt.hospital.DIRECTORIES.items():
        p = root / "web/public-directory" / (family + ".json")
        require(sha(p) == digest, "directory edition pin")
        doc = hpt.hospital.decode(p.read_bytes())
        require(doc["source"] == family and doc["release"] == edition
                and doc["row_count"] == count == len(doc["records"]), "directory population")
        docs[family] = doc
    return hpt.directory_map(docs), states


def unsafe_text_reasons(value):
    # Aggregate-only classification; no source values, row IDs, or inferred names.
    reasons = []
    if not value.strip(): reasons.append("blank")
    if len(value) > 512: reasons.append("length")
    controls = {ch for ch in value if unicodedata.category(ch).startswith("C")}
    if controls & {"\t", "\r", "\n"}: reasons.append("layout_control")
    if controls - {"\t", "\r", "\n"}: reasons.append("other_control")
    if re.search(r"(?i)https?://|www\.|mailto:", value): reasons.append("url_or_mailto")
    if "@" in value:
        residual = re.sub(r"(?<=\s)@(?=\s)", "", value)
        reasons.append("at_sign_other" if "@" in residual else "at_sign_spaced")
    if re.search(r"[<>]", value): reasons.append("angle_bracket")
    if re.search(r"(?i)\b(?:tel|phone|fax)\s*:", value): reasons.append("contact_label")
    return reasons


def unsafe_text(value):
    # Same fail-closed policy as the original field gate.
    return bool(unsafe_text_reasons(value))


def case_shape(value):
    if re.fullmatch(r"[0-9]+", value):
        return "digits"
    if re.fullmatch(r"[A-Za-z0-9]+", value):
        return "alphanumeric"
    if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._:/-]{0,79}", value):
        return "bounded_ascii_identifier"
    return "other"


def project(rows, directory, states, expected):
    """Rows are explicit source ordinals plus seven exact published values."""
    records = []
    groups = defaultdict(list)
    cases = defaultdict(set)
    row_hashes = set()
    violations = Counter()
    name_exception_reasons = Counter()
    name_layout_control_rows = 0
    case_shapes, date_shapes = Counter(), Counter()
    actions, date_states, associations, blank_fields = Counter(), Counter(), Counter(), Counter()
    lengths = {k: 0 for k in hpt.FIELDS}
    n = 0
    for n, item in enumerate(rows, 1):
        ordinal, *values = item
        require(ordinal == n and n <= expected and len(values) == len(hpt.FIELDS)
                and all(type(v) is str for v in values), "source ordinals and schema")
        case, name, address, city, raw_state, action, date = values
        for k, value in zip(hpt.FIELDS, values):
            lengths[k] = max(lengths[k], len(value))
            if not value.strip():
                blank_fields[k] += 1
        shape = case_shape(case)
        case_shapes[shape] += 1
        if shape == "other" or len(case) > 80 or unsafe_text(case):
            violations["case_id"] += 1
        for label, value in (("hospital_name", name), ("hospital_address", address), ("city", city)):
            reasons = unsafe_text_reasons(value)
            # Trusted readback 46746890984: the three name-only exceptions
            # were exclusively ASCII layout controls. Preserve raw strings
            # for the source digest; normalize only when rendering a name.
            name_layout_only = (label == "hospital_name"
                                and reasons == ["layout_control"]
                                and not unsafe_text(" ".join(value.split())))
            if name_layout_only:
                name_layout_control_rows += 1
            elif reasons:
                violations[label] += 1
                if label == "hospital_name":
                    name_exception_reasons.update(reasons)
        state = raw_state.strip().upper()
        if state not in states or unsafe_text(raw_state):
            violations["state"] += 1
        date_shapes["slash_numeric" if re.fullmatch(r"[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}", date.strip()) else "other"] += 1
        digest, category, iso, date_state, match_state, candidates = hpt.row_facts(tuple(values), directory)
        if category not in hpt.ACTIONS or unsafe_text(action):
            violations["action"] += 1
        if date_state not in DATE_STATES or unsafe_text(date):
            violations["action_date"] += 1
        cases[case].add((name, address, city, raw_state))
        row_hashes.add(digest)
        actions[category] += 1
        date_states[date_state] += 1
        associations[match_state] += 1
        record = [ordinal, digest, *values, category, iso, date_state, match_state, [list(x) for x in candidates]]
        records.append(record)
        groups[state].append(record)
    if expected == hpt.EXPECTED:
        require(name_layout_control_rows == 3, "pinned name layout-control count")
    require(n == expected == sum(actions.values()) == sum(date_states.values()) == sum(associations.values()), "source population")
    summary = {"stored_rows": n, "source_observations": n,
               "distinct_nonblank_case_ids": sum(bool(k.strip()) for k in cases),
               "exact_duplicate_row_excess": n-len(row_hashes),
               "blank_fields": dict(blank_fields), "action_categories": dict(actions),
               "action_date_states": dict(date_states), "directory_association_rows": dict(associations),
               "candidate_relationships": sum(len(r[-1]) for r in records), "canonical_properties_confirmed": 0,
               "case_ids_with_multiple_reported_location_tuples": sum(len(v)>1 for v in cases.values()),
               "case_id_shapes": dict(case_shapes), "action_date_literal_shapes": dict(date_shapes),
               "maximum_field_lengths": lengths, "public_field_domain_exceptions": dict(violations),
               "hospital_name_exception_reasons": dict(name_exception_reasons),
               "hospital_name_layout_control_rows": name_layout_control_rows,
               "jurisdiction_groups": len(groups)}
    return records, groups, summary


def reconcile_summary(summary, private):
    keys = ("stored_rows", "source_observations", "distinct_nonblank_case_ids", "exact_duplicate_row_excess",
            "blank_fields", "action_categories", "action_date_states", "directory_association_rows",
            "candidate_relationships", "canonical_properties_confirmed")
    require(all(summary[k] == private[k] for k in keys), "private/public source reconciliation")


def write_pack(out, meta, groups, summary):
    require(not out.exists() and not summary["public_field_domain_exceptions"], "qualified new candidate required")
    out.mkdir(mode=0o700)
    (out/"shards").mkdir(mode=0o700)
    manifest = {"format_version": 1, "source": meta, "scope": SCOPE,
                "directories": hpt.hospital.directory_meta(hpt.hospital.DIRECTORIES),
                "summary": summary, "shards": {}}
    for state, rows in sorted(groups.items()):
        require(re.fullmatch(r"[A-Z]{2}", state), "safe shard key")
        data = a.encode({"format_version": 1, "source_sha256": meta["source_sha256"], "state": state, "rows": rows})
        require(0 < len(data) <= 16*1024*1024, "shard bound")
        (out/"shards"/(state+".json")).write_bytes(data)
        manifest["shards"][state] = {"bytes": len(data), "sha256": hpt.hashlib.sha256(data).hexdigest(), "rows": len(rows)}
    (out/"manifest.json").write_bytes(a.encode(manifest))


def verify_pack(out, meta, private, directory, states, expected):
    require(out.is_dir() and not out.is_symlink() and {x.name for x in out.iterdir()} == {"manifest.json","shards"}, "pack scope")
    mp = out/"manifest.json"; sd=out/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(), "manifest and shard paths")
    m = hpt.hospital.decode(mp.read_bytes())
    require(set(m)=={"format_version","source","scope","directories","summary","shards"} and m["format_version"]==1
            and m["source"]==meta and m["scope"]==SCOPE and m["directories"]==hpt.hospital.directory_meta(hpt.hospital.DIRECTORIES),
            "exact source manifest")
    require(set(m["shards"]) <= states and {p.name for p in sd.iterdir()} == {s+".json" for s in m["shards"]}, "shard inventory")
    records = []
    for state, pin in sorted(m["shards"].items()):
        p=sd/(state+".json")
        require(set(pin)=={"bytes","sha256","rows"} and p.is_file() and not p.is_symlink()
                and 0<p.stat().st_size==pin["bytes"]<=16*1024*1024 and sha(p)==pin["sha256"], "shard pin")
        sh=hpt.hospital.decode(p.read_bytes())
        require(set(sh)=={"format_version","source_sha256","state","rows"} and sh["format_version"]==1
                and sh["source_sha256"]==meta["source_sha256"] and sh["state"]==state and len(sh["rows"])==pin["rows"], "shard structure")
        for row in sh["rows"]:
            require(type(row) is list and len(row)==len(FIELDS) and type(row[0]) is int
                    and isinstance(row[6],str) and row[6].strip().upper()==state,"row shape and jurisdiction")
            records.append(row)
    records.sort(key=lambda x:x[0])
    rebuilt, _, summary=project(([r[0], *r[2:9]] for r in records), directory, states, expected)
    reconcile_summary(summary, private)
    require(rebuilt==records and summary==m["summary"] and not summary["public_field_domain_exceptions"], "candidate independent record reconciliation")
    return {"status":"PASS", "manifest_sha256":sha(mp), "source_sha256":meta["source_sha256"],
            "source_rows":expected, "shards":len(m["shards"]), "summary":summary,
            "public_app_deployed":False, "azure_writes":0, "publisher_downloads":0}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build",type=Path); mode.add_argument("--verify",type=Path)
    p.add_argument("--receipt",type=Path)
    args=p.parse_args()
    try:
        rec=pinned(); meta=source_meta(rec); directory, states=public_directories()
        if args.verify:
            require(args.receipt is None,"verify only")
            result=verify_pack(args.verify,meta,rec["summary"],directory,states,hpt.EXPECTED)
            print("HPT_PUBLIC_CANDIDATE_RECHECK",json.dumps(result,sort_keys=True),flush=True)
            return
        require(args.receipt is not None and not args.receipt.exists() and not args.build.exists(),"fresh candidate outputs")
        a.run_key(os.environ)
        os.umask(0o077)
        store=hpt.storage.SourceAzure(os.environ)
        try:
            national=hpt.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hpt-public-candidate-") as td:
                root=Path(td)
                restored_directory=hpt.restore_directories(store,national,root)
                require(restored_directory==directory,"directory archive parity")
                actual=hpt.independent(store,national,root,SOURCE,directory)
                require(actual==rec,"exact private archive receipt")
                with closing(readonly(root/"restored.sqlite3")) as db:
                    _, groups, summary=project(db.execute("SELECT ordinal,case_id,hospital_name,hospital_address,city,state,action,action_date_raw FROM observations ORDER BY ordinal"),directory,states,hpt.EXPECTED)
                reconcile_summary(summary,rec["summary"])
                if summary["public_field_domain_exceptions"]:
                    result={"status":"BLOCKED_PUBLIC_FIELD_DOMAIN","source_sha256":SOURCE,"summary":summary,
                            "publisher_downloads":0,"azure_writes":0,"public_app_deployed":False}
                else:
                    write_pack(args.build,meta,groups,summary)
                    result=verify_pack(args.build,meta,rec["summary"],directory,states,hpt.EXPECTED)
                hpt.ext.unchanged(store,national)
        finally:
            store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("HPT_PUBLIC_FIELD_QUALIFICATION",json.dumps(result,sort_keys=True),flush=True)
        require(result["status"]=="PASS","public field domain requires further qualification")
    except Exception:
        p.exit(1,"HPT public-field candidate stopped; no publication or private source values emitted.\n")


if __name__=="__main__":
    main()
