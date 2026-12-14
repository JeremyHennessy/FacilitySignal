"""Stage the exact PUF projection for private, actual runtime qualification only.

Use the existing trusted Azure environment and a verified, unsealed restored
Pages bundle outside the checkout. No publisher access, Blob write, upload,
public serving, or deployment. The original bundle manifest deliberately no
longer verifies after staging: this directory must never be sealed/deployed.
"""
import argparse
import hashlib
import os
from pathlib import Path

import azure_national_archive as a
from build_combined import require
from scripts import build_regulatory_pages_bundle as bundle
from scripts import deliver_snf_contract_labor as d
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import read_small

RECEIPT_SHA = "b05a98bcfe47c88d8823063ec5811f293b244d5f6967b4dd6214851812604e9b"
RUNTIME_PATH = "web/hcris-financial/snf-contract-labor.json"


def candidate_policy(root):
    pin, capacity = d.context(root)
    scope = d.decode((root / "research/snf_contract_labor_scope_20261129.json").read_bytes())
    decision = scope["isolated_runtime_candidate_20261210"]
    require(decision["status"] == "ISOLATED_REAL_RUNTIME_QUALIFICATION_ALLOWED_PUBLIC_SERVING_OPEN"
            and decision["public_serving_allowed"] is False
            and decision["native_accepted"] is False
            and decision["qualification_only"] is True
            and decision["receipt_sha256"] == RECEIPT_SHA
            and decision["projection_sha256"] == d.SHA
            and decision["runtime_path"] == RUNTIME_PATH
            and decision["allowlist"] == pin["allowlist"], "separate runtime candidate decision")
    prior = scope["actual_delivery_readback_20261210"]
    require(prior["run"] == 48557718885 and prior["projection_sha256"] == d.SHA
            and prior["projection_bytes"] == pin["projection_bytes"]
            and prior["reports"] == pin["reports"] and prior["counts"] == pin["counts"]
            and prior["public_serving_allowed"] is False
            and prior["readback_new_objects"] == prior["readback_publisher_downloads"] == 0
            and {x["id"] for x in prior["aggregate_artifacts"]} == {16409979208, 16410039135}
            and all(x["independently_rehashed"] and x["parsed_equals_trusted_log"]
                    for x in prior["aggregate_artifacts"]), "independent private receipt evidence")
    return pin, capacity


def verified_bytes(store, pin, capacity):
    store.private()
    rec, digest, marker = read_small(store, d.COMPLETE, RECEIPT_SHA)
    before = store.head(d.OBJECT)
    require(before["bytes"] == pin["projection_bytes"], "exact runtime byte bound")
    raw = bytearray()
    for chunk in store.chunks(d.OBJECT, before["etag"]):
        raw.extend(chunk)
        require(len(raw) <= pin["projection_bytes"], "runtime byte bound")
    require(rec == d.receipt(pin, rec["run"], rec["commit"], before["etag"])
            and rec["commit"] == "f8c0407bbd19c7221c17baebab9884ff6366d49e",
            "exact trusted delivery receipt")
    d.q.validate_delivery_bytes(bytes(raw), capacity, pin)
    verify_inventory(store, d.PAYLOAD, [d.record(pin)], {d.OBJECT: before["etag"]})
    require(store.head(d.OBJECT) == before and store.head(d.COMPLETE) == marker,
            "source ETag changed")
    store.private()
    return bytes(raw), digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--manifest", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    try:
        a.run_key(os.environ)
        root = d.ROOT
        runtime, manifest, receipt = (x.resolve() for x in (args.runtime, args.manifest, args.receipt))
        require(all(not x.is_relative_to(root) for x in (runtime, manifest, receipt))
                and not receipt.is_relative_to(runtime) and not receipt.exists()
                and not manifest.is_relative_to(runtime), "isolated candidate only")
        require(not args.runtime.is_symlink() and not (runtime / "regulatory-delivery.json").exists(),
                "unsealed runtime required")
        bundle.verify(runtime, manifest)
        pin, capacity = candidate_policy(root)
        require(hashlib.sha256((runtime / "web/hcris-capacity/snf.json").read_bytes()).hexdigest()
                == pin["capacity_sha256"], "runtime capacity pin")
        out = runtime / RUNTIME_PATH
        require(not out.parent.exists(), "new qualification-only financial directory")
        os.umask(0o077)
        store = d.FinancialAzure(os.environ)
        try:
            raw, digest = verified_bytes(store, pin, capacity)
        finally:
            store.close()
        out.parent.mkdir(mode=0o700)
        with out.open("xb") as f:
            f.write(raw)
        require(hashlib.sha256(out.read_bytes()).hexdigest() == d.SHA,
                "local candidate byte drift")
        require(bundle.inventory(runtime) == {r["path"] for r in bundle.load(manifest)["files"]} | {RUNTIME_PATH},
                "isolated candidate inventory")
        result = {"status": "PRIVATE_ACTUAL_RUNTIME_CANDIDATE_STAGED", "receipt_sha256": digest,
                  "projection_sha256": d.SHA, "bytes": len(raw), "reports": pin["reports"],
                  "counts": pin["counts"], "azure_writes": 0, "publisher_downloads": 0,
                  "public_serving_allowed": False, "native_accepted": False}
        with receipt.open("xb") as f:
            f.write(a.encode(result))
        print("SNF_FINANCIAL_RUNTIME_CANDIDATE_STAGED", flush=True)
    except Exception:
        p.exit(1, "Financial runtime candidate stopped; do not seal or deploy.\n")


if __name__ == "__main__":
    main()
