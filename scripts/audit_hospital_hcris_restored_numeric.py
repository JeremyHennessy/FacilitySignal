"""Offline aggregate-only audit of the already-retained hospital FY2024 archive.

Inputs must be restored by a separately authorized read-only operation.
No network, Azure credentials, downloads, publication or row-level output.
Run from this checkout: python scripts/audit_hospital_hcris_restored_numeric.py
    --restored DIRECTORY --receipt PRIVATE_OUTPUT.json
DIRECTORY contains one subdirectory per exact inventory key, with projection.sqlite3.
"""
import argparse
from collections import Counter
from contextlib import closing
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "291749abb7dca4d20aa93e7a5f6c560c4052206a626b8755963a7891b0dc8af2"
PARENT = "hcris-hospital-2024-index"
TOTAL = 19440697


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def pinned_json(path, blob):
    raw = path.read_bytes()
    require(hashlib.sha1(("blob %d\0" % len(raw)).encode() + raw).hexdigest() == blob,
            "repository JSON pin mismatch")
    return json.loads(raw)


def open_db(root, pin):
    path = root / pin["key"] / "projection.sqlite3"
    expected = next(f for f in pin["files"] if f["path"] == "projection.sqlite3")
    require(path.is_file() and path.stat().st_size == expected["bytes"]
            and digest(path) == expected["sha256"], "restored database pin mismatch")
    require(not any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal")),
            "unexpected SQLite sidecar")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity")
    except Exception:
        db.close()
        raise
    return db


def state(value):
    if value == "":
        return "blank", None
    require(bool(re.fullmatch(r"[+-]?(?:[0-9]{1,30}(?:\.[0-9]{0,12})?|\.[0-9]{1,12})", value)),
            "unexpected value syntax")
    n = Decimal(value)
    return ("zero" if n == 0 else "positive" if n > 0 else "negative"), n


def audit(restored):
    inv = pinned_json(ROOT / "research/azure_archive_inventory_20261126.json",
                      "1b788ddeb02810d829e781aead0951f52b5e6c2e")
    cross = pinned_json(ROOT / "research/hcris_direct_measure_crosswalk_20261126.json",
                        "7dba1fe969c1e0b7d9e82345175dd8e65c4bc3a7")["forms"]["hospital"]
    companion = ROOT / "web/hcris-capacity/hospital.json"
    require(digest(companion) == "48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5",
            "identity companion pin")
    rows = json.loads(companion.read_bytes())["records"]
    eligible = {r["report_key"]: r["measures"]["available_beds_at_period_end"] for r in rows}
    require(len(rows) == len(eligible) == 3561, "eligible report multiplicity")
    require(cross["archive_source_sha256"] == SOURCE, "crosswalk source pin")
    measures = cross["measures"]
    require(len(measures) == 9, "measure count")
    coords = {tuple(v["coordinate"]): k for k, v in measures.items()}
    require(len(coords) == 9 and all(v["archive_duplicate_coordinate_report_keys"] == 0
            and v["qualification"] == "matched_report_parity_supported" for v in measures.values()),
            "coordinate qualification")
    parent = [p for p in inv["receipts"] if p["key"] == PARENT]
    parts = sorted((p for p in inv["receipts"] if p["key"].startswith(PARENT.replace("-index", "-numeric-"))),
                   key=lambda p: p["ordinal_start"])
    require(len(parent) == 1 and len(parts) == 7 and
            all(p["source_sha256"] == SOURCE for p in parent + parts), "archive lineage")
    index_pin = next(f for f in parent[0]["files"] if f["path"] == "projection.sqlite3")
    with closing(open_db(restored, parent[0])) as db:
        columns = {r[1] for r in db.execute("PRAGMA table_info(reports)")}
        if "source_year" in columns:
            require(db.execute("SELECT DISTINCT source_year FROM reports").fetchall() == [("2024",)],
                    "index source year")
        index_rows = db.execute("SELECT report_key,numeric_rows FROM reports").fetchall()
    index = dict(index_rows)
    require(len(index_rows) == len(index) == 6113 and set(eligible) <= set(index)
            and sum(index.values()) == TOTAL, "parent report population")
    found = {k: {} for k in measures}
    counts = Counter()
    end = 0
    for pin in parts:
        start, stop = pin["ordinal_start"], pin["ordinal_end"]
        require(start == end + 1 and stop >= start and pin["observations"] == stop-start+1
                and pin["parent_database_sha256"] == index_pin["sha256"], "ordinal plan")
        with closing(open_db(restored, pin)) as db:
            require(db.execute("SELECT DISTINCT source_year FROM numeric_cells").fetchall() == [("2024",)],
                    "numeric source year")
            n, unique, lo, hi = db.execute(
                "SELECT count(*),count(DISTINCT ordinal),min(ordinal),max(ordinal) FROM numeric_cells"
            ).fetchone()
            require((n, unique, lo, hi) == (stop-start+1, stop-start+1, start, stop), "ordinal coverage")
            counts.update(dict(db.execute("SELECT report_key,count(*) FROM numeric_cells GROUP BY report_key")))
            # One scan per shard; exact coordinate matching, no inference from row order.
            clauses = " OR ".join("(worksheet=? AND line=? AND col=?)" for _ in coords)
            args = [v for coord in coords for v in coord]
            for key, w, l, c, value, reported in db.execute(
                "SELECT report_key,worksheet,line,col,value_text,value_state FROM numeric_cells WHERE " + clauses, args
            ):
                name = coords[(w, l, c)]
                require(key in index and key not in found[name], "duplicate or unresolved measure coordinate")
                actual, number = state(value)
                require(actual == reported, "value state mismatch")
                found[name][key] = (actual, number)
        end = stop
    require(end == TOTAL and counts == Counter(index), "whole archive parent reconciliation")
    results = {}
    for name, observations in found.items():
        require(len(observations) == measures[name]["archive_coordinate_rows"]
                == measures[name]["archive_report_keys_with_coordinate"], "crosswalk coordinate count mismatch")
        states = Counter(observations[k][0] if k in observations else "absent" for k in eligible)
        require(sum(states.values()) == len(eligible), "eligible partition")
        results[name] = {"coordinate": list(measures[name]["coordinate"]), "archive_coordinate_rows": len(observations),
                         "eligible_value_states": dict(states)}
    beds = found["Number of Beds"]
    for key, expected in eligible.items():
        if expected is None:
            require(key not in beds, "missing capacity parity")
        else:
            require(key in beds and beds[key][1] == Decimal(expected), "capacity parity")
    return {"status": "PRIVATE_AGGREGATE_REPLAY_ONLY", "archive_source_sha256": SOURCE,
            "reports": len(index), "numeric_rows": end, "shards": len(parts),
            "eligible_reports": len(eligible), "capacity_parity_reports": len(eligible),
            "measures": results, "monetary_scale_qualified": False,
            "public_serving": False, "native_accepted": False, "azure_writes": 0,
            "row_level_output_retained": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restored", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    require(not args.receipt.exists(), "receipt already exists")
    result = audit(args.restored)
    with args.receipt.open("x") as f:
        json.dump(result, f, sort_keys=True, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
