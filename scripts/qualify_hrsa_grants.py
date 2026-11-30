"""FS-061: bounded first qualification of official active grant CSV and metadata.
No row values, contacts, recipient names, or addresses are emitted or persisted.
Schema/aggregate qualification is not an institutional projection or archival receipt.
"""
import argparse
import csv
import hashlib
import json
import tempfile
import urllib.request
import urllib.error
import zipfile
from pathlib import Path
from datetime import datetime, timezone
from openpyxl import load_workbook

ROOT = "https://data.hrsa.gov/DataDownload/DD_Files/"
CSV = ROOT + "EHB_ACTIVE_GRANT_FA_AGR.csv"
DICT = ROOT + "Active_Grants_Data_Download_Metadata.xlsx"
LIMITS = {CSV: 40_000_000, DICT: 2_000_000}
MAX_ROWS = 1_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class QualificationError(ValueError):
    pass

def require(ok, reason):
    if not ok:
        raise QualificationError(reason)

def acquire(url, path):
    require(url in LIMITS, "url")
    digest = hashlib.sha256()
    size = 0
    with urllib.request.build_opener(NoRedirect).open(url, timeout=45) as r:
        require(r.status == 200 and r.geturl() == url, "response")
        require(r.headers.get("Content-Encoding", "identity").lower() == "identity", "encoding")
        expected = r.headers.get("Content-Length")
        if expected:
            require(0 < int(expected) <= LIMITS[url], "length")
        with path.open("xb") as f:
            while chunk := r.read(1024 * 1024):
                size += len(chunk)
                require(size <= LIMITS[url], "byte bound")
                digest.update(chunk)
                f.write(chunk)
        require(size > 0 and (not expected or size == int(expected)), "size")
        return {"url": url, "bytes": size, "sha256": digest.hexdigest(),
                "last_modified": r.headers.get("Last-Modified"),
                "etag": r.headers.get("ETag")}

def inspect_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        header = next(reader)
        require(0 < len(header) <= 250 and all(x.strip() and len(x) <= 150 for x in header), "header")
        require(len({x.strip().casefold() for x in header}) == len(header), "duplicate header")
        require(all("\n" not in x and "\r" not in x for x in header), "header newline")
        nonblank = [0] * len(header)
        rows = 0
        for row in reader:
            rows += 1
            require(rows <= MAX_ROWS and len(row) == len(header), "row width or bound")
            for i, value in enumerate(row):
                nonblank[i] += bool(value.strip())
        require(rows > 0, "empty CSV")
        return {"rows": rows, "columns": len(header), "fields": [
            {"ordinal": i+1, "header": x, "nonblank": n, "blank": rows-n}
            for i, (x, n) in enumerate(zip(header, nonblank))]}

def inspect_dictionary(path, headers):
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        require(len(entries) <= 500 and len({x.filename for x in entries}) == len(entries), "zip entries")
        require(sum(x.file_size for x in entries) <= 20_000_000 and z.testzip() is None, "zip bounds")
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        require(0 < len(book.worksheets) <= 20, "sheet count")
        candidates = {x: [] for x in headers}
        lookup = {x.strip().casefold(): x for x in headers}
        sheets = []
        for ordinal, sheet in enumerate(book.worksheets, 1):
            sheet.reset_dimensions()
            rows = 0
            for rownum, row in enumerate(sheet.iter_rows(values_only=True), 1):
                rows = rownum
                require(rows <= 2000 and len(row) <= 200, "dictionary dimension")
                for col, value in enumerate(row, 1):
                    if isinstance(value, str) and value.strip().casefold() in lookup:
                        candidates[lookup[value.strip().casefold()]].append([ordinal, rownum, col])
            sheets.append({"ordinal": ordinal, "rows": rows})
        return {"worksheets": sheets, "exact_label_candidates": candidates,
                "matched_labels": sum(bool(v) for v in candidates.values()),
                "ambiguous_labels": sum(len(v)>1 for v in candidates.values())}
    finally:
        book.close()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audit", type=Path, required=True)
    args = p.parse_args()
    result = {"source_id": "FS-061", "cohort": "active_grants",
              "retrieved_at": datetime.now(timezone.utc).isoformat(),
              "publisher_catalog": "https://catalog.data.gov/dataset/grants",
              "license": "https://creativecommons.org/publicdomain/zero/1.0/",
              "status": "not_qualified", "institutional_rows_retained": 0,
              "azure_bytes_written": 0, "public_row_release": False,
              "scope": "CSV structural screening and candidate dictionary label alignment only; no grant grain, recipient type, facility linkage or monetary semantics inferred."}
    try:
        with tempfile.TemporaryDirectory(prefix="fs-hrsa-grants-") as tmp:
            d, c = Path(tmp)/"metadata.xlsx", Path(tmp)/"active.csv"
            result["stage"] = "dictionary_download"
            result["dictionary_receipt"] = acquire(DICT, d)
            result["stage"] = "csv_download"
            result["csv_receipt"] = acquire(CSV, c)
            result["stage"] = "csv_structure"
            result["profile"] = inspect_csv(c)
            result["stage"] = "dictionary_structure"
            result["dictionary"] = inspect_dictionary(d, [x["header"] for x in result["profile"]["fields"]])
            result["stage"] = "complete"
            result["status"] = "structural_screen_pass"
    except Exception as exc:
        result["error_class"] = type(exc).__name__
        if isinstance(exc, QualificationError):
            result["qualification_reason"] = str(exc)
        if isinstance(exc, urllib.error.HTTPError):
            result["http_status"] = exc.code
    args.audit.write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    print(json.dumps(result))
    return 0 if result["status"] == "structural_screen_pass" else 1

if __name__ == "__main__":
    raise SystemExit(main())
