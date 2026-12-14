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

def candidate_query(coords):
    clauses = " OR ".join("(worksheet=? AND substr(line,1,3)=? AND substr(col,1,3)=?)" for _ in coords)
    digits = "[0-9]" * 5
    return ("(" + clauses + ") AND line GLOB ? AND col GLOB ?",
            [v for w,l,c in coords for v in (w,l[:3],c[:3])] + [digits,digits])


def candidate_base(w, l, c):
    return w, l[:3] + "00", c[:3] + "00"


def coverage_counts(parents, base_keys, subscript_keys):
    base, sub = set(base_keys), set(subscript_keys)
    require(base <= parents and sub <= parents, "candidate parent scope")
    return {"base_only":len(base-sub), "subscript_only":len(sub-base),
            "both":len(base&sub), "neither":len(parents-(base|sub))}


def subscript_profile(parents, found, subscripts):
    parents = set(parents)
    grouped = defaultdict(lambda: [set(),set()])
    coordinates = {}
    for coord, name in COORDS.items():
        w,l,c = coord
        base_keys = set(found[name])
        sub_keys = set()
        exact = []
        for (sw,sl,sc), keys in sorted(subscripts.get(name, {}).items()):
            sub_keys.update(keys)
            counts = Counter("multiple_cells" if sum(states.values()) != 1 else next(iter(states))
                             for states in keys.values())
            counts["absent"] = len(parents)-len(keys)
            require(sum(counts.values()) == len(parents), "subscript disposition reconciliation")
            exact.append({"coordinate":[sw,sl,sc], "report_dispositions":dict(sorted(counts.items())),
                          "observations":sum(sum(states.values()) for states in keys.values())})
        coordinates[name] = {"coverage":coverage_counts(parents,base_keys,sub_keys),
                             "exact_subscript_coordinates":exact}
        line = grouped[(w,l)]
        line[0].update(base_keys)
        line[1].update(sub_keys)
    return {"scope":"candidate prefixes only; no semantic equivalence or aggregation of monetary values",
            "by_base_coordinate":coordinates,
            "by_candidate_line":{f"{w}:{l}":coverage_counts(parents,base,sub)
                                 for (w,l),(base,sub) in sorted(grouped.items())}}


def joined_coverage(parents, found, corroborated, label_states, *, strict_text=False):
    """Partition base cell coverage after three-way provider and period replay.

    Only aggregate state counts leave this function. Even an exact five-digit
    prefix is a code candidate, not a verified label, expenditure or dollar unit.
    Never combine S-3 wage-index cells with Worksheet A cost totals.
    """
    require(corroborated and corroborated <= set(parents), "unknown three-way parent")
    result = {}
    for (worksheet, line, _), name in COORDS.items():
        by_gate = defaultdict(Counter)
        for key in corroborated:
            gate = ("separate_wage_index_coordinate" if worksheet == "S300002" else
                    label_states.get((key, line), "no_base_label"))
            require(gate in (("standard_text_candidate", "unresolved_code_or_text", "multiple_labels",
                              "no_base_label", "separate_wage_index_coordinate") if strict_text else
                             ("separate_wage_index_coordinate", "no_base_label", "blank_label",
                             "other_or_unresolved", "multiple_labels", "standard_code_candidate")),
                    "unknown label state")
            states = found[name].get(key)
            state = ("absent" if not states else "multiple_cells" if sum(states.values()) != 1
                     else next(iter(states)))
            by_gate[gate][state] += 1
        require(sum(sum(v.values()) for v in by_gate.values()) == len(corroborated),
                "incomplete joined coverage")
        result[name] = dict(by_gate)
    return {"corroborated_reports": len(corroborated),
            "reports_outside_scope": len(parents) - len(corroborated),
            "base_coordinate_coverage": result, "subscript_values_included": False,
            "unit_or_description_admission": False, "amounts_released": 0}


def direct_cells():
    """Exact single cells only. Keep the original archive-wide comparison immutable."""
    from scripts.qualify_hcris_measure_crosswalk import MAPS
    result = {coord[:3]:name for name,coord in MAPS["hospital"].items()}
    # CMS Hospital Cost Report Data Dictionary, March 2024, PDF p. 5.
    # S-3 Part II line 11, column 4 is a separate adjusted contract labor measure.
    result[("S300002","01100","00400")] = "Contract Labor: Direct Patient Care"
    require(len(result) == len(set(result.values())) == 10 and not set(result) & set(COORDS),
            "distinct direct coordinates")
    return result


def direct_disposition(puf, observations):
    # Absent, explicit blank, duplicate and zero are four different outcomes.
    if len(observations) > 1:
        return "multiple_cells"
    if not observations:
        return "archive_absent"
    if observations[0] == "":
        return "archive_blank"
    archived = Decimal(observations[0])
    if puf is None:
        return "archive_zero" if archived == 0 else "archive_nonzero"
    return "equal_decimal" if Decimal(puf) == archived else "different_decimal"


def direct_parity(puf, found):
    out = {}
    for name in direct_cells().values():
        result = defaultdict(Counter)
        for key, row in puf.items():
            value = row[name]
            state = "stored_null_unresolved" if value is None else value_state(value)
            result[state][direct_disposition(value, found[name].get(key, []))] += 1
        out[name] = {k:dict(v) for k,v in result.items()}
    return out


def profile(root, parent, shards, *, expected_rows, expected_reports, recovery=None, descriptions=None,
            matched_puf=None):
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
    subscripts = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    clauses, args = candidate_query(COORDS)
    direct = {}
    if matched_puf is not None:
        require(recovery is not None and set(matched_puf) == recovery[0] and recovery[0] <= set(parents),
                "direct comparisons require the same verified reports")
        direct = direct_cells()
        compared = {name:defaultdict(list) for name in direct.values()}
        # Extend the existing shard SELECT. No second retrieval or source scan.
        clauses = "(" + clauses + ") OR (worksheet,line,col) IN (" + ",".join(["(?,?,?)"]*len(direct)) + ")"
        args.extend(x for coord in direct for x in coord)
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
                coord = (w,l,c)
                if coord in direct:
                    if key in matched_puf:
                        values = compared[direct[coord]][key]
                        if len(values) < 2:
                            values.append(raw)
                    continue
                base = candidate_base(w,l,c)
                require(base in COORDS, "unexpected candidate coordinate")
                if coord not in COORDS:
                    subscripts[COORDS[base]][coord][key][state] += 1
                    continue  # not a base cell or an accounting equation input
                found[COORDS[coord]][key][state] += 1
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
    result = {"status":"LOCAL_CANDIDATE_PROFILE_COMPLETE", "source_sha256":SOURCE, "year":"2024",
            "report_keys":len(parents), "numeric_rows":expected_rows, "shards":len(shards),
            "measures":measures, "worksheet_a_accounting":equations,
            "candidate_subscript_coverage":subscript_profile(parents,found,subscripts),
            "accounting_absence_policy":"explicit_single_numeric_cells_only; original ECR zero omission does not establish archive applicability",
            "azure_calls":0, "publisher_downloads":0,
            "row_values_exported":False, "monetary_scale_qualified":False,
            "report_period_rechecked":False, "facility_financial_attribution":False,
            "commercial_reuse_cleared":False, "public_promotion":False}

    if recovery is not None:
        result["period_and_code_coverage"] = joined_coverage(parents, found, *recovery)
        if descriptions is not None:
            result["period_code_and_text_coverage"] = joined_coverage(
                parents, found, recovery[0], descriptions, strict_text=True)
        result["report_period_rechecked"] = True
        if matched_puf is not None:
            result["matched_report_parity"] = direct_parity(matched_puf, compared)
    return result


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
