"""One bounded official approved-transplant-program workbook contract review.

Aggregate-only structural evidence. Never publish names, addresses, identifiers,
source rows, raw workbook, or guessed hospital relationships.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
import zipfile

import openpyxl
from build_combined import require
from scripts.qualify_qcor_expansion import Links, provider_key
from scripts.qualify_cms_public_notices import STATES
from scripts import enrich_qcor_hospice as prefix_reference

ROOT = Path(__file__).resolve().parents[1]
REPORT = "https://qcor.cms.gov/Hospitals"
URL = "https://qcor.cms.gov/SecFile/Approved_Transplant_Programs_20261002.xlsx"
MAX_PAGE = 5_000_000
MAX_BYTES = 15_000_000
MAX_EXPANDED = 150_000_000
MAX_SHEETS = 80
MAX_ROWS = 30000
MAX_COLS = 80
MAX_HEADER_ROWS = 25
# Generic CCN, hospital name and address cannot establish a host crosswalk.
ALIASES = {
    "hospital_ccn": {"hospital ccn", "hospital cms certification number", "hospital medicare provider number",
                     "host hospital ccn", "host hospital cms certification number", "hospital provider number"},
    "transplant_ccn": {"transplant ccn", "transplant center ccn", "transplant program ccn",
                       "transplant cms certification number", "transplant center cms certification number",
                       "transplant program cms certification number", "transplant provider number"},
    "reported_state": {"state", "state/territory", "state territory", "hospital state", "provider state", "state code"},
    "generic_ccn": {"ccn", "cms certification number", "provider number", "medicare provider number"},
    "institution_name": {"hospital name", "facility name", "provider name", "transplant hospital", "hospital",
                         "transplant center name", "transplant program name"},
    "program_type": {"organ", "organ type", "program", "program type", "transplant program", "transplant type"},
    "approval_date": {"approval date", "medicare approval date", "initial approval date", "certification date",
                      "effective date", "date of approval"},
}
SCOPE = ("Publisher-approved transplant program list structural qualification only. "
         "A current approved program listing is not a historical program-to-hospital identity confirmation. "
         "Only explicitly labeled hospital and transplant CCN columns may qualify candidate pair shapes. "
         "No guessed mapping, public source rows, individual identifiers, names, addresses or Azure writes.")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request(url, accept):
    require(url in {REPORT, URL}, "exact publisher allowlist")
    return build_opener(NoRedirect()).open(
        Request(url, headers={"Accept": accept, "User-Agent": "FacilitySignal source qualification"}), timeout=90)


def resolve(html):
    parser = Links()
    parser.feed(html)
    urls = set()
    for href, caption in parser.links:
        if caption.strip().casefold() not in {"approved transplant program list", "approved transplant programs list"}:
            continue
        url = urljoin(REPORT, href)
        parsed = urlsplit(url)
        require(parsed.scheme == "https" and parsed.netloc == "qcor.cms.gov" and not parsed.query and not parsed.fragment,
                "official link origin")
        urls.add(url)
    require(urls == {URL}, "missing, changed or ambiguous exact approved program workbook")
    return URL


def acquire(path):
    with request(REPORT, "text/html") as response:
        require(response.status == 200 and response.geturl() == REPORT, "official report response")
        page = response.read(MAX_PAGE + 1)
    require(0 < len(page) <= MAX_PAGE, "report page bound")
    url = resolve(page.decode("utf-8", errors="strict"))
    h = hashlib.sha256()
    size = 0
    with request(url, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") as response, path.open("xb") as f:
        require(response.status == 200 and response.geturl() == URL, "exact workbook response")
        while chunk := response.read(1024 * 1024):
            size += len(chunk)
            require(size <= MAX_BYTES, "workbook byte bound")
            h.update(chunk)
            f.write(chunk)
        meta = {"report_url": REPORT, "url": URL, "report_sha256": hashlib.sha256(page).hexdigest(),
                "sha256": h.hexdigest(), "bytes": size, "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "last_modified": response.headers.get("Last-Modified"), "etag": response.headers.get("ETag")}
    with zipfile.ZipFile(path) as z:
        items = z.infolist()
        names = [x.filename for x in items]
        require(len(items) <= 2000 and len(names) == len(set(names))
                and sum(x.file_size for x in items) <= MAX_EXPANDED and "xl/workbook.xml" in names, "safe workbook inventory")
        require(all(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n for n in names)
                and all(not i.flag_bits & 1 for i in items), "safe archive paths")
        require(not any("vbaproject" in n.lower() or n.lower().startswith("xl/externallinks/") for n in names),
                "no active or external workbook content")
    return meta


def normalized(value):
    return " ".join(value.strip().casefold().split()) if isinstance(value, str) and len(value) <= 160 else ""


def header(row):
    fields = defaultdict(list)
    for i, cell in enumerate(row, 1):
        literal = normalized(cell)
        for field, accepted in ALIASES.items():
            if literal in accepted:
                fields[field].append(i)
    return dict(fields)


def ccn(value):
    try:
        return provider_key(value)
    except (ValueError, TypeError):
        return None


def classify_pair(row, fields, prefixes):
    def value(field):
        i = fields[field][0] - 1
        return row[i] if i < len(row) else None
    hospital = ccn(value("hospital_ccn"))
    transplant = ccn(value("transplant_ccn"))
    raw_state = value("reported_state")
    state = prefix_reference.STATE_LABELS.get(normalized(raw_state))
    if hospital is None or transplant is None:
        return "missing_or_unqualified_identifier", None
    if not re.fullmatch(r"[0-9]{4}", transplant[2:]) or not 9800 <= int(transplant[2:]) <= 9899:
        return "unqualified_transplant_series", None
    if hospital == transplant:
        return "identical_namespaces", None
    if not re.fullmatch(r"[0-9]{4}", hospital[2:]) or not 1 <= int(hospital[2:]) <= 879:
        return "unqualified_host_hospital_series", None
    if state not in STATES:
        return "unqualified_state", None
    if prefixes.get(hospital[:2]) != state or prefixes.get(transplant[:2]) != state:
        return "prefix_state_conflict", None
    return "explicit_pair_shape_candidate", (transplant, hospital, state)


def inspect(path):
    prefixes = prefix_reference.codes()
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        require(0 < len(workbook.worksheets) <= MAX_SHEETS, "sheet count bound")
        sheets = []
        pairs = defaultdict(set)
        overall = Counter()
        total_rows = 0
        for ordinal, sheet in enumerate(workbook.worksheets, 1):
            sheet.reset_dimensions()
            rows = []
            nonempty = 0
            for i, row in enumerate(sheet.iter_rows(values_only=True), 1):
                require(i <= MAX_ROWS and len(row) <= MAX_COLS, "sheet row/column bound")
                total_rows += 1
                require(total_rows <= MAX_ROWS, "total row bound")
                if any(v is not None and v != "" for v in row):
                    nonempty += 1
                rows.append(tuple(row))
            candidates = []
            for i, row in enumerate(rows[:MAX_HEADER_ROWS], 1):
                f = header(row)
                if ("hospital_ccn" in f or "transplant_ccn" in f or "generic_ccn" in f
                        or (len(f) >= 2 and "institution_name" in f)):
                    candidates.append({"row": i, "recognized_columns": f,
                                       "nonempty_cells": sum(v is not None and v != "" for v in row)})
            exact = [c for c in candidates if all(len(c["recognized_columns"].get(k, [])) == 1
                     for k in ("hospital_ccn", "transplant_ccn", "reported_state"))]
            counts = Counter()
            if len(exact) == 1:
                c = exact[0]
                for row in rows[c["row"]:]:
                    if not any(v is not None and v != "" for v in row):
                        continue
                    if all(len(header(row).get(k, [])) == 1 for k in ("hospital_ccn", "transplant_ccn", "reported_state")):
                        counts["repeated_header_not_data"] += 1
                        continue
                    kind, pair = classify_pair(row, c["recognized_columns"], prefixes)
                    counts[kind] += 1
                    if pair is not None:
                        transplant, hospital, state = pair
                        pairs[transplant].add((hospital, state))
                disposition = "explicit_header_candidate_pair_shape_only"
            else:
                disposition = "no_unique_explicit_host_transplant_state_header"
            overall.update(counts)
            sheets.append({"sheet_ordinal": ordinal, "nonempty_rows": nonempty, "rows_scanned": len(rows),
                           "recognized_header_candidates": candidates, "disposition": disposition,
                           "pair_shape_counts": dict(sorted(counts.items()))})
        return {"status": "APPROVED_TRANSPLANT_WORKBOOK_CONTRACT_OBSERVED", "sheet_count": len(sheets),
                "rows_scanned": total_rows, "sheets": sheets, "pair_shape_counts": dict(sorted(overall.items())),
                "distinct_transplant_pair_shape_keys": len(pairs),
                "unique_reported_host_context_shape_keys": sum(len(v) == 1 for v in pairs.values()),
                "multiple_reported_host_context_shape_keys": sum(len(v) > 1 for v in pairs.values()),
                "confirmed_host_relationships": 0, "confirmed_property_links": 0,
                "retained_public_rows": 0, "raw_workbook_retained": False, "azure_writes": 0,
                "public_promotion": False, "scope": SCOPE}
    finally:
        workbook.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    stage = "preflight"
    try:
        require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT), "fresh isolated audit")
        with tempfile.TemporaryDirectory(prefix="approved-transplant-contract-") as td:
            path = Path(td) / "source.xlsx"
            stage = "publisher_exact_link"
            meta = acquire(path)
            stage = "bounded_schema_qualification"
            result = inspect(path)
        result.update(source=meta, publisher_downloads=1, historical_applicability="unqualified",
                      source_use_review="pending")
        with args.audit.open("x") as f:
            json.dump(result, f, sort_keys=True, indent=2)
            f.write("\n")
        print("FACILITYSIGNAL_APPROVED_TRANSPLANT_CONTRACT", json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        parser.exit(1, "Approved transplant contract stopped; " + json.dumps({"stage": stage,
                    "type": type(exc).__name__, "locations": locations}) + "; no source rows emitted.\n")


if __name__ == "__main__":
    main()
