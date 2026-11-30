"""Independent incremental readback of exactly the additions after the accepted full audit.

Read-only Azure access; historical ledger identity and every existing pin must
match before reusing the earlier checksum evidence. No publisher downloads.
"""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

import azure_national_archive as a
from build_combined import require
from scripts import audit_azure_archive_inventory as inv, azure_verified_extension as ext
from scripts.azure_source_archive import prefix_for
from scripts.azure_inventory import verify_inventory
from scripts.restore_pinned_archive_samples import restore_projection

BASE_COMMIT = "233e02049163089537d0d1754a08053338a2173c"
BASE_BLOB = "7cbf0401d50dbe9061ef7ab0a7fffad4bed78317"
LEDGER_PATH = "research/azure_archive_inventory_20261126.json"
TARGET_COMMIT = "05f83e4776a8ced24ab286346062fb2de2b26c05"
TARGET_BLOB = "420b6591d6b75dc10f8c4f564f5143c346611e0b"

def historical_target():
    spec = TARGET_COMMIT + ":" + LEDGER_PATH
    require(subprocess.check_output(["git", "rev-parse", spec], cwd=inv.ROOT, text=True).strip() == TARGET_BLOB,
            "historical 216-file target ledger blob changed")
    return json.loads(subprocess.check_output(["git", "show", spec], cwd=inv.ROOT))
EXPECTED = {
    "pecos-ppef-enrollment-corroboration": {"enrollment_corroboration": 40709},
    "cms-nursing-ownership-organizations": {"organization_role": 71270, "source_field_literals": 71270},
}

def baseline():
    spec = BASE_COMMIT + ":" + LEDGER_PATH
    require(subprocess.check_output(["git", "rev-parse", spec], cwd=inv.ROOT, text=True).strip() == BASE_BLOB,
            "historical archive ledger blob changed")
    prior = json.loads(subprocess.check_output(["git", "show", spec], cwd=inv.ROOT))
    evidence = json.loads((inv.ROOT / "docs/azure_full_readback_receipt_20261126.json").read_text())
    return prior, evidence

def delta(prior, current, evidence):
    old, new = inv.totals(prior), inv.totals(current)
    full = evidence["full_readback"]
    require(evidence["executed_commit"] == BASE_COMMIT and full["status"] == "PASS" and
            full["mode"] == "full_sha256" and full["payload_sha256_recomputed"] is True and
            full["totals"] == old, "prior complete checksum scope")
    require(prior["layers"] == current["layers"], "historical archive layers changed")
    identity = lambda p: (p["key"], p["source_sha256"])
    previous = {identity(p): p for p in prior["receipts"]}
    latest = {identity(p): p for p in current["receipts"]}
    require(all(latest.get(k) == p for k, p in previous.items()), "historical pin missing or changed")
    added = [p for k, p in latest.items() if k not in previous]
    require(len(added) == len(EXPECTED) and {p["key"] for p in added} == set(EXPECTED),
            "incremental scope changed; add explicit restore checks")
    require(new["payload_files"] - old["payload_files"] == sum(len(p["files"]) for p in added)
            and new["payload_bytes"] - old["payload_bytes"] == sum(f["bytes"] for p in added for f in p["files"]),
            "incremental totals do not reconcile")
    return added

def run(store, prior, current, evidence, root):
    added = delta(prior, current, evidence)
    national = ext.national_manifest(store)
    pointer, pointer_sha, pointer_head = ext.read_small(store, ext.EXT_POINTER)
    require(pointer["release"] == current["layers"][1]["release"] and
            pointer["base_receipt_sha256"] == national["receipt_sha256"], "extension pointer lineage")
    extension, extension_sha, extension_head = ext.read_small(store, pointer["receipt"], pointer["receipt_sha256"])
    from scripts.recover_azure_extension import validate_receipt, load_pin
    validate_receipt(extension, national, load_pin())
    for pin, receipt in zip(current["layers"], (national["receipt"], extension)):
        require(receipt["release"] == pin["release"] and receipt["file_count"] == pin["files"] and
                receipt["total_bytes"] == pin["payload_bytes"], "prior layer receipt drift")
    restored = {}
    for pin in added:
        prefix = prefix_for(pin["key"], pin["source_sha256"])
        rec, digest, head = ext.read_small(store, prefix + "/complete.json")
        inv.source_matches(rec, pin, national)
        etags = {rec["payload_prefix"] + "/" + f["path"]: store.head(rec["payload_prefix"] + "/" + f["path"])["etag"]
                 for f in pin["files"]}
        restored[pin["key"]] = restore_projection(store, national, pin, root / pin["key"], EXPECTED[pin["key"]])
        verify_inventory(store, rec["payload_prefix"], pin["files"], etags)
        require(ext.read_small(store, prefix + "/complete.json", digest)[2] == head, "source receipt changed")
    ext.unchanged(store, national)
    require(ext.read_small(store, pointer["receipt"], extension_sha)[2] == extension_head, "extension receipt changed")
    require(ext.read_small(store, ext.EXT_POINTER, pointer_sha)[2] == pointer_head, "extension pointer changed")
    return {"status": "PASS", "scope": "incremental readback plus independent database restore",
            "prior_full_run": evidence["run_id"], "prior_full_commit": BASE_COMMIT,
            "prior_payload_files": prior["totals"]["payload_files"],
            "new_payload_files": sum(len(p["files"]) for p in added),
            "new_payload_bytes": sum(f["bytes"] for p in added for f in p["files"]),
            "combined_historical_checksum_coverage": current["totals"]["payload_files"],
            "current_inventory_totals": current["totals"], "restored": restored,
            "prior_payloads_reread": 0, "publisher_downloads": 0, "writes": 0,
            "national_and_extension_pointers_unchanged": True, "public_promotion": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    require(not args.receipt.exists(), "receipt exists")
    a.run_key(os.environ)
    prior, evidence = baseline()
    current = historical_target()
    store = inv.ReadOnlyAzure(os.environ)
    try:
        with tempfile.TemporaryDirectory(prefix="facilitysignal-incremental-restore-") as d:
            result = run(store, prior, current, evidence, Path(d))
    finally:
        store.close()
    with args.receipt.open("xb") as out:
        out.write(a.encode(result))
    print("FACILITYSIGNAL_INCREMENTAL_ARCHIVE_VERIFIED", json.dumps(result, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
