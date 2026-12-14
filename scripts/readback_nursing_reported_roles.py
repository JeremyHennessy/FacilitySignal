"""Read-only retained FS-039 comparison. Produce only aggregate status."""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from build_combined import require
from scripts import audit_azure_archive_inventory as inv
from scripts import reconcile_nursing_reported_roles as roles
from scripts import azure_verified_extension as ex

WORKFLOW = "JeremyHennessy/FacilitySignal/.github/workflows/hospital-profile-20261214.yml@refs/heads/main"
COLUMN_PIN = "b9a61eee34115e76bef384ff7fc6cea0e16890bd3bc28afae0fc425798164975"


def trusted(env):
    inv.a.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF") == WORKFLOW and env.get("GITHUB_EVENT_NAME") == "push"
            and env.get("GITHUB_JOB") == "roles" and env.get("GITHUB_RUN_ATTEMPT") == "1",
            "only reviewed first main attempt")


def compare(db, rec):
    require(rec == roles.receipt() and rec["public_promotion"] is False, "source receipt")
    db.execute("PRAGMA query_only=ON")
    db.execute("PRAGMA trusted_schema=OFF")
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)] and
            not db.execute("PRAGMA foreign_key_check").fetchall(), "role database")
    info = roles.bridge(db, rec["summary"])
    require(info["projected_columns_sha256"] == COLUMN_PIN and
            (info["exact_directory_providers"], info["also_reported_chain_members"],
             info["also_historical_capacity_providers"], info["historical_reports"]) ==
            (12052, 9305, 10871, 11344), "source replay differs from retained columns")
    return info


def restore(store, path):
    store.private()
    rec = roles.receipt()
    prefix = inv.src.prefix_for(roles.old.KEY, roles.old.PIN)
    name = prefix + "/complete.json"
    actual, digest, head = ex.read_small(store, name)
    require(actual == rec and rec["payload_prefix"] == prefix + "/files", "wrong role archive")
    pin = next(r for r in rec["files"] if r["path"] == "projection.sqlite3")
    ex.fetch_verified(store, rec["payload_prefix"] + "/projection.sqlite3", pin, path)
    require(ex.read_small(store, name, digest)[2] == head, "role archive changed")
    store.private()


def main():
    trusted(os.environ)
    tmp = Path(os.environ["RUNNER_TEMP"]).resolve()
    require(tmp.is_dir() and not tmp.is_relative_to(roles.ROOT), "private workspace")
    os.umask(0o077)
    with TemporaryDirectory(dir=tmp) as folder:
        path = Path(folder) / "roles.sqlite3"
        store = inv.ReadOnlyAzure(os.environ)
        try:
            restore(store, path)
        finally:
            store.close()
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
            info = compare(db, roles.receipt())
    result = dict(status="PASS", retained_columns=info, publisher_sha256=roles.old.PIN,
                  receipt_sha256=roles.RECEIPT, azure_writes=0, public_admission=False,
                  source_only_dates_compared=False, property_title_verified=False)
    with (tmp / "retained-role-counts.json").open("xb") as f:
        f.write(inv.a.encode(result))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Retained role alignment failed closed. No rows emitted.")
