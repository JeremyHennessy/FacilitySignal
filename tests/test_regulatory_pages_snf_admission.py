"""Regression boundaries for the standalone, read-only CMS public-use admission."""
import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import snf_public_admission as p


class PublicSNFTests(unittest.TestCase):
    def setUp(self):
        self.pin, self.capacity = p.policy()
        self.manifest = dict(files=[dict(path=p.CAPACITY, sha256=self.pin["capacity_sha256"],
                                         origin="approved-checkout"), dict(p.FILE)],
                             snf_puf=dict(p.LINEAGE), release=p.hha.RELEASE, receipt_sha256=p.hha.RECEIPT)

    def test_previous_admission_remains_separate(self):
        self.assertFalse(self.pin["public_serving_allowed"])
        self.assertFalse(p.check_manifest({"files":[]}))
        self.assertTrue(p.check_manifest(self.manifest, required=True))
        self.assertNotEqual(p.PATH, p.private.RUNTIME_PATH)
        with self.assertRaises(ValueError):
            p.check_manifest({"files":[]}, required=True)
        with self.assertRaises(ValueError):
            p.ReadOnlyProjection.create(None)
        with self.assertRaises(ValueError):
            p.validate_public_bytes(b"{}")

    def test_fail_closed_on_projection_change(self):
        for field, val in [("bytes", 1804655), ("sha256", "0"*64), ("origin", "approved-checkout"),
                           ("path", p.private.RUNTIME_PATH), ("path", "web/other.json")]:
            with self.subTest(field=field):
                m = copy.deepcopy(self.manifest)
                m["files"][-1][field] = val
                with self.assertRaises(ValueError):
                    p.check_manifest(m)
        for field, val in [("release","e"*64), ("receipt_sha256","f"*64), ("snf_puf", {}),
                           ("files",self.manifest["files"]+[p.FILE]),
                           ("files",self.manifest["files"]+[dict(p.FILE, path="web/cms-snf-fy2024/private.json")]),
                           ("files",self.manifest["files"]+[dict(p.FILE, path=p.private.RUNTIME_PATH)]),
                           ("files",[p.FILE])]:
            with self.assertRaises(ValueError):
                p.check_manifest({**self.manifest, field:val})

    def test_decision_and_browser_receipt_cannot_float(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / p.POLICY
            target.parent.mkdir()
            obj = json.loads((p.ROOT / p.POLICY).read_bytes())
            obj["allowlist"].append("other")
            target.write_text(json.dumps(obj))
            with self.assertRaises(ValueError):
                p.policy(Path(folder))

    def test_no_pr_dispatch_or_wrong_job_reads(self):
        correct = dict(GITHUB_REPOSITORY="JeremyHennessy/FacilitySignal", GITHUB_REF="refs/heads/main",
                       GITHUB_EVENT_NAME="push", GITHUB_JOB="prepare", GITHUB_RUN_ATTEMPT="1",
                       GITHUB_RUN_ID="1", GITHUB_SHA="a"*40,
                       GITHUB_WORKFLOW_REF="JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main")
        for key, val in [("GITHUB_REF","refs/pull/1/merge"), ("GITHUB_WORKFLOW_REF","unrelated"),
                         ("GITHUB_EVENT_NAME","pull_request"), ("GITHUB_JOB","qualify")]:
            with patch.dict(os.environ,{**correct,key:val},clear=True), patch.object(p, "ReadOnlyProjection") as reader:
                with self.assertRaises(ValueError):
                    p.append_projection(Path("/unreachable"), p.ROOT, {})
                reader.assert_not_called()

    def test_full_cohort_synthetic_identity_and_value_domain(self):
        # A fictitious source, independently repinned only for this unit test.
        records = sorted(self.capacity["records"], key=lambda x:x["report_key"])
        rows = [dict(**{k:x[k] for k in p.delivery.q.KEYS}, contract_labor_usd=(1 if i<10003 else None))
                for i,x in enumerate(records)]
        def validate():
            raw = (json.dumps(dict(form="snf", scope=p.delivery.q.SCOPE, version=1, records=rows),
                              sort_keys=True, separators=(",",":"))+"\n").encode()
            pin = dict(self.pin, projection_bytes=len(raw),projection_sha256=hashlib.sha256(raw).hexdigest())
            return p.delivery.q.validate_delivery_bytes(raw, self.capacity, pin)
        self.assertEqual(validate()["counts"], self.pin["counts"])
        reference = rows[0]
        for change in (dict(other="blocked"), dict(ccn="000000"),dict(state="XX"),
                       dict(report_key=rows[1]["report_key"]),dict(period_end="2030-01-01"),
                       dict(period_begin="2020-01-01"), *(dict(contract_labor_usd=v)
                       for v in (None,0,True,-1,0.5,"1",2**53))):
            rows[0] = {**reference,**change}
            with self.assertRaises(ValueError):
                validate()
