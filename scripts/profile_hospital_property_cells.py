"""Aggregate-only FY2024 hospital property-cell profile of verified local archives.

No network, credentials, data copies, row exports or facility attribution.
Input must already be in the approved private workspace.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "291749abb7dca4d20aa93e7a5f6c560c4052206a626b8755963a7891b0dc8af2"
PARENT = "hcris-hospital-2024-index"
TOTAL = 19440697
REPORTS = 6113
# Candidates from the reviewed CMS-2552-10 manual; no implied unit/scale clearance.
COORDS = {( "A000000", f"{line:03}00", f"{col:03}00"): f"A:{line}:{col}"
          for line in range(6, 11) for col in (1, 2, 3, 7)}
COORDS.update({("S300002", f"{line:03}00", f"{col:03}00"): f"S3II:{line}:{col}"
               for line in (28, 33, 35) for col in (2, 4, 5)})

def require(ok, message):
    if not ok:
        raise ValueError(message)

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def verified_db(root, pin):
    key = pin["key"]
    require(re.fullmatch(r"hcris-hospital-2024-(?:index|numeric-[0-9]{8}-[0-9]{8})", key), "local scope")
    directory = root / key
    require(directory.resolve().is_relative_to(root.resolve()) and not directory.is_symlink(), "local scope escape")
    files = pin["files"]
    require(len(files) == 2 and {f["path"] for f in files} == {"projection.sqlite3", "audit.json"}, "payload scope")
    for f in files:
        path = directory / f["path"]
        require(path.is_file() and not path.is_symlink(), "missing or linked local payload")
        require(path.stat().st_size == f["bytes"] and sha(path) == f["sha256"], "payload checksum or size mismatch")
    return directory / "projection.sqlite3"

def ro(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)

def value_state(raw):
    if not isinstance(raw, str):
        raise ValueError("numeric text required")
    if not raw:
        return "blank"
    require(re.fullmatch(r"[+-]?(?:[0-9]{1,30}(?:\.[0-9]{0,12})?|\.[0-9]{1,12})", raw), "numeric syntax")
    v = Decimal(raw)
    return "zero" if v == 0 else "positive" if v > 0 else "negative"

def accounting_disposition(values):
    """Only compare one explicit numeric observation in each of A columns 1-3.

    CMS 2552-10 section 4013 p.40-82 specifies col 3 = col 1 + col 2.
    Section 4095 p.40-726 describes omitted zeros in the original ECR,
    not an authorization to impute them in this HCRIS archive projection.
    """
    if any(len(v) > 1 for v in values):
        return "ambiguous_multiple_cells"
    if any(len(v) == 0 for v in values):
        return "incomplete_absent"
    if any(v[0] == "" for v in values):
        return "incomplete_blank"
    with localcontext() as ctx:
        ctx.prec = 80
        a, b, total = (Decimal(v[0]) for v in values)
        return "equal" if a + b == total else "different"

def profile(root, parent, shards, *, expected_rows, expected_reports):
    require(parent["key"] == PARENT and parent["kind"] == "publisher" and parent["source_sha256"] == SOURCE, "parent scope")
    parent_path = verified_db(root, parent)
    parent_digest = next(f["sha256"] for f in parent["files"] if f["path"] == "projection.sqlite3")
    with closing(ro(parent_path)) as db:
        require(db.execute("SELECT DISTINCT source_year FROM reports").fetchall() == [("2024",)], "parent year")
        rows = db.execute("SELECT report_key,numeric_rows FROM reports").fetchall()
    parents = dict(rows)
    require(len(rows) == len(parents) == parent["observations"] == expected_reports, "parent count")
    require(all(type(v) is int and v >= 0 for v in parents.values()) and sum(parents.values()) == expected_rows, "parent numeric total")
    actual = Counter()
    found = {name: defaultdict(Counter) for name in COORDS.values()}
    accounting = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    clauses = " OR ".join("(worksheet=? AND line=? AND col=?)" for _ in COORDS)
    args = [v for c in COORDS for v in c]
    next_ordinal = 1
    for pin in sorted(shards, key=lambda x: x["ordinal_start"]):
        lo, hi = pin["ordinal_start"], pin["ordinal_end"]
        require(pin["kind"] == "supplemental_numeric" and pin["source_sha256"] == SOURCE and pin["parent_database_sha256"] == parent_digest, "shard lineage")
        require(pin["key"] == f"hcris-hospital-2024-numeric-{lo:08}-{hi:08}", "shard key")
        require(lo == next_ordinal and hi >= lo and pin["observations"] == hi-lo+1, "shard coverage")
        path = verified_db(root, pin)
        with closing(ro(path)) as db:
            n, first, last, distinct = db.execute("SELECT count(*),min(ordinal),max(ordinal),count(DISTINCT ordinal) FROM numeric_cells").fetchone()
            require((n,first,last,distinct) == (hi-lo+1,lo,hi,hi-lo+1), "shard ordinal accounting")
            require(db.execute("SELECT DISTINCT source_year FROM numeric_cells").fetchall() == [("2024",)], "shard year")
            for key, count in db.execute("SELECT report_key,count(*) FROM numeric_cells GROUP BY report_key"):
                require(key in parents, "unknown parent")
                actual[key] += count
            for key,w,l,c,raw,state in db.execute("SELECT report_key,worksheet,line,col,value_text,value_state FROM numeric_cells WHERE " + clauses, args):
                require(value_state(raw) == state, "candidate numeric state drift")
                found[COORDS[(w,l,c)]][key][state] += 1
                if w == "A000000" and c in ("00100","00200","00300"):
                    bucket = accounting[l][key][c]
                    if len(bucket) < 2:
                        bucket.append(raw)  # cap at two; duplicates stay ambiguous
        next_ordinal = hi+1
    require(next_ordinal == expected_rows+1 and all(actual[k] == n for k,n in parents.items()), "whole member parent reconciliation")
    measures = {}
    for coord, name in COORDS.items():
        keys = found[name]
        counts = Counter()
        for states in keys.values():
            counts["multiple_cells" if sum(states.values()) != 1 else next(iter(states))] += 1
        counts["absent"] = len(parents)-len(keys)
        require(sum(counts.values()) == len(parents), "measure accounting")
        measures[name] = {"coordinate": list(coord), "report_dispositions": dict(sorted(counts.items())),
                          "observations": sum(sum(v.values()) for v in keys.values())}
    equations = {}
    for line in range(6,11):
        rows = accounting[f"{line:03}00"]
        dispositions = Counter(accounting_disposition(
            [rows.get(key, {}).get(c, []) for c in ("00100","00200","00300")])
            for key in parents)
        require(sum(dispositions.values()) == len(parents), "accounting disposition reconciliation")
        equations[f"A:{line}:1+2=3"] = dict(sorted(dispositions.items()))
    return {"status":"LOCAL_CANDIDATE_PROFILE_COMPLETE", "source_sha256":SOURCE, "year":"2024",
            "report_keys":len(parents), "numeric_rows":expected_rows, "shards":len(shards),
            "measures":measures, "worksheet_a_accounting":equations,
            "accounting_absence_policy":"explicit_single_numeric_cells_only; original ECR zero omission does not establish archive applicability",
            "azure_calls":0, "publisher_downloads":0,
            "row_values_exported":False, "monetary_scale_qualified":False,
            "report_period_rechecked":False, "facility_financial_attribution":False,
            "commercial_reuse_cleared":False, "public_promotion":False}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verified-local-root", type=Path, required=True)
    args = p.parse_args()
    ledger_path = ROOT / "research/azure_archive_inventory_20261126.json"
    ledger = json.loads(ledger_path.read_text())
    pins = [x for x in ledger["receipts"] if x["key"].startswith("hcris-hospital-2024-")]
    parent = [x for x in pins if x["key"] == PARENT]
    shards = [x for x in pins if x["kind"] == "supplemental_numeric"]
    require(len(parent) == 1 and len(shards) == 7 and len(pins) == 8, "pinned hospital scope")
    out = profile(args.verified_local_root, parent[0], shards, expected_rows=TOTAL, expected_reports=REPORTS)
    out["ledger_sha256"] = sha(ledger_path)
    print(json.dumps(out, sort_keys=True))

if __name__ == "__main__":
    main()
