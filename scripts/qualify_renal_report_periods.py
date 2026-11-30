"""Read-only renal RPT/S worksheet period cross-check on an exact local ZIP.

CMS-265-11 transmittal 13, Table 2 p.42-510 and Table 3 p.42-514:
S000002 line 8 columns 1/2 are inclusive begin/end dates (MM/DD/YYYY).
https://www.cms.gov/files/document/r13p242i.pdf
The 18-column RPT positions 6/7 are a candidate, not a proven renal schema.
The worksheet cells provide an independent representation in the same report,
not independent evidence that the reporting institution's dates are true.
No network, Azure, monetary values, report keys, dates or other alpha values
are emitted. A missing local copy is a hard execution blocker.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from datetime import date, datetime
from pathlib import Path

BEGIN = ("S000002", "00800", "00100")
END = ("S000002", "00800", "00200")
CUTOVER = date(2023, 1, 1)
ROOT = Path(__file__).resolve().parents[1]
MAX_ROWS = 70_000_000


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def parse_date(value):
    if not isinstance(value, str):
        return None
    value = value.strip()
    for pattern, fmt in ((r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
                         (r"\d{1,2}/\d{1,2}/\d{4}", "%m/%d/%Y")):
        if re.fullmatch(pattern, value):
            try:
                return datetime.strptime(value, fmt).date()
            except ValueError:
                return None
    return None


def period_state(header, begin, end, year):
    if len(begin) > 1 or len(end) > 1:
        return "duplicate_worksheet_date"
    if not begin or not end:
        return "missing_worksheet_date"
    hb, he = map(parse_date, header)
    sb, se = parse_date(begin[0]), parse_date(end[0])
    if None in (hb, he, sb, se):
        return "invalid_or_blank_date"
    if (hb, he) != (sb, se):
        return "header_worksheet_conflict"
    if he <= hb:
        return "invalid_period_order"
    if he.year != int(year):
        return "source_year_conflict"
    return "corroborated_post_cutover" if hb >= CUTOVER else "corroborated_pre_cutover"


def members(z, expected_years):
    files = [x for x in z.infolist() if not x.is_dir()]
    require(0 < len(files) <= 60 and
            0 < sum(x.file_size for x in files) <= 6_000_000_000,
            "archive expansion bound")
    groups, prefixes = {}, set()
    for item in files:
        m = re.fullmatch(r"([A-Za-z0-9]+)_(20[0-9]{2})_(alpha|nmrc|rpt)\.csv",
                         Path(item.filename).name, re.I)
        require(m is not None and not item.flag_bits & 1, "annual member schema")
        prefix, year, role = m.groups()
        prefixes.add(prefix.lower())
        group = groups.setdefault(year, {})
        role = role.lower()
        require(role not in group, "duplicate annual member")
        group[role] = item
    require(len(prefixes) == 1 and set(groups) == set(expected_years) and
            all(set(g) == {"alpha", "nmrc", "rpt"} for g in groups.values()),
            "annual member inventory")
    return groups


def audit_zip(path, annual_counts):
    output = {}
    with zipfile.ZipFile(path) as z:
        groups = members(z, annual_counts)
        for year, group in sorted(groups.items()):
            headers = {}
            with z.open(group["rpt"]) as raw, io.TextIOWrapper(raw, encoding="latin-1", newline="") as f:
                for row in csv.reader(f, strict=True):
                    require(len(headers) < 150000 and len(row) == 18, "candidate RPT width or row bound")
                    key = row[0].strip()
                    require(re.fullmatch(r"[0-9]{1,20}", key) and key not in headers, "report key")
                    headers[key] = (row[5], row[6])
            require(len(headers) == annual_counts[year], "report count pin")
            dates = {}
            alpha_rows = targeted = orphan = 0
            with z.open(group["alpha"]) as raw, io.TextIOWrapper(raw, encoding="latin-1", newline="") as f:
                for row in csv.reader(f, strict=True):
                    alpha_rows += 1
                    require(alpha_rows <= MAX_ROWS and len(row) == 5, "alpha row width/bound")
                    coord = tuple(x.strip() for x in row[1:4])
                    if coord not in (BEGIN, END):
                        continue
                    targeted += 1
                    key = row[0].strip()
                    if key not in headers:
                        orphan += 1
                        continue
                    slots = dates.setdefault(key, [[], []])
                    slot = slots[0 if coord == BEGIN else 1]
                    # Two entries suffice to identify ambiguity; no unbounded duplicate retention.
                    if len(slot) < 2:
                        slot.append(row[4])
            states = Counter()
            for key, header in headers.items():
                begin, end = dates.get(key, ([], []))
                states[period_state(header, begin, end, year)] += 1
            require(sum(states.values()) == len(headers), "period accounting")
            output[year] = {"report_rows": len(headers), "alpha_rows_screened": alpha_rows,
                            "date_cells_screened": targeted, "orphan_date_cells": orphan,
                            "period_states": dict(states)}
    return output


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def run(path, scope):
    require(path.is_file() and path.stat().st_size == scope["publisher_archive_bytes"],
            "local archive unavailable or wrong size")
    require(sha256(path) == scope["source_sha256"], "publisher SHA-256 mismatch")
    expected = {a["year"]: a["reports"] for a in scope["annual"]}
    require(len(expected) == len(scope["annual"]), "duplicate scope years")
    annual = audit_zip(path, expected)
    require(sha256(path) == scope["source_sha256"], "publisher archive changed during scan")
    totals = Counter()
    for v in annual.values():
        totals.update(v["period_states"])
    require(sum(totals.values()) == scope["full"]["report_keys"], "national report count pin")
    return {"status": "aggregate_period_corroboration_only", "source_sha256": scope["source_sha256"],
            "annual": annual, "period_states": dict(totals),
            "orphan_date_cells": sum(v["orphan_date_cells"] for v in annual.values()),
            "monetary_values_qualified": 0, "public_row_promotion": False,
            "reuse_review": "pending", "azure_reads": 0, "azure_writes": 0}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--verified-local-copy", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    a = p.parse_args()
    require(not a.receipt.exists(), "receipt already exists")
    scope = json.loads((ROOT / "research/renal_period_scope_20261130.json").read_text())
    result = run(a.verified_local_copy, scope)
    with a.receipt.open("x") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
