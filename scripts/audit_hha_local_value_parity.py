"""Receipt-pinned offline HHA FY2024 parity audit; aggregate output only.

Run only on authorized existing local copies. No downloads or Azure calls.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
import sqlite3

PINS = {
    "selected": (4988928, "80bda4eda79b24199e34b4befc886f67f889793875dff0dbbef29d4bd847197a"),
    "detail": (401960960, "8315c2f2b443abe2a20e57424fe8aab57b68079a3c504748edcef3a08c7327f7"),
}
# CMS 1728-20 section 4790, Table 2, printed pp. 47-312, 47-314:
# S-3 parts I-III share S300000, not S300001.
MEASURES = {
    "Skilled Nursing Care-RN, Medicare Title XVIII Visits": "00100",
    "Total, Medicare Title XVIII Visits": "01100",
    "Skilled Nursing Care-LPN, Medicare Title XVIII Visits": "00200",
    "Physical Therapy, Medicare Title XVIII Visits": "00300",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def fingerprint(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return path.stat().st_size, h.hexdigest()


def value(raw):
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return "blank", None
    if not isinstance(raw, str) or not re.fullmatch(r"[+-]?(?:[0-9]{1,30}(?:\.[0-9]{0,12})?|\.[0-9]{1,12})", raw):
        return "invalid", None
    n = Decimal(raw)
    if n < 0 or n != n.to_integral_value():
        return "invalid", None
    return ("zero" if n == 0 else "positive"), n


def compare(raw, cells):
    kind, n = value(raw)
    if len(cells) > 1:
        return "duplicate_coordinate_review"
    if kind == "invalid":
        return "invalid_value_review"
    if not cells:
        return "selected_" + kind + "_archive_absent"
    other_kind, other = value(cells[0])
    if other_kind == "invalid":
        return "invalid_value_review"
    if n is not None and other is not None:
        return ("equal_zero" if n == 0 else "equal_positive") if n == other else "different_decimal"
    return "selected_" + kind + "_archive_" + other_kind


def audit(selected, detail):
    parents = {r[0] for r in detail.execute("SELECT report_key FROM reports")}
    require(0 < len(parents) <= 100000, "parent count bound")
    cells = defaultdict(list)
    for key, line, col, raw in detail.execute(
        "SELECT report_key,line,col,value_text FROM numeric_cells WHERE worksheet=?", ("S300000",)
    ):
        if not re.fullmatch(r"[0-9]{1,5}", line) or not re.fullmatch(r"[0-9]{1,5}", col):
            continue
        line = line.zfill(5)
        if line in MEASURES.values() and col.zfill(5) == "00100":
            require(key in parents, "orphan target cell")
            bucket = cells[key, line]
            if len(bucket) < 2:
                bucket.append(raw)
    outcomes = {name: Counter() for name in MEASURES}
    same_state = {name: Counter() for name in MEASURES}
    links = Counter()
    seen = set()
    for key, link, raw_json in selected.execute("SELECT report_key,link_state,measures_json FROM cost_report"):
        require(key not in seen, "duplicate selected report")
        seen.add(key)
        require(len(seen) <= 100000, "selected count bound")
        require(link in {"same_state", "state_conflict", "unmatched_ccn"}, "unknown link state")
        values = json.loads(raw_json)
        require(set(values) == set(MEASURES), "selected measure schema changed")
        matched = key in parents
        links[("exact_report_key" if matched else "unmatched_report_key") + ":" + link] += 1
        for name, line in MEASURES.items():
            result = compare(values[name], cells.get((key, line), [])) if matched else "unmatched_report_key"
            outcomes[name][result] += 1
            if matched and link == "same_state":
                same_state[name][result] += 1
    require(bool(seen), "empty selected projection")
    require(sum(links.values()) == len(seen), "link reconciliation")
    joint = links["exact_report_key:same_state"]
    for name in MEASURES:
        require(sum(outcomes[name].values()) == len(seen), "measure reconciliation")
        require(sum(same_state[name].values()) == joint, "joint reconciliation")
    return {
        "selected_reports": len(seen), "detail_reports": len(parents),
        "joint_report_key_state_candidates": joint, "links": dict(links),
        "measure_comparisons": {k: dict(v) for k, v in outcomes.items()},
        "same_state_exact_key_comparisons": {k: dict(v) for k, v in same_state.items()},
        "individual_values_retained": False, "public_promotion": False,
        "facility_attribution": False, "revision_period_parity": False,
        "limits": "Exact key and numeric value evidence only. Detail report metadata was not retained. PUF blank and archive absent remain separate; CMS electronic zero omission rule does not establish PUF missingness. No current demand or physical site inference.",
    }


def open_readonly(path):
    return sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)


def run(selected, detail):
    for role, path in (("selected", selected), ("detail", detail)):
        require(path.is_file() and fingerprint(path) == PINS[role], role + " pin mismatch")
    with closing(open_readonly(selected)) as a, closing(open_readonly(detail)) as b:
        for db in (a, b):
            require(db.execute("PRAGMA quick_check").fetchall() == [("ok",)], "integrity check")
        result = audit(a, b)
    require(result["selected_reports"] == 10970 and result["detail_reports"] == 11009, "pinned report count mismatch")
    require(result["joint_report_key_state_candidates"] in range(10483, 10490), "joint bound mismatch")
    require(sum(v for k, v in result["links"].items() if k.startswith("exact_report_key:")) == 10964, "exact key count mismatch")
    for role, path in (("selected", selected), ("detail", detail)):
        require(fingerprint(path) == PINS[role], role + " input changed")
    result["input_sha256"] = {k: v[1] for k, v in PINS.items()}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--selected", type=Path, required=True)
    p.add_argument("--detail", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(run(a.selected, a.detail), sort_keys=True))


if __name__ == "__main__":
    main()
