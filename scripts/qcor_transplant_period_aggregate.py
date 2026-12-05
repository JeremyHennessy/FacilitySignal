"""Aggregate-only historical context for the exact retained transplant projection.

No acquisition, publication, authority assignment, registry linkage, or Azure writes.
"""
import argparse
from collections import Counter
from datetime import date
import json
import os
from pathlib import Path
import tempfile

PERIODS = (
    ("pre_2013", "2010-01-12", "2012-12-31"),
    ("2013_to_sep_2018", "2013-01-01", "2018-09-30"),
    ("oct_to_dec_2018", "2018-10-01", "2018-12-31"),
    ("2019_onward", "2019-01-01", "2026-09-02"),
)
SOURCE = "b4a1d7c4456b4d63d7cee21459397c645da8de2e2d2652cbf2ecfb6229d9439f"
PROJECTION = "f49ce42129c40a448a0fa416493f1ed07aa2936e5967b84ca5e3d5178ba286ca"
RECEIPT = "7a4ce1439a6e6e99bd4fee20b2809da4c70dfcd13fb9accbcc1070ab7b132866"


def check(ok):
    if not ok:
        raise ValueError("transplant historical aggregate reconciliation failed")


def aggregate(rows):
    buckets = {name: {"rows": 0, "events": set(), "types": Counter(),
                      "status": Counter(), "kinds": Counter()}
               for name, _, _ in PERIODS}
    for ordinal, row in enumerate(rows, 2):
        check(len(row) == 13 and row[0] == ordinal)
        day = row[3]
        check(isinstance(day, str) and date.fromisoformat(day).isoformat() == day)
        hits = [name for name, start, end in PERIODS if start <= day <= end]
        check(len(hits) == 1)
        b = buckets[hits[0]]
        typ, status, kind = row[6], row[7], row[12]
        check((status == "recognized_literal" and typ in {"Standard", "Complaint"})
              or (status in {"missing", "unqualified_literal"} and typ is None))
        check(kind in {"memo", "nonmemo_tag", "unresolved_tag_kind"})
        b["rows"] += 1
        # Same key grain as the existing archive qualification; never output keys.
        b["events"].add((row[1], row[2], day))
        b["types"][typ if typ is not None else "not_retained"] += 1
        b["status"][status] += 1
        b["kinds"][kind] += 1
    result = []
    for name, start, end in PERIODS:
        b = buckets[name]
        check(all(sum(b[key].values()) == b["rows"] for key in ("types", "status", "kinds")))
        result.append({"period": name, "start": start, "end": end,
                       "source_observations": b["rows"], "source_scoped_event_keys": len(b["events"]),
                       "survey_type": dict(sorted(b["types"].items())),
                       "survey_type_status": dict(sorted(b["status"].items())),
                       "enriched_row_kind": dict(sorted(b["kinds"].items()))})
    check(sum(b["source_observations"] for b in result) == len(rows))
    return result


def totals(buckets, key):
    result = Counter()
    for bucket in buckets:
        result.update(bucket[key])
    return dict(result)


def reconcile(buckets, expected):
    check(sum(b["source_observations"] for b in buckets) == expected["source_observations"])
    check(sum(b["source_scoped_event_keys"] for b in buckets) == expected["source_scoped_event_keys"])
    check(totals(buckets, "survey_type_status") == expected["field_status"]["survey_type"])
    check(totals(buckets, "enriched_row_kind") == expected["enriched_row_kinds"])
    types = totals(buckets, "survey_type")
    missing = types.pop("not_retained", 0)
    check(types == expected["recognized_literals"]["survey_type"])
    check(missing == expected["field_presence"]["survey_type"].get("null", 0))


def restore_and_summarize(root):
    import azure_national_archive as a
    from build_combined import sha
    from scripts import archive_qcor_transplant_rhc_fields as archive
    from scripts import build_qcor_transplant_rhc_native_candidate as native

    pin, expected = native.proof("transplant")
    check(pin["source_sha256"] == SOURCE and expected["projected_rows_sha256"] == PROJECTION
          and native.PINS["transplant"][4] == RECEIPT and expected["source_observations"] == 6634
          and expected["survey_date_min"] == PERIODS[0][1] and expected["survey_date_max"] == PERIODS[-1][2])
    a.run_key(os.environ)
    os.umask(0o077)
    store = archive.storage.SourceAzure(os.environ)
    try:
        national = archive.storage.national_manifest(store)
        rec = archive.storage.existing(store, archive.key_for("transplant"), SOURCE)
        check(rec == pin and rec["base_receipt_sha256"] == national["receipt_sha256"]
              and rec["public_promotion"] is False and rec["reuse_review"] == "pending")
        pins = {r["path"]: r for r in rec["files"]}
        check(set(pins) == {"projection.sqlite3", "audit.json"})
        db, audit_path = root / "projection.sqlite3", root / "audit.json"
        archive.ext.fetch_verified(store, rec["payload_prefix"] + "/projection.sqlite3", pins["projection.sqlite3"], db)
        archive.ext.fetch_verified(store, rec["payload_prefix"] + "/audit.json", pins["audit.json"], audit_path)
        audit = json.loads(audit_path.read_bytes())
        check(audit["summary"] == rec["summary"] and audit["publisher"] == rec["publisher"]
              and audit["projection_sha256"] == sha(db) and audit["projection_bytes"] == db.stat().st_size
              and audit["reuse_review"] == "pending")
        rows = archive.read(db)
        actual = archive.validate(rows, expected)
        check(all(rec["summary"][key] == value for key, value in actual.items()))
        buckets = aggregate(rows)
        reconcile(buckets, actual)
        archive.ext.unchanged(store, national)
        return {"status": "HISTORICAL_PERIOD_AGGREGATE_RECONCILED", "source_sha256": SOURCE,
                "source_projection_sha256": PROJECTION, "private_archive_receipt_sha256": RECEIPT,
                "source_observations": len(rows), "source_scoped_event_keys": actual["source_scoped_event_keys"],
                "periods": buckets, "source_authority_present": False, "authority_assignment": False,
                "public_admission": "HOLD", "public_admitted_observations": 0, "public_promotion": False,
                "publisher_downloads": 0, "azure_writes": 0, "row_artifacts_uploaded": False,
                "scope": "Date bands are historical program context, not individual survey authority. Source observations and scoped event keys are not unique facilities or confirmed inspections."}
    finally:
        store.close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", required=True, type=Path)
    args = p.parse_args()
    try:
        from scripts import archive_qcor_transplant_rhc_fields as archive
        check(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(archive.ROOT))
        with tempfile.TemporaryDirectory(prefix="qcor-transplant-periods-") as td:
            result = restore_and_summarize(Path(td))
        with args.receipt.open("x", encoding="utf-8") as f:
            json.dump(result, f, sort_keys=True, indent=2)
            f.write("\n")
        print("FACILITYSIGNAL_TRANSPLANT_PERIOD_AGGREGATE", json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        p.exit(1, "Private aggregate stopped; " + json.dumps({"type": type(exc).__name__,
               "locations": locations}) + "; no source rows emitted.\n")


if __name__ == "__main__":
    main()
