"""Exact-edition HRSA awarded-grant field definitions; no grant CSV transfer."""
import argparse
import hashlib
import json
import tempfile
from pathlib import Path
from openpyxl import load_workbook
from scripts import qualify_hrsa_grants as prior
from scripts.qualify_hrsa_awarded_grants import AWARDED_DICT

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "research/hrsa_awarded_grants_fs061_structural_20261130.json"

def review(path, proof):
    pin = proof["dictionary_receipt"]
    prior.require(pin["url"] == AWARDED_DICT and path.stat().st_size == pin["bytes"], "dictionary size or URL drift")
    prior.require(hashlib.sha256(path.read_bytes()).hexdigest() == pin["sha256"], "dictionary digest drift")
    headers = [f["header"] for f in proof["profile"]["fields"]]
    prior.require(len(headers) == len(set(headers)) == proof["profile"]["named_columns"], "source field list")
    observed = prior.inspect_dictionary(path, headers)
    prior.require(observed == proof["dictionary"], "dictionary alignment drift")
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        sheet = book.worksheets[0]
        sheet.reset_dimensions()
        rows = list(sheet.iter_rows(values_only=True))
        prior.require(len(rows) <= 100 and all(len(r) <= 30 for r in rows), "dictionary dimensions")
        header = rows[0]
        required = ("Attribute Name", "Physical Column Name", "Definition", "Data Restriction", "Data Type", "Business Rule / Format", "Valid Values")
        prior.require(all(header.count(x) == 1 for x in required), "dictionary metadata header")
        fields = {}
        for label in headers:
            hits = [x for x in observed["exact_label_candidates"][label] if x[0] == 1 and x[2] == 1]
            prior.require(len(hits) == 1, "nonunique field label")
            row_no = hits[0][1]
            row = rows[row_no - 1]
            prior.require(row[0] == label, "literal label drift")
            cells = {}
            for key in required[1:]:
                i = header.index(key)
                v = row[i] if i < len(row) else None
                prior.require(v is None or len(str(v)) <= 10000, "metadata cell bound")
                cells[key] = None if v is None else str(v)
            fields[label] = {"worksheet": 1, "row": row_no, "metadata": cells}
        return {"status":"dictionary_definition_extraction_pass", "fields_reviewed":len(fields), "dictionary_receipt":pin, "fields":fields, "csv_rows_retrieved":0, "financial_values_qualified":False, "confirmed_facility_links":0, "public_row_release":False}
    finally:
        book.close()

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audit", type=Path, required=True)
    args = p.parse_args()
    proof = json.loads(PIN.read_text())
    prior.LIMITS[AWARDED_DICT] = 2000000
    with tempfile.TemporaryDirectory(prefix="fs-hrsa-dictionary-") as d:
        path = Path(d)/"metadata.xlsx"
        receipt = prior.acquire(AWARDED_DICT, path)
        result = review(path, proof)
        result["retrieval"] = receipt
    with args.audit.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
        f.write("\n")
    print("FACILITYSIGNAL_HRSA_AWARDED_DICTIONARY", json.dumps(result), flush=True)

if __name__ == "__main__":
    main()
