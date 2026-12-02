"""Aggregate-only qualification of the official WA DSHS nursing capital workbook.

No row values, names, workbook files, external links or identifiers are retained.
The workbook concerns reimbursement-adjusted age/area, not measured property attributes.
"""
import collections
import hashlib
import io
import json
import re
import urllib.error
import urllib.request
import zipfile
from pathlib import PurePosixPath
from openpyxl import load_workbook

URL = "https://dshs.wa.gov/sites/default/files/2026-08/July_1_2026_Rate_2025CostReport_Facility_Age_SquareFootageBeforeAppeals_0.xlsx"
# Exact publisher edition measured by HEAD-only run 46841382083/job 143322591939.
# Never accept a larger or differently versioned workbook merely because it is valid XLSX.
MAX_BYTES = 8404907
PIN_ETAG_SHA256 = "5a0f4185afe842548d165e4bf1536a9c0fc31d57a74a02b6bc3a3778aaae8da3"
PIN_MODIFIED_SHA256 = "9aa24d1d25c8d6d37cc745cba19503f5fc37a396f48c0ae32b565286622763e5"
# Actual exact-edition 128 KiB central-directory diagnostic 46841910876/job 143324395982.
MAX_EXPANDED = 56081127
PIN_ARCHIVE_MEMBERS = 11
PIN_COMPRESSED_MEMBER_BYTES = 8401807
MAX_ROWS = 2000
MAX_COLS = 64
MAX_SHEETS = 12
LABELS = {
    "facility_name": r"(?:facility|nursing home)(?: name)?|name",
    "medicaid_vendor": r"(?:medicaid )?vendor(?: number| no| id| #)?",
    "state_license": r"(?:state )?licen[cs]e(?: number| no| id| #)?",
    "provider_id": r"(?:federal |medicare )?provider(?: number| no| id| #)|ccn",
    "adjusted_age": r"(?:adjusted |depreciated )?(?:facility |building )?age(?: \(years\)| years)?",
    "square_footage": r"(?:adjusted |allowable |reported |total )?(?:facility )?(?:square footage|square feet|sq ft|sqft|sf)",
    "beds": r"(?:licensed |allowable )?beds|bed count",
}
class ContractError(ValueError):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def headers_pin(headers):
    etag = headers.get("ETag")
    modified = headers.get("Last-Modified")
    size = headers.get("Content-Length")
    if not (etag or modified):
        raise ContractError("no_stability_validator")
    if size is not None and (not size.isdigit() or not 0 < int(size) <= MAX_BYTES):
        raise ContractError("length_bound")
    return etag, modified, size

def check_exact_edition(pin, require_length=True):
    etag, modified, length = pin
    if (not etag or not modified
            or hashlib.sha256(etag.encode()).hexdigest() != PIN_ETAG_SHA256
            or hashlib.sha256(modified.encode()).hexdigest() != PIN_MODIFIED_SHA256
            or (length is None and require_length)
            or (length is not None and int(length) != MAX_BYTES)):
        raise ContractError("exact_edition_pin")

def retrieve():
    opener = urllib.request.build_opener(NoRedirect())
    def request(method):
        return opener.open(urllib.request.Request(URL, method=method, headers={"Accept-Encoding":"identity"}), timeout=30)
    with request("HEAD") as response:
        if response.geturl() != URL:
            raise ContractError("redirect")
        before = headers_pin(response.headers)
        check_exact_edition(before)
        if response.headers.get_content_type() != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
            raise ContractError("content_type")
    with request("GET") as response:
        if response.geturl() != URL or response.headers.get("Content-Encoding") not in (None, "identity"):
            raise ContractError("transport_contract")
        during = headers_pin(response.headers)
        check_exact_edition(during, require_length=False)
        if response.headers.get_content_type() != "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
            raise ContractError("content_type")
        raw = response.read(MAX_BYTES + 1)
    with request("HEAD") as response:
        if response.geturl() != URL:
            raise ContractError("redirect")
        after = headers_pin(response.headers)
        check_exact_edition(after)
    if before != after or before[:2] != during[:2]:
        raise ContractError("edition_changed")
    if not raw or len(raw) > MAX_BYTES or any(x is not None and int(x) != len(raw) for x in (before[2], during[2])):
        raise ContractError("actual_length")
    return raw

def label(value):
    if not isinstance(value, str):
        return None
    norm = " ".join(value.casefold().split())
    return next((key for key, pattern in LABELS.items() if re.fullmatch(pattern, norm)), None)

def inspect(raw, exact_archive=False):
    if not raw or len(raw) > MAX_BYTES:
        raise ContractError("byte_bound")
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            paths = [x.filename for x in members]
            if (not members or len(members) > 300 or len(set(paths)) != len(paths)
                    or sum(x.file_size for x in members) > MAX_EXPANDED):
                raise ContractError("zip_bound")
            if exact_archive and (len(members) != PIN_ARCHIVE_MEMBERS
                    or sum(x.file_size for x in members) != MAX_EXPANDED
                    or sum(x.compress_size for x in members) != PIN_COMPRESSED_MEMBER_BYTES):
                raise ContractError("exact_zip_inventory")
            for item in members:
                p = PurePosixPath(item.filename)
                if p.is_absolute() or ".." in p.parts or "\\" in item.filename or item.flag_bits & 1:
                    raise ContractError("zip_member")
                if item.filename.lower().endswith((".bin", ".exe", ".vba")) or item.filename.startswith("xl/externalLinks/"):
                    raise ContractError("active_or_external_content")
        wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=False, keep_links=False)
    except ContractError:
        raise
    except Exception:
        raise ContractError("workbook_parse") from None
    sheets = []
    try:
        if not 1 <= len(wb.worksheets) <= MAX_SHEETS:
            raise ContractError("sheet_bound")
        for sheet in wb.worksheets:
            if not sheet.max_row or not sheet.max_column or sheet.max_row > MAX_ROWS or sheet.max_column > MAX_COLS:
                raise ContractError("dimension_bound")
            kinds = collections.Counter()
            markers = []
            populated = 0
            for rowno, row in enumerate(sheet.iter_rows(), 1):
                if any(cell.value is not None for cell in row):
                    populated += 1
                for colno, cell in enumerate(row, 1):
                    value = cell.value
                    kind = "null" if value is None else "formula" if cell.data_type == "f" else "error" if cell.data_type == "e" else "boolean" if type(value) is bool else "number" if isinstance(value,(int,float)) else "text" if isinstance(value,str) else "other"
                    kinds[kind] += 1
                    if rowno <= 20 and kind == "text":
                        marker = label(value)
                        if marker:
                            markers.append({"row":rowno,"column":colno,"category":marker})
            sheets.append({"ordinal":len(sheets)+1,"rows_declared":sheet.max_row,"columns_declared":sheet.max_column,
                           "nonempty_rows":populated,"cell_kinds":dict(kinds),"recognized_header_markers":markers})
    finally:
        wb.close()
    return {"status":"PASS_STRUCTURE_ONLY","source_url":URL,"source_bytes":len(raw),
            "sha256":hashlib.sha256(raw).hexdigest(),"sheets":sheets,
            "retained_source_rows":0,"retained_source_values":0,"azure_writes":0,
            "confirmed_property_links":0,"public_promotion":False,
            "scope":"Workbook structure only; no qualified facility rows. Reimbursement-adjusted age and allowable area are not construction year or measured building area."}

def main():
    try:
        print(json.dumps(inspect(retrieve(), exact_archive=True),sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code}))
        return 1
    except Exception as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc,ContractError) else "transport_or_parse"}))
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
