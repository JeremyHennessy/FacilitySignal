"""Exact-edition structural screening only. No source rows or facility attribution."""
import argparse
import hashlib
import io
import json
import time
import urllib.error
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 2 * 1024 * 1024
EXPANDED_LIMIT = 64 * 1024 * 1024
CELL_LIMIT = 2_000_000

def profile(data, expected):
    if not data or len(data) > LIMIT:
        raise ValueError("download_size")
    digest = hashlib.sha512(data).hexdigest()
    if digest != expected:
        raise ValueError("publisher_sha512_mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if sum(i.file_size for i in z.infolist()) > EXPANDED_LIMIT:
            raise ValueError("expanded_size")
        if z.testzip() is not None:
            raise ValueError("zip_crc")
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=False, keep_links=False)
    sheets = []
    try:
        for ws in wb.worksheets:
            if not ws.max_row or not ws.max_column or ws.max_row * ws.max_column > CELL_LIMIT:
                raise ValueError("sheet_dimensions")
            types = Counter()
            populated_rows = 0
            for row in ws.iter_rows():
                cells = [c for c in row if c.value is not None]
                populated_rows += bool(cells)
                types.update(c.data_type for c in cells)
            sheets.append({"sheet": ws.title, "state": ws.sheet_state,
                           "dimension_rows": ws.max_row, "dimension_columns": ws.max_column,
                           "nonempty_rows": populated_rows, "cell_types": dict(sorted(types.items()))})
    finally:
        wb.close()
    if not sheets or not any(s["nonempty_rows"] for s in sheets):
        raise ValueError("empty_workbook")
    return {"bytes": len(data), "sha512": digest, "sha256": hashlib.sha256(data).hexdigest(),
            "sheets": sheets, "retained_source_rows": 0}

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "FacilitySignal public aggregate workbook qualification", "Accept": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"})
    with urllib.request.urlopen(req, timeout=45) as res:
        final = urlparse(res.geturl())
        if final.scheme != "https" or final.hostname != "stacks.cdc.gov":
            raise ValueError("unexpected_redirect")
        data = res.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise ValueError("download_size")
        return data

def run(manifest, output, fetcher=fetch, pause=time.sleep):
    results = []
    denied = False
    for item in manifest["files"]:
        row = {k: item[k] for k in ("id", "metric", "setting", "url")}
        if denied:
            row.update(status="deferred_same_host")
        else:
            try:
                row.update(profile(fetcher(item["url"]), item["sha512"]), status="PASS")
            except urllib.error.HTTPError as e:
                row.update(status="FAIL", reason="HTTP_" + str(e.code))
                denied = e.code in (401, 403, 429)
            except Exception as e:
                row.update(status="FAIL", reason=type(e).__name__ + (":" + str(e) if isinstance(e, ValueError) else ""))
            pause(1)
        results.append(row)
        report = {"source_id": manifest["source_id"], "reporting_year": manifest["reporting_year"],
                  "publication_date": manifest["publication_date"], "results": results,
                  "passed": sum(r["status"] == "PASS" for r in results), "retained_source_rows": 0,
                  "semantic_status": "pending_table_grain_and_suppression_review"}
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    return report["passed"] == len(manifest["files"])

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    manifest = json.loads((ROOT / "research/cdc_nhsn_2024_workbook_manifest.json").read_text())
    raise SystemExit(0 if run(manifest, a.output) else 1)
