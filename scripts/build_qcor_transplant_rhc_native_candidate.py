"""Private native factual packs for exact transplant/RHC source archives.

RHC: exact state and documented type-9 iQIES historical candidates only.
Transplant: program namespace retained, no host hospital crosswalk inferred.
No publisher requests, Azure writes, public row artifacts or public admission.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import azure_national_archive as a
from build_combined import require, sha
from scripts import archive_qcor_transplant_rhc_fields as archive
from scripts import regulatory_blob_delivery as delivery
from scripts import qualify_qcor_opo_linkage as registry_proof
from scripts import build_cms_certification_regulatory as cert
from scripts import enrich_qcor_hospice as prefix_reference
from scripts.qualify_cms_public_notice_linkage import RegistryLookup, CERT_PIN

ROOT = archive.ROOT
q = archive.q
FIELDS = q.FIELDS + ("registry_association_state", "registry_candidate_ordinal")
MAX_ROWS = 20000
MAX_SHARD = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
SOURCE_COMMIT = "66be7f8358713328eb3d4f59051e6f98a0b72404"
RUN = 47351166048
PINS = {
    "transplant": (145103910364, 145106233862, 15850089815, 15850404921,
                   "7a4ce1439a6e6e99bd4fee20b2809da4c70dfcd13fb9accbcc1070ab7b132866"),
    "rhc": (145103910394, 145106233789, 15850875186, 15849624275,
            "1a6981f2e7016049f6197c18e5a24441beeb48bc30a0f5fc6afc763bbe317525"),
}
SCOPES = {
    "transplant": ("Historical transplant source observations in their reported certification-number namespace; "
                   "documented 9800-series classification only. No registry or host hospital association without an authoritative "
                   "program-to-hospital crosswalk. No physical property, correction or current compliance. Public reuse pending."),
    "rhc": ("Historical RHC source observations; exact same-state reported identifier, documented state prefix and "
            "iQIES type-9 historical registry candidate only. No physical property, current certification, correction or compliance. "
            "No surveyor-authority inference. Public reuse pending."),
}
ASSOCIATION_STATES = {"unqualified_reported_state", "conflicting_source_states", "unqualified_source_prefix",
                      "source_prefix_state_conflict", "transplant_program_crosswalk_required", "unqualified_transplant_series",
                      "qies_namespace_collision", "no_iqies_candidate", "registry_state_mismatch",
                      "registry_type_mismatch", "iqies_rhc_registry_candidate"}


def proof(family):
    expected = archive.proof(family)
    aj, rj, aid, rid, digest = PINS[family]
    p = json.loads((ROOT / ("research/qcor_" + family + "_private_archive_receipt_20261204.json")).read_bytes())
    x, y = p["archive"], p["independent_readback"]
    r = x["receipt"]
    require(p["format_version"] == 1 and p["status"] == "INDEPENDENT_ARTIFACT_RECONCILED"
            and p["source_commit"] == SOURCE_COMMIT and p["workflow_run"] == RUN
            and p["jobs"] == {"qualify": 145103663931, "archive": aj, "readback": rj}
            and p["archive_artifact"]["id"] == aid and p["readback_artifact"]["id"] == rid
            and all(p[k] is True for k in ("all_jobs_pass", "independent_artifact_byte_rehash",
                "independent_receipt_parity", "independent_log_json_byte_parity", "independent_source_qualification_field_parity"))
            and hashlib.sha256(a.encode(x)).hexdigest() == p["archive_artifact"]["json_sha256"]
            and hashlib.sha256(a.encode(y)).hexdigest() == p["readback_artifact"]["json_sha256"]
            and x["status"] == y["status"] == "PASS" and x["publisher_downloads"] == 1 and y["publisher_downloads"] == 0
            and x["independent_sqlite_reconciliation"] is y["independent_sqlite_reconciliation"] is True
            and r == y["receipt"] and p["receipt_sha256"] == digest == hashlib.sha256(a.encode(r)).hexdigest()
            and r["key"] == archive.key_for(family) and r["status"] == "COMPLETE"
            and r["source_sha256"] == expected["source"]["sha256"]
            and r["summary"]["projected_rows_sha256"] == expected["projected_rows_sha256"]
            and r["summary"]["stored_rows"] == expected["source_observations"]
            and r["summary"]["projected_fields"] == list(q.FIELDS)
            and r["summary"]["source_authority_present"] is False
            and r["reuse_review"] == "pending" and p["public_promotion"] is x["public_promotion"] is y["public_promotion"] is r["public_promotion"] is False,
            "exact independently reconciled source archive")
    return r, expected


def rhc_type():
    d = registry_proof.read_pinned_json(registry_proof.DICTIONARY, registry_proof.DICT_BLOB)
    c = registry_proof.read_pinned_json(registry_proof.CROSSWALK, registry_proof.CROSSWALK_BLOB)
    matches = [x for x in d["mapping_sheets"]["M1"]["entries"] if x["label"] == "Rural Health Clinic"]
    fields = [x for x in c["fields"] if x["field"] == "prvdr_type_id"]
    require(d["source"]["sha256"] == "bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
            and c["source_dictionary_blob"] == registry_proof.DICT_BLOB and c["source_release"] == "2026 Q3"
            and len(matches) == len(fields) == 1 and matches[0]["code"] == "9" and fields[0]["mapping_reference"] == "M1",
            "documented RHC type mapping")
    return "9"


def classify(family, ident, state, status, contexts, lookup, prefixes):
    require(family in PINS, "source family")
    if status != "qualified_postal_code" or q.state(state) != (state, status):
        return "unqualified_reported_state", None
    if len(contexts[ident]) != 1:
        return "conflicting_source_states", None
    if ident[:2] not in prefixes:
        return "unqualified_source_prefix", None
    if prefixes[ident[:2]] != state:
        return "source_prefix_state_conflict", None
    if family == "transplant":
        if not re.fullmatch(r"[0-9]{4}", ident[2:]) or not 9800 <= int(ident[2:]) <= 9899:
            return "unqualified_transplant_series", None
        # CMS SOM 2062B.1: transplant CCN is not the host hospital CCN.
        # Never look up a guessed host, truncate or substitute identifiers.
        return "transplant_program_crosswalk_required", None
    if lookup.get("qies", ident) is not None:
        return "qies_namespace_collision", None
    item = lookup.get("iqies", ident)
    if item is None:
        return "no_iqies_candidate", None
    record = item["record"]
    if record[1] != state:
        return "registry_state_mismatch", None
    if not isinstance(record[2], str) or not record[2].isdigit() or str(int(record[2])) != "9":
        return "registry_type_mismatch", None
    require(type(record[0]) is int and 0 < record[0] <= cert.SOURCES["iqies"][1] + 1
            and item["directory_candidates"] == [], "exact historical registry row, no directory inference")
    return "iqies_rhc_registry_candidate", record[0]


def project(family, rows, lookup, prefixes):
    contexts = defaultdict(set)
    for ordinal, r in enumerate(rows, 2):
        require(len(r) == len(q.FIELDS) and r[0] == ordinal and q.q.provider_key(r[1]) == r[1]
                and q.state(r[4]) == (r[4], "qualified_postal_code") and r[5] == "qualified_postal_code",
                "exact source ordinal, identifier and reported state")
        contexts[r[1]].add(r[4])
    cache = {}
    out = []
    for r in rows:
        key = (r[1], r[4], r[5])
        if key not in cache:
            cache[key] = classify(family, *key, contexts, lookup, prefixes)
        out.append(list(r) + list(cache[key]))
    require(len(out) == len(rows), "full source population")
    return out


def summarize(family, rows, expected):
    require(len(rows) == expected, "population")
    states, kinds, surveys, associations = Counter(), Counter(), Counter(), Counter()
    presence = {k: Counter() for k in FIELDS}
    keys, matched = set(), set()
    h = hashlib.sha256()
    for ordinal, row in enumerate(rows, 2):
        require(len(row) == len(FIELDS) and row[0] == ordinal and q.state(row[4]) == (row[4], "qualified_postal_code"),
                "source ordinal and field inventory")
        state, candidate = row[13:]
        require(state in ASSOCIATION_STATES and (candidate is not None) == (state == "iqies_rhc_registry_candidate")
                and (candidate is None or (family == "rhc" and type(candidate) is int and 0 < candidate <= cert.SOURCES["iqies"][1] + 1)),
                "exact association state")
        require((family != "transplant" or state not in {"iqies_rhc_registry_candidate", "qies_namespace_collision",
                "no_iqies_candidate", "registry_state_mismatch", "registry_type_mismatch"}) and
                (family != "rhc" or state not in {"transplant_program_crosswalk_required", "unqualified_transplant_series"}),
                "source namespace boundary")
        states[row[4]] += 1
        kinds[row[12]] += 1
        surveys[row[7]] += 1
        associations[state] += 1
        keys.add(row[1])
        if candidate is not None:
            matched.add(candidate)
        for k, v in zip(FIELDS, row):
            presence[k]["null" if v is None else "retained"] += 1
        h.update(q.encoded(row) + b"\n")
    require(all(sum(v.values()) == expected for v in [states, kinds, surveys, associations, *presence.values()]),
            "all field populations")
    return {"source_observations": expected, "state_observations": dict(sorted(states.items())),
            "enriched_row_kinds": dict(sorted(kinds.items())), "survey_type_status": dict(sorted(surveys.items())),
            "registry_association_states": dict(sorted(associations.items())),
            "distinct_source_identifiers": len(keys), "distinct_registry_candidate_ordinals": len(matched),
            "field_presence": {k: dict(sorted(v.items())) for k, v in presence.items()},
            "projected_rows_sha256": h.hexdigest(),
            "original_projection_sha256": archive.row_digest([r[:len(q.FIELDS)] for r in rows])}


def chunks(rows):
    by_state = defaultdict(list)
    for row in rows:
        by_state[row[4]].append(row)
    for state, group in sorted(by_state.items()):
        for i in range(0, len(group), MAX_ROWS):
            yield f"{state}-{i // MAX_ROWS:03d}", state, group[i:i + MAX_ROWS]


def write_pack(family, root, meta, rows):
    require(not root.exists() and not root.is_symlink(), "fresh pack")
    root.mkdir(mode=0o700)
    (root / "shards").mkdir(mode=0o700)
    manifest = {"format_version": 1, "source": meta, "summary": summarize(family, rows, len(rows)), "shards": {}}
    total = 0
    for key, state, part in chunks(rows):
        raw = a.encode({"format_version": 1, "source_sha256": meta["source_sha256"], "state": state, "key": key, "rows": part})
        require(0 < len(raw) <= MAX_SHARD, "shard bound")
        total += len(raw)
        (root / "shards" / (key + ".json")).write_bytes(raw)
        manifest["shards"][key] = {"state": state, "rows": len(part), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    require(total <= MAX_TOTAL, "pack bound")
    (root / "manifest.json").write_bytes(a.encode(manifest))


def verify_pack(family, root, meta, expected):
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()} == {"manifest.json", "shards"}, "pack inventory")
    mp, sd = root / "manifest.json", root / "shards"
    require(mp.is_file() and not mp.is_symlink() and 0 < mp.stat().st_size <= 1024 * 1024
            and sd.is_dir() and not sd.is_symlink(), "manifest paths")
    m = delivery.decode(mp.read_bytes())
    summary = summarize(family, expected, len(expected))
    parts = {key: (state, part) for key, state, part in chunks(expected)}
    require(set(m) == {"format_version", "source", "summary", "shards"} and m["format_version"] == 1
            and m["source"] == meta and m["summary"] == summary and set(m["shards"]) == set(parts)
            and {p.name for p in sd.iterdir()} == {k + ".json" for k in parts}, "exact shard membership")
    rows = []
    total = 0
    for key, pin in sorted(m["shards"].items()):
        state, part = parts[key]
        f = sd / (key + ".json")
        require(re.fullmatch(r"[A-Z]{2}-[0-9]{3}", key) and q.state(state) == (state, "qualified_postal_code")
                and f.is_file() and not f.is_symlink() and set(pin) == {"state", "rows", "bytes", "sha256"}
                and pin["state"] == state and pin["rows"] == len(part) and 0 < f.stat().st_size == pin["bytes"] <= MAX_SHARD
                and sha(f) == pin["sha256"], "exact shard pin")
        doc = delivery.decode(f.read_bytes())
        require(doc == {"format_version": 1, "source_sha256": meta["source_sha256"], "state": state, "key": key, "rows": part},
                "every source field and association state")
        rows.extend(doc["rows"])
        total += pin["bytes"]
    rows.sort(key=lambda r: r[0])
    require(total <= MAX_TOTAL and rows == expected and summarize(family, rows, len(rows)) == summary, "full ordinal roundtrip")
    return {"status": family.upper() + "_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED", "manifest_sha256": sha(mp),
            "shards": len(m["shards"]), "shard_bytes": total, "summary": summary, "source_sha256": meta["source_sha256"],
            "source_observations": len(rows), "projected_fields": list(FIELDS), "publisher_downloads": 0, "azure_writes": 0,
            "retained_public_rows": 0, "row_artifacts_uploaded": False, "public_promotion": False, "scope": SCOPES[family]}


def build(family, root):
    pin, expected = proof(family)
    if family == "rhc":
        require(rhc_type() == "9", "historical type scope")
    a.run_key(os.environ)
    os.umask(0o077)
    store = archive.storage.SourceAzure(os.environ)
    try:
        national = archive.storage.national_manifest(store)
        prior = archive.old_rows(family, root)
        rec = archive.independent(store, national, root, family, expected, prior)
        require(rec == pin, "exact immutable archive replay")
        source = archive.read(root / "restored.sqlite3")
        lookup = RegistryLookup(pack=root / "prior-delivery/web/cms-certification") if family == "rhc" else None
        if lookup is not None:
            require(lookup.manifest["sources"]["iqies"]["source_sha256"] == cert.SOURCES["iqies"][0]
                    and lookup.manifest["sources"]["iqies"]["period"] == cert.PERIOD, "exact historical registry edition")
        rows = project(family, source, lookup, prefix_reference.codes())
        n = expected["source_observations"]
        s = summarize(family, rows, n)
        require(s["original_projection_sha256"] == expected["projected_rows_sha256"]
                and s["distinct_source_identifiers"] == expected["distinct_provider_keys"]
                and s["state_observations"] == expected["reported_state_counts"]
                and s["enriched_row_kinds"] == expected["enriched_row_kinds"]
                and s["survey_type_status"] == expected["field_status"]["survey_type"]
                and all(s["field_presence"][k] == expected["field_presence"][k] for k in q.FIELDS),
                "exact source and field counts")
        meta = {"source_id": expected["source_id"], "source_sha256": expected["source"]["sha256"],
                "report_url": expected["source"]["report_url"], "fields": list(FIELDS), "source_observations": n,
                "source_date_min": expected["survey_date_min"], "source_date_max": expected["survey_date_max"],
                "private_archive_receipt_sha256": PINS[family][4], "source_projection_sha256": expected["projected_rows_sha256"],
                "certification_period": cert.PERIOD if lookup is not None else None,
                "certification_manifest_sha256": CERT_PIN if lookup is not None else None,
                "registry_type": "9" if lookup is not None else None,
                "publication_status": "CANDIDATE_NOT_APPROVED", "scope": SCOPES[family]}
        pack = root / "native-candidate"
        write_pack(family, pack, meta, rows)
        result = verify_pack(family, pack, meta, rows)
        archive.ext.unchanged(store, national)
        return pack, result
    finally:
        store.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family", required=True, choices=sorted(PINS))
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT), "fresh isolated receipt")
        with tempfile.TemporaryDirectory(prefix="qcor-native-factual-") as td:
            _, result = build(args.family, Path(td))
        with args.receipt.open("xb") as f:
            f.write(a.encode(result))
        print("FACILITYSIGNAL_TRANSPLANT_RHC_NATIVE_CANDIDATE", json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        p.exit(1, "Native factual candidate stopped; " + json.dumps({"type": type(exc).__name__,
               "locations": locations}) + "; no source rows emitted.\n")


if __name__ == "__main__":
    main()
