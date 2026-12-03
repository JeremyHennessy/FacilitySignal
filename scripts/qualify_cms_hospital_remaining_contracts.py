"""Qualify exact eleven outstanding CMS CSV header/count contracts.
Read only the bounded first physical CSV line; never emit source rows.
No Azure, archive, association, public delivery, or retry on denial.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import collect_cms as cms
from build_combined import require

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "research/cms_hospital_remaining_catalog_distribution_pins_20261203.json"
IDS = ("6qxe-iqz8", "anxg-51lp", "by6q-6tc4", "hbf-map", "muwa-iene", "nrth-mfg3", "ptds-r8im", "s5xg-sys6", "tqkv-mgxq", "uyx4-5s7f", "zt3q-3e1z")
MAX_HEADER = 65536

def pins():
    p = json.loads(PIN.read_bytes())
    require(p["format_version"] == 1 and p["source_catalog_artifact"] == 15615936019
            and p["source_catalog_artifact_sha256"] == "49fc0d52be30199c03b6618f962b1d5ddf89b172aa73f63464b6531ca53137af"
            and p["source_catalog_metadata_sha256"] == "7ffbcc3afd9e44f631a1ece3df7a0c492bdc01d42dfd54e8e5ceb0c93d6b47e8"
            and p["source_catalog_artifact_sha256_verified"] is True
            and set(p["datasets"]) == set(IDS), "catalog receipt identity")
    for k, item in p["datasets"].items():
        require(set(item) == {"id", "title", "released", "modified", "url"} and item["id"] == k
                and item["released"] == "2026-11-12" and isinstance(item["modified"], str)
                and cms.allowed(item["url"]) == item["url"] and item["url"].endswith(".csv")
                and "/sites/default/files/resources/" in item["url"], "distribution pin")
    require(len({v["url"] for v in p["datasets"].values()}) == len(IDS), "distinct distributions")
    return p["datasets"]

def header(raw):
    require(0 < len(raw) <= MAX_HEADER and raw.endswith(b"\n"), "bounded complete first CSV line")
    line = raw.decode("utf-8-sig").rstrip("\r\n")
    require(line and all(c.isprintable() for c in line), "header control characters")
    fields = next(csv.reader([line], strict=True))
    require(1 <= len(fields) <= 256 and len(set(fields)) == len(fields)
            and all(0 < len(f) <= 240 and f.strip() and "<" not in f and ">" not in f for f in fields), "bounded unique field names")
    return fields

def qualify(ident):
    expected = dict(pins()[ident])
    expected.pop("title")
    meta = cms.metadata(ident)
    require(meta == expected, "exact catalog distribution changed")
    n = cms.count(ident)
    require(type(n) is int and 0 < n <= 1000000, "publisher count bound")
    with cms.response(meta["url"]) as response:
        require(response.geturl() == meta["url"], "distribution redirect")
        content_type = response.headers.get_content_type()
        require(content_type in ("text/csv", "application/csv", "text/plain", "application/octet-stream", "application/vnd.ms-excel"), "CSV content type")
        raw = response.readline(MAX_HEADER + 1)
    fields = header(raw)
    require(cms.metadata(ident) == meta and cms.count(ident) == n, "edition or count changed during probe")
    return {"status":"PASS", "dataset_id":ident, "source_metadata":meta,
            "publisher_api_count":n, "header_fields":fields, "header_columns":len(fields),
            "header_sha256":hashlib.sha256(raw).hexdigest(), "header_bytes":len(raw),
            "csv_data_rows_read":0, "full_csv_acquired":False, "azure_writes":0,
            "public_promotion":False,
            "limits":"Publisher API count and exact bounded CSV header only; full CSV count, grain, field semantics, archival, association and native delivery still require independent qualification."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", choices=IDS, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT), "isolated receipt")
        result = qualify(args.dataset)
        with args.receipt.open("x", encoding="utf-8") as f:
            json.dump(result, f, sort_keys=True, ensure_ascii=True)
        print("CMS_REMAINING_CATALOG_CONTRACT", json.dumps(result, sort_keys=True), flush=True)
    except Exception as error:
        p.exit(1, "CMS remaining catalog qualification stopped; " + json.dumps(cms.failure_evidence(error), sort_keys=True) + "; no row literals emitted.\n")

if __name__ == "__main__":
    main()
