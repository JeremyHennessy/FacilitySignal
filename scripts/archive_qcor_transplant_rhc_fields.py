"""Exact transplant/RHC private factual source archives, never public delivery.

Archive only the independently pinned workbook edition and 13 qualified fields.
Reconcile the earlier immutable reduced population without deduplication.
"""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import azure_national_archive as a
from build_combined import require, sha
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import regulatory_blob_delivery as delivery
from scripts import qualify_qcor_transplant_rhc_fields as q
from scripts.archive_qcor_asc_fields import write, read, row_digest, reduced_rows, compare_prior

ROOT = q.ROOT
QUALIFICATION_COMMIT = "617cdc3213f567e2ad962d6e9a43efe8a1a2b40f"
QUALIFICATION_RUN = 47348376499
PRIOR_RELEASE = "19256cba72fcd8dc6b09fc221a50d78be8b710d875c314ea8c373150131897b9"
PRIOR_PIN = ROOT / "research/regulatory_blob_delivery_opo_receipt_20261202.json"
SCOPE = ("Private exact source observations, not unique inspections, physical properties or current compliance. "
         "Preserve distinct source editions, normalized reported keys and explicit unknown states. "
         "No inferred survey authority, confirmed provider relationship, names, addresses, descriptions, "
         "narratives, correction or public approval.")
PINS = {
    "transplant": (145093976081, 15848059911, 1808,
        "b960245911614586adaf1f3c6ca89e4013357539adbaf937793fdfe911994054",
        "ce670c35444944a2bdd3e27a9748451ca16c75c6484f8d6fd3cbfff36bd8d674",
        "b4a1d7c4456b4d63d7cee21459397c645da8de2e2d2652cbf2ecfb6229d9439f", 4104336,
        "f49ce42129c40a448a0fa416493f1ed07aa2936e5967b84ca5e3d5178ba286ca",
        "dcffd132d3b6049c34db3b5e90db9dca145762b8cd81a5a4f45ba67ca6e28c32"),
    "rhc": (145093975594, 15847999741, 1764,
        "c84ebdb12c38a714a17b92651c1f9ed63c9473ec22b85e44c83e9a753bde0885",
        "97e25a1fab69e597df230ebe7baebc6ffdfa4bd4bbf58658431c0386754ef137",
        "a901d2f57afb6c73014b2d123e688b8539f12fee4d865d3e855346fe6aaa1c1a", 6933302,
        "7fa8e6866effb07a7754d316f1e67ea2a17a722cdd0034746796634d6d86f916",
        "a244fc130a7c34fb7f5119d5c3ff082ed3d3d8f7c890d51668b0aca309e2a63f"),
}


def key_for(family):
    require(family in PINS, "qualified source family")
    return "cms-qcor-" + family + "-structured-fields"


def proof(family):
    job, aid, size, zip_sha, json_sha, source_sha, source_bytes, projected, reduced = PINS[family]
    pin = json.loads((ROOT / ("research/qcor_" + family + "_field_recovery_receipt_20261204.json")).read_bytes())
    expected = pin["result"]
    old = q.prior(family)
    sid, page, endpoint, *_ = q.SPECS[family]
    require(pin["format_version"] == 1 and pin["status"] == "INDEPENDENT_ARTIFACT_RECONCILED"
            and pin["source_commit"] == QUALIFICATION_COMMIT and pin["workflow_run"] == QUALIFICATION_RUN
            and pin["job_id"] == job and pin["artifact"] == {"id": aid, "bytes": size, "sha256": zip_sha,
                "json_sha256": json_sha, "independently_rehashed": True, "log_json_byte_parity": True}
            and hashlib.sha256(a.encode(expected)).hexdigest() == json_sha,
            "exact independently downloaded qualification receipt")
    require(expected["status"] == "FIELD_RECOVERY_QUALIFIED" and expected["source_id"] == sid
            and expected["historical_archive"] == old and expected["same_historical_workbook"] is False
            and expected["source"]["sha256"] == source_sha and source_sha != old["sha256"]
            and expected["source"]["bytes"] == source_bytes and expected["source"]["url"] == q.BASE + endpoint
            and expected["source"]["report_url"] == q.BASE + page
            and expected["source_observations"] == old["source_observations"] and expected["blank_rows"] == 0
            and expected["header"] == list(q.HEADER) and expected["projected_fields"] == list(q.FIELDS)
            and expected["projected_rows_sha256"] == projected and expected["reduced_rows_sha256"] == reduced
            and expected["publisher_downloads"] == 1 and expected["reuse_review"] == "pending"
            and expected["source_authority_present"] is expected["correction_fields_present"] is expected["public_promotion"] is False
            and all(expected[k] == 0 for k in ("azure_writes", "confirmed_provider_links", "confirmed_property_links",
                  "names_addresses_narratives_retained", "retained_row_level_records")), "exact source edition and scope")
    return expected


def validate(rows, expected):
    require(len(rows) == expected["source_observations"] and row_digest(rows) == expected["projected_rows_sha256"]
            and row_digest(reduced_rows(rows)) == expected["reduced_rows_sha256"], "exact source projection digests")
    kinds, enriched, states, unknown = Counter(), Counter(), Counter(), Counter()
    statuses = {k: Counter() for k in ("reported_state", "survey_type", "tag_type")}
    literals = {k: Counter() for k in ("survey_type", "tag_type")}
    presence = {k: Counter() for k in q.FIELDS}
    providers, contexts, events = set(), set(), set()
    days = []
    for ordinal, row in enumerate(rows, 2):
        require(len(row) == len(q.FIELDS), "exact field scope")
        o, ident, event, day, st, ss, typ, ts, tag, tag_type, tts, kind, ek = row
        require(type(o) is int and o == ordinal and q.q.provider_key(ident) == ident
                and isinstance(event, str) and len(event) <= 32
                and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", event)
                and date.fromisoformat(day).isoformat() == day, "source ordinal, identifier, event and date")
        require(ss in {"qualified_postal_code", "missing", "unqualified_literal"}
                and ((q.state(st) == (st, ss)) if ss == "qualified_postal_code" else st is None),
                "reported jurisdiction state")
        for field, value, status, allowed in (("survey_type", typ, ts, q.SURVEYS),
                                              ("tag_type", tag_type, tts, q.TAG_TYPES)):
            require(status in {"recognized_literal", "missing", "unqualified_literal"}
                    and (q.category(value, allowed) == (value, status) if status == "recognized_literal" else value is None),
                    "typed source literal")
        require(tag is None or isinstance(tag, str) and re.fullmatch(r"[A-Z][0-9]{4}", tag), "source tag shape")
        legacy = ("memo" if (tag_type is not None and tag_type.strip().casefold() == "memo")
                  or (tag is not None and tag.endswith("0000")) else "nonmemo_tag" if tag else "no_tag_reported")
        require(kind == legacy and ek == q.enriched_kind(tag, tag_type, tts), "memo and unresolved kind semantics")
        for field, value, status in (("reported_state", st, ss), ("survey_type", typ, ts), ("tag_type", tag_type, tts)):
            statuses[field][status] += 1
            if status == "unqualified_literal":
                unknown[field] += 1
            if field in literals and value is not None:
                literals[field][value] += 1
        if st is not None:
            states[st] += 1
            contexts.add((ident, st))
        providers.add(ident)
        events.add((ident, event, day))
        days.append(day)
        kinds[kind] += 1
        enriched[ek] += 1
        for field, value in zip(q.FIELDS, row):
            presence[field]["null" if value is None else "retained"] += 1
    actual = {"source_observations": len(rows), "distinct_provider_keys": len(providers),
              "distinct_reported_ccn_state_contexts": len(contexts), "source_scoped_event_keys": len(events),
              "survey_date_min": min(days), "survey_date_max": max(days), "row_kinds": dict(kinds),
              "enriched_row_kinds": dict(enriched), "reported_state_counts": dict(states),
              "field_status": {k: dict(v) for k, v in statuses.items()},
              "recognized_literals": {k: dict(v) for k, v in literals.items()},
              "unqualified_literal_counts": dict(unknown),
              "field_presence": {k: dict(v) for k, v in presence.items()}}
    require(all(expected[k] == v for k, v in actual.items()), "independent full row and field populations")
    return actual


def old_rows(family, root):
    expected = q.prior(family)
    sid = expected["source_id"]
    pin = json.loads(PRIOR_PIN.read_bytes())
    require(pin["release"] == PRIOR_RELEASE and pin["prior_eight_zip_hashes_unchanged"] is True,
            "prior immutable reduced delivery pin")
    ds = delivery.RegulatoryAzure(os.environ)
    try:
        out = root / "prior-delivery"
        require(delivery.restore(ds, PRIOR_RELEASE, out) == pin["independent_restore"], "prior release readback")
    finally:
        ds.close()
    pack = out / "web/cms-qcor-extension"
    manifest = delivery.decode((pack / "manifest.json").read_bytes())
    source = manifest["sources"][sid]
    require(source["source_sha256"] == expected["sha256"]
            and source["expected"]["rows"] == expected["source_observations"], "prior exact source")
    rows = []
    for bucket, spec in manifest["shards"].items():
        if not bucket.startswith(sid + "-"):
            continue
        raw = (pack / "shards" / (bucket + ".json")).read_bytes()
        require(len(raw) == spec["bytes"] and hashlib.sha256(raw).hexdigest() == spec["sha256"],
                "prior shard identity")
        for ident, v in delivery.decode(raw)["records"].items():
            require(q.q.provider_key(ident) == ident, "prior identifier namespace")
            rows.extend((o, ident, event, day, kind) for o, event, day, kind in v["rows"])
    require(len(rows) == len({r[0] for r in rows}) == expected["source_observations"]
            and len({r[1] for r in rows}) == expected["provider_keys"]
            and len({r[1:4] for r in rows}) == expected["event_keys"], "prior source population")
    return sorted(rows)


def summary(rows, expected, prior):
    s = validate(rows, expected)
    s.update(stored_rows=len(rows), projected_rows_sha256=row_digest(rows),
             reduced_rows_sha256=row_digest(reduced_rows(rows)), projected_fields=list(q.FIELDS),
             historical_reduced_comparison=compare_prior(rows, prior),
             association_status="separate_registry_crosswalk_required",
             confirmed_provider_links=0, confirmed_property_links=0, names_addresses_narratives_retained=0,
             source_authority_present=False, correction_fields_present=False, public_promotion=False, limits=SCOPE)
    return s


def independent(store, national, root, family, expected, prior):
    key, digest = key_for(family), expected["source"]["sha256"]
    rec = storage.existing(store, key, digest)
    require(rec is not None and rec["base_receipt_sha256"] == national["receipt_sha256"],
            "immutable source archive lineage")
    pins = {r["path"]: r for r in rec["files"]}
    prefix = rec["payload_prefix"]
    db, ap = root / "restored.sqlite3", root / "restored-audit.json"
    ext.fetch_verified(store, prefix + "/projection.sqlite3", pins["projection.sqlite3"], db)
    ext.fetch_verified(store, prefix + "/audit.json", pins["audit.json"], ap)
    actual = summary(read(db), expected, prior)
    audit, pub = json.loads(ap.read_bytes()), rec["publisher"]
    require(actual == audit["summary"] == rec["summary"] and audit["publisher"] == pub
            and audit["projection_sha256"] == sha(db) and audit["projection_bytes"] == db.stat().st_size
            and all(pub[k] == expected["source"][k] for k in ("url", "report_url", "sha256", "bytes"))
            and pub["projected_rows_sha256"] == expected["projected_rows_sha256"]
            and pub["reduced_rows_sha256"] == expected["reduced_rows_sha256"]
            and pub["prior_delivery_release"] == PRIOR_RELEASE
            and pub["prior_workbook_sha256"] == expected["historical_archive"]["sha256"]
            and pub["qualification_run"] == QUALIFICATION_RUN and pub["qualification_job"] == PINS[family][0]
            and pub["source_workbook_retained"] is False and rec["reuse_review"] == "pending"
            and rec["public_promotion"] is False, "full independent projection and receipt equality")
    ext.unchanged(store, national)
    return rec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family", choices=sorted(PINS), required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--restore-only", action="store_true")
    args = p.parse_args()
    stage = "preflight"
    try:
        family = args.family
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT), "fresh isolated receipt")
        expected = proof(family)
        key, digest = key_for(family), expected["source"]["sha256"]
        a.run_key(os.environ)
        os.umask(0o077)
        store = storage.SourceAzure(os.environ)
        try:
            national = storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="qcor-exact-structured-") as td:
                root = Path(td)
                downloads = 0
                stage = "prior_delivery"
                prior = old_rows(family, root)
                if not args.restore_only and storage.existing(store, key, digest) is None:
                    require(not list(store.list(storage.prefix_for(key, digest) + "/files")),
                            "incomplete archive; no new download")
                    stage = "publisher_exact_edition"
                    path = root / "source.xlsx"
                    meta = q.acquire(family, path)
                    downloads = 1
                    require(all(meta[k] == expected["source"][k] for k in ("url", "report_url", "bytes", "sha256")),
                            "publisher edition drift; stop without retry")
                    stage = "exact_projection"
                    rows = []
                    result = q.qualify(family, path, rows.append)
                    require(all(result[k] == expected[k] for k in result), "exact qualification replay")
                    s = summary(rows, expected, prior)
                    db = root / "projection.sqlite3"
                    write(db, rows)
                    require(read(db) == rows, "local SQLite parity")
                    meta.update(kind=key, projected_rows_sha256=expected["projected_rows_sha256"],
                                reduced_rows_sha256=expected["reduced_rows_sha256"],
                                prior_workbook_sha256=expected["historical_archive"]["sha256"],
                                qualification_run=QUALIFICATION_RUN, qualification_job=PINS[family][0],
                                prior_delivery_release=PRIOR_RELEASE, source_workbook_retained=False,
                                source_use_scope="Minimal private factual projection; public reuse pending")
                    audit = {"publisher": meta, "summary": s, "projection_sha256": sha(db),
                             "projection_bytes": db.stat().st_size, "reuse_review": "pending"}
                    stage = "immutable_archive"
                    storage.publish(store, key, meta, db, audit, root, national)
                stage = "independent_restore"
                rec = independent(store, national, root, family, expected, prior)
            out = {"status": "PASS", "source_sha256": digest, "receipt": rec, "publisher_downloads": downloads,
                   "independent_sqlite_reconciliation": True, "public_promotion": False}
            with args.receipt.open("xb") as f:
                f.write(a.encode(out))
            print("FACILITYSIGNAL_TRANSPLANT_RHC_STRUCTURED_ARCHIVE", json.dumps(out, sort_keys=True), flush=True)
        finally:
            store.close()
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        p.exit(1, "Private structured archive stopped; " + json.dumps({"stage": stage,
               "type": type(exc).__name__, "locations": locations}) + "; no row values emitted.\n")


if __name__ == "__main__":
    main()
