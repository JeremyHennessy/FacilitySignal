"""Narrow read-only restoration for the authorized aggregate hospital profile.

The Azure step reads only pinned release metadata, the extension DB, hospital
parent index and its seven FY2024 projections and audits. No pointer mutation.
"""
import json
import os
from pathlib import Path
import sys

import azure_national_archive as archive
from build_combined import require
from scripts import audit_azure_archive_inventory as inv
from scripts import audit_hospital_alpha_recovery as alpha
from scripts import azure_source_archive as source
from scripts import azure_verified_extension as ext
from scripts import recover_azure_extension as recovered
from scripts.azure_inventory import verify_inventory


def profile_pins(ledger):
    inv.totals(ledger)
    pins = [r for r in ledger["receipts"] if r["source_sha256"] == alpha.SOURCE]
    allowed = {k for k,(form,_,_) in source.LARGE_NUMERIC_SCOPES.items() if form == "hospital"}
    require(len(pins) == 8 and {p["key"] for p in pins} == allowed | {alpha.PARENT}
            and sum(p["observations"] for p in pins if p["key"] in allowed) == alpha.TOTAL,
            "hospital restoration boundary")
    return pins


def restore(store, folder):
    _, parent, *_ = alpha.reconcile(folder)
    alpha.original.pinned(folder / "source.zip")
    ledger = json.loads(inv.LEDGER.read_bytes())
    pins = profile_pins(ledger)
    require(parent in pins, "parent receipt")
    national = ext.national_manifest(store)
    pointer, psha, phead = ext.read_small(store, ext.EXT_POINTER)
    proof = alpha.receipt(folder, 15133255742)
    require(pointer["domain"] == ext.EXT_DOMAIN and pointer["release"] == recovered.RELEASE
            and pointer["commit"] == recovered.COMMIT and pointer["receipt"] == recovered.COMPLETE
            and pointer["receipt_sha256"] == proof["receipt_sha256"]
            and pointer["base_receipt_sha256"] == national["receipt_sha256"], "pinned extension pointer")
    rec, digest, head = ext.read_small(store, recovered.COMPLETE, pointer["receipt_sha256"])
    files = recovered.validate_receipt(rec, national, recovered.load_pin())
    db = next(f for f in files if f["path"] == "extension.sqlite3")
    require(db["sha256"] == alpha.EXTENSION and db["bytes"] == 107786240, "hospital extension database")
    ext.fetch_verified(store, recovered.PAYLOAD + "/extension.sqlite3", db, folder / "extension.sqlite3")
    require(ext.read_small(store, recovered.COMPLETE, digest)[2] == head, "extension changed")
    restored = folder / "restored"
    restored.mkdir()
    for pin in pins:
        prefix = source.prefix_for(pin["key"], pin["source_sha256"])
        name = prefix + "/complete.json"
        record, digest, before = ext.read_small(store, name)
        inv.source_matches(record, pin, national)
        dest = restored / pin["key"]
        dest.mkdir()
        etags = {}
        for f in pin["files"]:
            require(f["path"] in ("projection.sqlite3","audit.json"), "unapproved member")
            remote = prefix + "/files/" + f["path"]
            etags[remote] = store.head(remote)["etag"]
            ext.fetch_verified(store, remote, f, dest / f["path"])
        verify_inventory(store, prefix + "/files", pin["files"], etags)
        require(ext.read_small(store, name, digest)[2] == before, "hospital receipt changed")
    ext.unchanged(store, national)
    require(ext.read_small(store, ext.EXT_POINTER, psha)[2] == phead, "extension pointer changed")


def trusted(env):
    archive.run_key(env)
    require(env.get("GITHUB_RUN_ATTEMPT") == "1" and env.get("GITHUB_JOB") == "profile"
            and env.get("GITHUB_EVENT_NAME") == "push" and env.get("GITHUB_WORKFLOW_REF") ==
            "JeremyHennessy/FacilitySignal/.github/workflows/hospital-profile-20261214.yml@refs/heads/main",
            "trusted one-time hospital profile only")


def main():
    try:
        trusted(os.environ)
        folder = Path(os.environ["RUNNER_TEMP"]).resolve() / "hospital-profile"
        require(folder.is_dir() and not folder.is_symlink() and not folder.is_relative_to(alpha.ROOT),
                "isolated hospital workspace")
        os.umask(0o077)
        store = inv.ReadOnlyAzure(os.environ)
        try:
            restore(store, folder)
        finally:
            store.close()
    except Exception:
        sys.exit("Hospital restore failed closed. No archive data emitted.")
    print("HOSPITAL_PROFILE_PINNED_RESTORE_PASS")


if __name__ == "__main__":
    main()
