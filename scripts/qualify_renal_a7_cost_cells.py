"""Aggregate-only reconciliation primitive for CMS-265-11 equipment expenses.

Publisher references: https://www.cms.gov/files/document/r8p242i.pdf
section 4210.50/52 (pp. 42-29.1/2), Table 2 and edit 1055A;
https://www.cms.gov/files/document/r9r242i.pdf (line 6.01 and ECR cutover).
Revision 10 (https://www.cms.gov/files/document/r10p242i.pdf) retains the
A-7 II accounting grid. The 2023 start-date gate is NOT a file-year gate.

Input is one exact source-year/report-key cohort, already linked to a
corroborated report period. This helper emits no monetary amounts, identities,
equipment inventory, vendor assertions or purchase predictions. It neither
reads Azure nor establishes commercial reuse clearance.
"""
from datetime import date
from decimal import Decimal, InvalidOperation
import re

CUTOVER = date(2023, 1, 1)
A7 = "A700002"
PARENT = ("A000000", "00600", "00800")

def cell(line, col):
    return (A7, f"{line:03d}00", f"{col:03d}00")

GRID = frozenset(cell(line, col) for line in range(1, 4) for col in range(1, 10))
WATER = frozenset(cell(line, col) for line in range(1, 4) for col in (3, 7))
TARGETS = GRID | {PARENT}

def equations():
    result = {}
    for line in range(1, 4):
        for total, parts in ((4, (1, 2, 3)), (8, (5, 6, 7)), (9, (4, 8))):
            result[f"row{line}_col{total}"] = (
                cell(line, total), tuple(cell(line, col) for col in parts)
            )
    for col in range(1, 10):
        result[f"col{col}_total"] = (cell(3, col), (cell(1, col), cell(2, col)))
    result["worksheet_a_line6"] = (PARENT, (cell(3, 9),))
    return result

def classify(values):
    if not values:
        return "absent", None
    if len(values) != 1:
        return "duplicate", None
    raw = values[0]
    if not isinstance(raw, str):
        return "invalid", None
    if not raw.strip():
        return "blank", None
    if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", raw.strip()):
        return "invalid", None
    try:
        val = Decimal(raw.strip())
    except InvalidOperation:
        return "invalid", None
    if not val.is_finite() or val != val.to_integral_value() or abs(val) >= 10**11:
        return "numeric_review", None
    return ("zero" if val == 0 else "negative" if val < 0 else "positive"), int(val)

def evaluate_report(rows, *, period_start=None, period_end=None, period_verified=False):
    """Rows: (worksheet, line, column, value_text), scoped to ONE report.

    No inference of absent cells. Equal duplicates still block comparisons.
    Period verification must be established independently by the caller.
    Unsupported or unknown periods do not execute any accounting checks.
    """
    if (period_verified is not True or type(period_start) is not date
            or type(period_end) is not date or period_end <= period_start):
        return {"period": "unverified", "cells": {}, "equations": {}}
    if period_start < CUTOVER:
        return {"period": "pre_cutover", "cells": {}, "equations": {}}
    observed = {}
    for w, line, col, value in rows:
        coord = (w, line, col)
        if coord in TARGETS:
            observed.setdefault(coord, []).append(value)
    classified = {coord: classify(observed.get(coord, [])) for coord in TARGETS}
    outcomes = {}
    for name, (target, parts) in equations().items():
        vals = [classified[key][1] for key in (target, *parts)]
        outcomes[name] = ("incomplete" if any(v is None for v in vals)
                          else "exact" if vals[0] == sum(vals[1:]) else "unequal")
    # Return states only, not source values. Distinct in-home, facility and total
    # lines must not be summed together or interpreted as installed assets.
    return {"period": "post_cutover_candidate", "cells": {
        "/".join(coord): classified[coord][0] for coord in sorted(TARGETS)
    }, "equations": outcomes}
