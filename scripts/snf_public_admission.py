"""Guarded Pages admission for exactly one institutional CMS public-use measure.

The private preview tree is never an input. Only the immutable six-field PUF
projection is eligible. Keep its provenance separate from regulatory totals.
"""
import hashlib
import json
import os
from pathlib import Path

from build_combined import require, sha
from scripts import hha_public_admission as hha
from scripts import stage_snf_financial_runtime_candidate as private

delivery = private.d
ROOT = delivery.ROOT
POLICY = "research/snf_public_admission_20261214.json"
DECISION = "9a080f4de0bccb0409562885631ca7445d8e076b74d37e8ff358b300e111816c"
PROOF = "d1167c8514d34eaafc4081064d8ebd2b529edcd687c3d8178d19e47ff378de61"
PATH = "web/cms-snf-fy2024/contract-personnel.json"
CAPACITY = "web/hcris-capacity/snf.json"
ORIGIN = "verified-cms-snf-puf-blob"
FILE = dict(path=PATH, origin=ORIGIN, bytes=1804656, sha256=delivery.SHA)
LINEAGE = dict(decision_sha256=DECISION, projection_sha256=delivery.SHA,
               receipt_sha256=private.RECEIPT_SHA, reports=13408, reported_usd=10003,
               not_reported=3405)


def policy(root=ROOT):
    path = root / POLICY
    require(path.is_file() and not path.is_symlink() and sha(path) == DECISION,
            "exact public SNF decision required")
    a = delivery.decode(path.read_bytes())
    pin, capacity = private.candidate_policy(root)
    require(a["guarded_public_projection_allowed"] is True and
            a["private_preview_allowed_on_pages"] is a["other_financial_fields_allowed"] is False
            and a["path"] == PATH and a["path"] != private.RUNTIME_PATH
            and a["delivery_receipt_sha256"] == private.RECEIPT_SHA
            and a["cohort_reports"] == pin["reports"] == LINEAGE["reports"]
            and a["projection_sha256"] == delivery.SHA
            and all(a[k] == pin[k] for k in ("source_sha256", "publisher_version", "capacity_sha256",
                                              "projection_bytes", "projection_sha256", "allowlist",
                                              "counts", "authority", "unit", "excluded")),
            "exact CMS public field decision")
    proof = a["private_qualification"]
    b = proof["aggregate"]
    require(hashlib.sha256(json.dumps(b, sort_keys=True).encode()).hexdigest()
            == proof["aggregate_sha256"] == PROOF and b["status"] == "PASS_PRIVATE_SCOPED_BROWSER"
            and b["projection_sha256"] == delivery.SHA and b["trusted_delivery_receipt_sha256"] == private.RECEIPT_SHA
            and b["public_serving_allowed"] is b["native_accepted"] is False,
            "original isolated private qualification proof")
    return pin, capacity


def check_manifest(m, *, required=False):
    records = [x for x in m["files"] if x["origin"] == ORIGIN or
               x["path"].startswith(("web/cms-snf-fy2024/", "web/hcris-financial/", "product/hcris-financial/"))]
    if not required and not records and "snf_puf" not in m:
        return False
    pin, _ = policy()
    require(records == [FILE] and m.get("snf_puf") == LINEAGE and m["release"] == hha.RELEASE
            and m["receipt_sha256"] == hha.RECEIPT
            and [x["sha256"] for x in m["files"] if x["path"] == CAPACITY] == [pin["capacity_sha256"]],
            "SNF PUF provenance, identity or path drift")
    return True


def validate_public_bytes(raw):
    pin, capacity = policy()
    return delivery.q.validate_delivery_bytes(raw, capacity, pin)


class ReadOnlyProjection(delivery.FinancialAzure):
    def create(self, *args, **kwargs):
        raise ValueError("read-only public projection")


def append_projection(out, root, m):
    env = os.environ
    private.a.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF") ==
            "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch")
            and env.get("GITHUB_JOB") == "prepare", "trusted Pages preparation only")
    require(root.resolve() == ROOT and not out.resolve().is_relative_to(ROOT)
            and not out.is_symlink() and not (out / PATH).parent.exists()
            and not (root / PATH).parent.exists() and not (root / private.RUNTIME_PATH).parent.exists()
            and not check_manifest(m), "no checkout or staged financial mirror")
    pin, capacity = policy()
    require(sha(out / CAPACITY) == pin["capacity_sha256"], "runtime capacity drift")
    m["files"].append(dict(FILE))
    m["snf_puf"] = dict(LINEAGE)
    check_manifest(m, required=True)
    store = ReadOnlyProjection(env)
    try:
        raw, receipt = private.verified_bytes(store, pin, capacity)
    finally:
        store.close()
    require(receipt == private.RECEIPT_SHA, "wrong delivery receipt")
    delivery.q.validate_delivery_bytes(raw, capacity, pin)
    target = out / PATH
    target.parent.mkdir()
    with target.open("xb") as f:
        f.write(raw)
    require(sha(target) == delivery.SHA, "runtime PUF drift")
    m["runtime_files"] += 1
    m["runtime_bytes"] += len(raw)
