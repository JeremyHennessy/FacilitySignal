"""Bounded acquisition/structural screen of two publisher-linked 2025 SAMHSA directories.

Aggregate-only diagnostics. No source row, workbook, facility name, contact,
address, coordinates or arbitrary cell literal is retained or logged.
"""
import argparse
import hashlib
import io
import json
import re
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone
import openpyxl
from build_combined import require

CATALOG = "https://www.samhsa.gov/data/data-we-collect/n-sumhss-national-substance-use-and-mental-health-services-survey/national-directories/2025"
SOURCES = {
    "mental_health": "https://www.samhsa.gov/data/sites/default/files/reports/rpt57010/2025_MH_Facilities_for_All_City_All.xlsx",
    "substance_use": "https://www.samhsa.gov/data/sites/default/files/reports/rpt57009/2025_SU_Facilities_for_All_City_All.xlsx",
}
MAX_BYTES = 12_000_000
MAX_UNCOMPRESSED = 120_000_000
MAX_ROWS = 120_000
MAX_COLUMNS = 240
MAX_SHEETS = 20
# Only exact, reviewed vocabulary is emitted from a candidate heading row.
# Never emit arbitrary source cell values or worksheet names.
HEADINGS = set("""state|state abbreviation|state or territory|city|facility|facility name|name|organization|organization name|address|address 1|address 2|street address|street|zip|zip code|zipcode|postal code|telephone|phone|phone number|website|web site|url|services|service codes|service|facility type|type of care|code|description|definition|county|contact|facility id|facility identifier|service description|service code|facility address|street address 1|street address 2|location|state code|state name|city name|facility name 1|facility name 2|name 1|name 2|address1|address2|facilityname|facility address 1|facility address 2|facility city|facility state|facility zip|service setting|treatment type|mental health|substance use|latitude|longitude""".split("|"))

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("unexpected SAMHSA redirect")

def response(url, method):
    require(url in SOURCES.values(), "SAMHSA source scope")
    req = urllib.request.Request(url, method=method, headers={
        "User-Agent": "FacilitySignal institutional data research/1.0",
        "Accept": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "Accept-Encoding": "identity"})
    return urllib.request.build_opener(NoRedirect()).open(req, timeout=45)

def metadata(res, url):
    require(res.geturl() == url and res.headers.get("Content-Encoding", "identity").lower() == "identity",
            "SAMHSA transport scope")
    length = res.headers.get("Content-Length")
    result = {"etag": res.headers.get("ETag"), "last_modified": res.headers.get("Last-Modified"),
              "content_length": int(length) if length is not None else None}
    require(bool(result["etag"] or result["last_modified"]), "SAMHSA version headers missing")
    if length is not None:
        require(0 < int(length) <= MAX_BYTES, "SAMHSA transfer bound")
    return result

def stable(first, transfer, last, size):
    require(first == last and all(first[k] == transfer[k] for k in ("etag", "last_modified")),
            "SAMHSA version changed")
    lengths = [x["content_length"] for x in (first, transfer, last) if x["content_length"] is not None]
    require(0 < size <= MAX_BYTES and bool(lengths) and all(x == size for x in lengths),
            "SAMHSA transfer length")

def acquire(kind):
    url = SOURCES[kind]
    with response(url, "HEAD") as res:
        before = metadata(res, url)
    data = bytearray()
    with response(url, "GET") as res:
        actual = metadata(res, url)
        require(res.headers.get_content_type() in {
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "application/octet-stream", "application/zip"}, "SAMHSA media type")
        while chunk := res.read(128 * 1024):
            data.extend(chunk)
            require(len(data) <= MAX_BYTES, "SAMHSA transfer bound")
    with response(url, "HEAD") as res:
        after = metadata(res, url)
    stable(before, actual, after, len(data))
    return bytes(data), {"url": url, "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
                         "metadata": before, "retrieved_at": datetime.now(timezone.utc).isoformat()}

def normalize(value):
    return re.sub(r"\s+", " ", value.strip().lower()) if isinstance(value, str) else ""

def screen(data):
    require(0 < len(data) <= MAX_BYTES, "SAMHSA transfer bound")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        members = z.infolist()
        require(0 < len(members) <= 400 and len({m.filename for m in members}) == len(members),
                "SAMHSA ZIP member bound")
        require(sum(m.file_size for m in members) <= MAX_UNCOMPRESSED
                and all(not m.flag_bits & 1 and not m.filename.startswith("/")
                        and ".." not in m.filename.split("/") and "\\" not in m.filename
                        for m in members), "SAMHSA ZIP expansion or member scope")
        require("xl/workbook.xml" in z.namelist() and not any(
            "vbaproject" in m.filename.lower() or m.filename.lower().startswith("xl/externallinks/")
            for m in members), "SAMHSA workbook scope")
        require(z.testzip() is None, "SAMHSA workbook CRC")
    book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
    sheets = []
    total = 0
    try:
        require(1 <= len(book.worksheets) <= MAX_SHEETS, "SAMHSA worksheet bound")
        for ordinal, sheet in enumerate(book.worksheets, 1):
            sheet.reset_dimensions()
            nonempty = rows = width = 0
            candidates = []
            types = Counter()
            for rows, row in enumerate(sheet.iter_rows(values_only=True), 1):
                total += 1
                require(total <= MAX_ROWS and len(row) <= MAX_COLUMNS, "SAMHSA worksheet dimensions")
                width = max(width, len(row))
                values = [v for v in row if v is not None and v != ""]
                if values:
                    nonempty += 1
                    types.update("text" if isinstance(v, str) else "other" for v in values)
                if rows <= 40:
                    recognized = [{"column": i, "heading": normalize(v)} for i, v in enumerate(row, 1)
                                  if normalize(v) in HEADINGS]
                    if len(recognized) >= 2:
                        candidates.append({"row": rows, "recognized_heading_cells": recognized,
                                           "other_nonempty_cells": len(values) - len(recognized)})
            sheets.append({"worksheet_ordinal": ordinal, "iterated_rows": rows,
                           "nonempty_rows": nonempty, "maximum_iterated_width": width,
                           "nonempty_cell_types": dict(types), "heading_candidates": candidates})
        require(total > 0 and any(x["nonempty_rows"] > 0 for x in sheets), "SAMHSA empty workbook")
    finally:
        book.close()
    return {"worksheets": sheets, "worksheet_count": len(sheets),
            "iterated_worksheet_rows": total, "nonempty_worksheet_rows": sum(s["nonempty_rows"] for s in sheets),
            "retained_database_rows": 0, "raw_workbook_retained": False,
            "public_row_promotion": False,
            "scope": "Worksheet structure only; rows include headings, legends, blank rows and overlapping grains. No unique site count, current operation, affiliation or facility identity implied."}

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--receipt", type=Path, required=True)
    a = p.parse_args()
    require(not a.receipt.exists(), "SAMHSA receipt exists")
    results, failures = {}, {}
    for kind in SOURCES:
        try:
            data, pin = acquire(kind)
            results[kind] = {"source": pin, "screen": screen(data)}
            del data
        except Exception as exc:
            # Never print arbitrary exception messages or source-cell values.
            failures[kind] = {"error_type": type(exc).__name__,
                              "http_status": getattr(exc, "code", None)}
            if getattr(exc, "code", None) in {401,403,429}:
                break
    result = {"format_version": 1, "catalog": CATALOG, "directory_edition": 2025,
              "survey_year": 2024, "results": results, "failures": failures,
              "azure_writes": 0, "public_row_promotion": False}
    with a.receipt.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2, sort_keys=True)
    print("SAMHSA_DIRECTORY_SCREEN", json.dumps(result, sort_keys=True), flush=True)
    require(not failures and len(results) == len(SOURCES), "SAMHSA acquisition incomplete")

if __name__ == "__main__":
    main()
