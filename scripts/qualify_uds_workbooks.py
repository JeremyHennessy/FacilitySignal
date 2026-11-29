"""Bounded first structural inspection of public 2025 HRSA UDS workbooks.

Never persist source rows or print workbook cell contents. An audit is not a
normalized institutional projection, coverage promotion, or reuse clearance.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import urllib.request
from urllib.parse import urlsplit
import zipfile

from openpyxl import load_workbook

URLS = {
    "awardee": "https://data.hrsa.gov/DataDownload/StaticDocuments/H80-2025.xlsx",
    "look_alike": "https://data.hrsa.gov/DataDownload/StaticDocuments/LAL-2025.xlsx",
}
MAX_BYTES = 45 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
MAX_ROWS = 100000
MAX_COLUMNS = 2000


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def download(url, path):
    require(url in URLS.values(), "unapproved_url")
    digest = hashlib.sha256()
    size = 0
    with urllib.request.build_opener(NoRedirect).open(url, timeout=45) as response:
        require(response.status == 200 and response.geturl() == url, "unexpected_response")
        with path.open("xb") as target:
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                require(size <= MAX_BYTES, "download_size_limit")
                target.write(chunk)
                digest.update(chunk)
    require(size > 0, "empty_response")
    return {"bytes": size, "sha256": digest.hexdigest()}


def inspect(path):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        require(len(infos) <= 2000, "zip_entry_limit")
        require(sum(x.file_size for x in infos) <= MAX_EXPANDED, "zip_expansion_limit")
        require(len({x.filename for x in infos}) == len(infos), "duplicate_zip_entries")
        require("xl/workbook.xml" in archive.namelist(), "missing_workbook")
        require(archive.testzip() is None, "zip_crc_failure")
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        require(0 < len(book.worksheets) <= 100, "worksheet_count_limit")
        result = []
        for ordinal, sheet in enumerate(book.worksheets, 1):
            # Do not trust worksheet dimensions or output potentially identifying titles.
            sheet.reset_dimensions()
            observed = nonempty = width = 0
            for row in sheet.iter_rows(values_only=True):
                observed += 1
                require(observed <= MAX_ROWS and len(row) <= MAX_COLUMNS, "worksheet_dimension_limit")
                width = max(width, len(row))
                if any(value is not None for value in row):
                    nonempty += 1
            result.append({"worksheet_ordinal": ordinal, "iterated_rows": observed,
                           "nonempty_rows_including_headers": nonempty, "maximum_iterated_width": width})
        require(any(x["nonempty_rows_including_headers"] for x in result), "empty_workbook")
        return result
    finally:
        book.close()


def run():
    results = {}
    with tempfile.TemporaryDirectory(prefix="facilitysignal-uds-") as temp:
        for cohort, url in URLS.items():
            path = Path(temp) / (cohort + ".xlsx")
            entry = {"url": url, "status": "not_retrieved"}
            results[cohort] = entry
            try:
                entry.update(download(url, path))
                entry["status"] = "retrieved_not_inspected"
                entry["worksheets"] = inspect(path)
                entry["status"] = "structural_screen_pass"
            except Exception as error:
                # No response body, cell content, arbitrary exception message, or path in logs.
                entry["error_class"] = type(error).__name__
                if isinstance(error, urllib.error.HTTPError):
                    entry["http_status"] = error.code
            finally:
                path.unlink(missing_ok=True)
    return {"source_id": "FS-010", "reporting_year": 2025,
            "cohorts": results, "full_source_qualified": False,
            "retained_institutional_rows": 0, "public_app_promotion": False,
            "reuse_review": "pending", "scope": "Workbook integrity and structure only; worksheet counts include headers; no clinical or institutional values retained."}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", type=Path, required=True)
    args = parser.parse_args()
    result = run()
    args.audit.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result))
    return 0 if all(x["status"] == "structural_screen_pass" for x in result["cohorts"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
