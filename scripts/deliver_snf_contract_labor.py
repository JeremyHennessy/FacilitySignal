"""Exact private SNF financial delivery in the existing FacilitySignal Blob prefix.

No Pages admission, source row artifact, pointer change, private archive export,
or alternate endpoint. Only the independently rehearsed six-field PUF projection.
"""
import argparse
import hashlib
import io
import json
import os
import re
from pathlib import Path

import azure_national_archive as a
from build_combined import require
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import read_small
from scripts import qualify_snf_contract_labor_projection as q
from scripts import qualify_hcris_measure_crosswalk as cross
from scripts.regulatory_blob_delivery import PREFIX, decode

ROOT = q.ROOT
SHA = "ce2d72f7e76a7a5d6543deeed4c440816d90d898b4b835a31691c1c851b49016"
BASE = PREFIX + "/" + SHA
PAYLOAD = BASE + "/files"
FILE = "snf-contract-labor.json"
OBJECT = PAYLOAD + "/" + FILE
COMPLETE = BASE + "/complete.json"


def safe(name):
    require(name in (OBJECT, COMPLETE), "exact financial delivery storage boundary")
    return name


class FinancialAzure(a.Azure):
    def blob(self, name):
        return self.container.get_blob_client(safe(name))

    def create(self, name, stream, size, kind):
        safe(name)
        return super().create(name, stream, size, kind)

    def delete_probe(self, name, etag):
        raise ValueError("financial delivery is create-only")

    def list(self, prefix):
        require(prefix == PAYLOAD, "exact financial delivery inventory boundary")
        for p in self.container.list_blobs(name_starts_with=prefix + "/", include=["metadata"]):
            yield {"name": p.name, "bytes": p.size, "etag": str(p.etag),
                   "folder": str((p.metadata or {}).get("hdi_isfolder", "")).lower() == "true"}


def context(root):
    scope = decode((root / "research/snf_contract_labor_scope_20261129.json").read_bytes())
    policy = scope["delivery_scope_decision_20261210"]
    prior = scope["field_use_decision_20261210"]["actual_rehearsal_receipt_20261210"]
    require(policy["status"] == "SOURCE_USE_ADMITTED_NARROW_PUF_PROJECTION_DELIVERY_CANDIDATE_ONLY"
            and policy["delivery_candidate_allowed"] is True
            and policy["public_serving_allowed"] is False
            and policy["azure_delivery_verified"] is False and policy["native_accepted"] is False,
            "private delivery only")
    require(prior["artifact_independently_rehashed"] is True
            and prior["receipt_parsed_and_log_matched"] is True
            and all(policy[k] == prior[k] for k in ("source_sha256", "capacity_sha256", "reports",
                                                   "projection_sha256", "projection_bytes"))
            and policy["projection_sha256"] == SHA and policy["projection_bytes"] == 1804656
            and policy["reports"] == 13408
            and policy["counts"] == {"equal_positive_integer": 10003, "puf_missing_archive_absent": 3405}
            and policy["counts"] == {k: v for k, v in prior["counts"].items() if v}
            and set(policy["allowlist"]) == set(q.KEYS) | {"contract_labor_usd"}
            and len(policy["allowlist"]) == 6 and policy["unit"] == "USD",
            "exact independent rehearsal and field pin")
    capacity = (root / "web/hcris-capacity/snf.json").read_bytes()
    require(hashlib.sha256(capacity).hexdigest() == policy["capacity_sha256"] == cross.SNF_CAPACITY_SHA,
            "independent capacity bytes")
    return policy, decode(capacity)


def record(pin):
    return {"path": FILE, "bytes": pin["projection_bytes"], "sha256": pin["projection_sha256"]}


def read_payload(store, pin, capacity):
    before = store.head(OBJECT)
    require(before["bytes"] == pin["projection_bytes"], "financial readback size")
    data = bytearray()
    for chunk in store.chunks(OBJECT, before["etag"]):
        data.extend(chunk)
        require(len(data) <= pin["projection_bytes"], "financial readback exceeds exact pin")
    require(store.head(OBJECT) == before, "financial readback ETag changed")
    q.validate_delivery_bytes(bytes(data), capacity, pin)
    verify_inventory(store, PAYLOAD, [record(pin)], {OBJECT: before["etag"]})
    return before["etag"]


def receipt(pin, run, commit, etag):
    return {"format_version": 1, "domain": "FACILITYSIGNAL_SNF_FINANCIAL_DELIVERY",
            "status": "COMPLETE", "run": run, "commit": commit,
            "payload_prefix": PAYLOAD, "files": [record(pin)], "payload_etag": etag,
            "source_sha256": pin["source_sha256"], "capacity_sha256": pin["capacity_sha256"],
            "publisher_version": pin["publisher_version"], "reports": pin["reports"],
            "counts": pin["counts"], "unit": "USD", "sha256_readback": True,
            "exact_inventory": True, "public_serving": False, "native_accepted": False}


def readback(store, pin, capacity, expected_sha=None):
    store.private()
    rec, digest, head = read_small(store, COMPLETE, expected_sha)
    require(re.fullmatch(r"bootstrap-[0-9]+-[0-9]+", rec["run"])
            and re.fullmatch(r"[0-9a-f]{40}", rec["commit"]), "receipt lineage")
    etag = read_payload(store, pin, capacity)
    require(rec == receipt(pin, rec["run"], rec["commit"], etag), "financial receipt mismatch")
    require(store.head(COMPLETE) == head, "financial receipt changed")
    store.private()
    return {"status": "PASS", "receipt_sha256": digest, **{k: rec[k] for k in (
        "run", "commit", "source_sha256", "capacity_sha256", "publisher_version",
        "reports", "counts", "files", "public_serving", "native_accepted")}}


def deliver(store, pin, capacity, materialize, run, commit):
    store.private()
    if store.exists(COMPLETE):
        return {**readback(store, pin, capacity), "publisher_downloads": 0, "new_objects": 0}
    downloads = writes = 0
    if not store.exists(OBJECT):
        raw = materialize()
        downloads = 1
        q.validate_delivery_bytes(raw, capacity, pin)
        store.create(OBJECT, io.BytesIO(raw), len(raw), "application/json")
        writes = 1
    etag = read_payload(store, pin, capacity)
    store.private()
    rec = receipt(pin, run, commit, etag)
    data = a.encode(rec)
    a.put_bytes(store, COMPLETE, data)
    return {**readback(store, pin, capacity, hashlib.sha256(data).hexdigest()),
            "publisher_downloads": downloads, "new_objects": writes + 1}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("operation", choices=("deliver", "readback"))
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--delivery-receipt", type=Path)
    args = p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),
                "isolated new receipt")
        run, commit = a.run_key(os.environ)
        pin, capacity = context(ROOT)
        os.umask(0o077)
        store = FinancialAzure(os.environ)
        try:
            if args.operation == "deliver":
                require(args.delivery_receipt is None, "unexpected prior receipt")
                def materialize():
                    audit = decode((ROOT / "research/coverage_status.json").read_bytes())["snf_cost_qualified_baseline"]["audit"]
                    return q.delivery_candidate(ROOT, cross.download(
                        audit["publisher"]["url"], "text/csv", audit["bytes"]))
                result = deliver(store, pin, capacity, materialize, run, commit)
            else:
                require(args.delivery_receipt is not None, "independent prior receipt required")
                prior = decode(args.delivery_receipt.read_bytes())
                require(prior["status"] == "PASS", "prior delivery status")
                result = readback(store, pin, capacity, prior["receipt_sha256"])
                require(all(prior[k] == v for k, v in result.items()), "fresh readback differs")
                result.update(publisher_downloads=0, new_objects=0)
            with args.receipt.open("xb") as out:
                out.write(a.encode(result))
            print("SNF_FINANCIAL_PRIVATE_DELIVERY", json.dumps(result, sort_keys=True), flush=True)
        finally:
            store.close()
    except Exception:
        p.exit(1, "SNF financial delivery stopped; no public release acceptance.\n")


if __name__ == "__main__":
    main()
