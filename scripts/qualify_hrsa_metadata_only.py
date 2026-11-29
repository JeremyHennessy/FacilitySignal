"""Metadata-only audit: no site CSV retrieval, no institutional records."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import zipfile

from openpyxl import load_workbook
from qualify_hrsa_sites import META, retrieve, norm, require

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "research/hrsa_site_field_contract_20261128.json"
ROLE_NAMES = {
    "label": {"field name", "column name", "data element", "data element name", "field", "column", "attribute name"},
    "definition": {"definition", "field definition", "data definition", "description", "field description", "data element definition", "column description"},
    "type": {"data type", "datatype", "field type"},
    "domain": {"valid values", "allowable values", "domain", "code values", "permissible values"},
}


def inspect_metadata(raw, contract, *, unpaired_candidate=False):
    expected = contract["pinned_dictionary_sha256"]
    digest = hashlib.sha256(raw).hexdigest()
    pin_matched = digest == expected
    require(pin_matched or unpaired_candidate, "dictionary differs from pinned release")
    fields = contract["fields"]
    require(len(fields) == 55 and len({norm(f["header"]) for f in fields}) == 55, "contract drift")
    labels = {norm(f["header"]): f["ordinal"] for f in fields}
    hits = {n: [] for n in labels.values()}
    schemas = []
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist()
        require(len(entries) <= 100 and sum(i.file_size for i in entries) <= 10_000_000, "metadata expansion bound")
        require(len({i.filename for i in entries}) == len(entries) and z.testzip() is None, "invalid workbook ZIP")
    book = load_workbook(io.BytesIO(raw), read_only=True, data_only=True, keep_links=False)
    try:
        for s, sheet in enumerate(book.worksheets, 1):
            sheet.reset_dimensions()
            header = None
            for r, row in enumerate(sheet.iter_rows(values_only=True), 1):
                require(r <= 2000 and len(row) <= 100, "metadata dimensions bound")
                roles = {}
                for c, cell in enumerate(row, 1):
                    if isinstance(cell, str):
                        for role, aliases in ROLE_NAMES.items():
                            if norm(cell) in aliases:
                                roles.setdefault(role, []).append(c)
                if "label" in roles and "definition" in roles and all(len(v) == 1 for v in roles.values()):
                    header = (r, {k: v[0] for k, v in roles.items()})
                    schemas.append({"sheet": s, "row": r, "roles": header[1]})
                    continue
                for c, cell in enumerate(row, 1):
                    if not isinstance(cell, str) or norm(cell) not in labels:
                        continue
                    hit = {"sheet": s, "row": r, "column": c, "definition_cell_present": False, "domain_cell_present": False}
                    if header and c == header[1]["label"]:
                        for role in ("definition", "domain"):
                            pos = header[1].get(role, 0)
                            val = row[pos - 1] if 0 < pos <= len(row) else None
                            if isinstance(val, str) and val.strip():
                                hit[role + "_cell_present"] = True
                                hit[role + "_sha256"] = hashlib.sha256(val.encode("utf-8")).hexdigest()
                    hits[labels[norm(cell)]].append(hit)
    finally:
        book.close()
    entries = [{"ordinal": k, "matches": v} for k, v in sorted(hits.items())]
    return {"source_id": "FS-009", "dictionary_sha256": digest,
            "expected_dictionary_sha256": expected, "pin_matched": pin_matched,
            "release_pairing": "historical_pin" if pin_matched else "unpaired_candidate_only",
            "recognized_schema_headers": schemas, "fields": entries,
            "label_matched_fields": sum(bool(x["matches"]) for x in entries),
            "unique_label_fields": sum(len(x["matches"]) == 1 for x in entries),
            "unique_definition_candidates": sum(len(x["matches"]) == 1 and x["matches"][0]["definition_cell_present"] for x in entries),
            "dictionary_definition_verified_fields": 0, "observed_domain_qualified_fields": 0,
            "source_records_retrieved": 0, "retained_institutional_rows": 0,
            "public_app_promotion": False,
            "scope": ("Pinned metadata positions and candidate definition hashes only; semantic review remains pending." if pin_matched else
                      "Unpaired metadata candidate positions and hashes only; no compatibility with historical site CSV established.")}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--audit", type=Path, required=True)
    p.add_argument("--record-unpaired-candidate", action="store_true")
    a = p.parse_args()
    contract = json.loads(CONTRACT.read_text(encoding="utf-8"))
    raw, receipt = retrieve(META, 1_000_000)
    report = inspect_metadata(raw, contract, unpaired_candidate=a.record_unpaired_candidate)
    require(receipt["sha256"] == report["dictionary_sha256"], "retrieval receipt mismatch")
    report["retrieval"] = receipt
    with a.audit.open("x", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print("HRSA_METADATA_AUDIT", json.dumps(report), flush=True)
    require(report["pin_matched"], "unpaired metadata candidate recorded; historical pin unchanged")


if __name__ == "__main__":
    main()
