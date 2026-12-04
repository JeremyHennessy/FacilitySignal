"""Exact FQHC/X-ray/PRTF/CORF private factual source archives, never public delivery.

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
from scripts import qualify_qcor_four_remaining_fields as q
from scripts.archive_qcor_asc_fields import write, read, row_digest, reduced_rows, compare_prior

ROOT = q.ROOT
QUALIFICATION_COMMIT = "d79b4976c808d2252a04c25e74154e165ba4775f"
QUALIFICATION_RUN = 47366979230
PRIOR_RELEASE = "19256cba72fcd8dc6b09fc221a50d78be8b710d875c314ea8c373150131897b9"
PRIOR_PIN = ROOT / "research/regulatory_blob_delivery_opo_receipt_20261202.json"
SCOPE = ("Private exact source observations, not unique inspections, physical properties or current compliance. "
         "Preserve distinct source editions, normalized reported keys and explicit unknown states. "
         "No inferred survey authority, confirmed provider relationship, names, addresses, descriptions, "
         "narratives, correction or public approval.")
PINS = {
    "fqhc": (145159310224, 15855719921, 1658, "29ab993c1bd72c59cb8d61300f7237cd1236845bee945b3857db5a4a771cc829", "24cff728c77f30b1025572ad1210e481eadc181a9e70ae46149b6112149ecbd3", "e96e1bbc5a31dfd0c7f4bb1a01551b29a3fa495738f343329106439cc01b819e", 343755, "703c1abb18aa14581e176244ddfda32b2622c5f5a37bd2ba102be1f3bbfef459", "8365fd0e23ab0889c9431433209069430c78e2675b6cc9e9600e2fcda2458784", 880),
    "xray": (145159309532, 15857961671, 1747, "6328afabf62b659dacce9b0ce8e268f9cf247bc6481d284455ebaa303f512c44", "d81e3164aaf61e4a444eec3cade89837fd6535b33532ca6f7324f29731c5eeb3", "061f46e09d55302c6b292333e2c77ccbfa64fb5dad9d3d2f964b5999e2aa0bef", 205734, "9f94a6d9c67a7cab741ee5d77fed3d3b2dec06fe57a9b6467f1a03b883695f13", "3148bdedd19b35c77f4f62953827a73b70962350df27eedadb4d312a48fd560f", 753),
    "prtf": (145159310132, 15856824581, 1741, "145f994c0731b67c95b1337d49ae84eee7a3f2f92e631e68aba1bcce4820d8f1", "fe8dbe1e352f036d8cb9ad45e274b3cb8ffd66d2af6375db0ebced789be80119", "b24915e23a743d130b1c0f315e949c8dd2f62b1d6f352e4c43f246505d8a8ba4", 2066149, "ca679b5556298d583f8847812997501f7b99da9a6c163633d7e262e4c858dd4a", "03e3ed9b50cc03775f57c991a409fc434d51a7556eeabc587d301266927bf79b", 3467),
    "corf": (145159310073, 15857946797, 1635, "48e2e2190f8bfc1cbb5ccf73e39429651331fed4c54661dfe4686ef03b9d7415", "3c270cbbd3f2c590312405a88a58e5ebb03fb7ef8e95e1d7d947c6841d7140bb", "40f1330f31b378b5e2b170678cc333a4f4f609ac8a73412076cbc73024afd254", 517229, "f1993f9520c69e4d267209afe3a6a79444467c115984bf487f7d12ebe4a95bd9", "880049a5d087881af74bc27f1c45e8e4fa543eb44b9e424efc24c59e15f7dd24", 1104),
}


def key_for(family):
    require(family in PINS, "qualified source family")
    return "cms-qcor-" + family + "-structured-fields"


def proof(family):
    job, aid, size, zip_sha, json_sha, source_sha, source_bytes, projected, reduced, source_rows = PINS[family]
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
            and expected["source_observations"] == source_rows and expected["blank_rows"] == 0
            and expected["header"] == list(q.HEADERS[family]) and expected["projected_fields"] == list(q.FIELDS)
            and expected["projected_rows_sha256"] == projected and expected["reduced_rows_sha256"] == reduced
            and expected["publisher_downloads"] == 1 and expected["reuse_review"] == "pending"
            and expected["source_authority_present"] is expected["correction_fields_present"] is expected["public_promotion"] is False
            and all(expected[k] == 0 for k in ("azure_writes", "confirmed_provider_links", "confirmed_property_links",
                  "names_addresses_narratives_retained", "retained_row_level_records")), "exact source edition and scope")
    return expected


def identifier_ok(family, ident):
    if family == "xray":
        return isinstance(ident, str) and re.fullmatch(r"[0-9]{2}X[0-9]{7}", ident) is not None
    return family in PINS and q.q.provider_key(ident) == ident


def validate(rows, expected, family):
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
        require(type(o) is int and o == ordinal and identifier_ok(family, ident)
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
            require(identifier_ok(family, ident), "prior identifier namespace")
            rows.extend((o, ident, event, day, kind) for o, event, day, kind in v["rows"])
    require(len(rows) == len({r[0] for r in rows}) == expected["source_observations"]
            and len({r[1] for r in rows}) == expected["provider_keys"]
            and len({r[1:4] for r in rows}) == expected["event_keys"], "prior source population")
    return sorted(rows)


def summary(rows, expected, prior, family):
    s = validate(rows, expected, family)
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
    actual = summary(read(db), expected, prior, family)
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
                    s = summary(rows, expected, prior, family)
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
            print("FACILITYSIGNAL_FOUR_QCOR_STRUCTURED_ARCHIVE", json.dumps(out, sort_keys=True), flush=True)
        finally:
            store.close()
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        p.exit(1, "Private structured archive stopped; " + json.dumps({"stage": stage,
               "type": type(exc).__name__, "http_status": getattr(exc, "code", None), "locations": locations}) + "; no row values emitted.\n")


if __name__ == "__main__":
    main()
