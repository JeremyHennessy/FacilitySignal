import json
import hashlib
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
from decimal import Decimal
from scripts.qualify_snf_contract_labor_projection import project, validate_delivery_bytes, delivery_candidate

class ProjectionTest(unittest.TestCase):
    def setUp(self):
        self.pack = {"form": "snf", "records": [
            {"report_key": k, "ccn": "012345", "state": "NY", "period_begin": "2024-01-01", "period_end": "2024-12-31", "measures": {"private_extra": 999}}
            for k in ("0002", "0001")]}
        self.identity = {k: ("012345", "NY", "1/1/2024", "12/31/2024") for k in ("0001", "0002")}
        self.numeric = {"0001": {"Contract Labor": (Decimal("50"), "positive")}, "0002": {"Contract Labor": (None, "blank")}}
        self.expected = {"capacity_reports": 2, "counts": {"equal_positive_integer": 1, "puf_missing_archive_absent": 1}}

    def test_exact_allowlist_missingness_and_order(self):
        raw = project(self.pack, self.identity, self.numeric, self.expected)
        self.pack["records"].reverse()
        self.assertEqual(raw, project(self.pack, self.identity, self.numeric, self.expected))
        rows = json.loads(raw)["records"]
        self.assertEqual([r["report_key"] for r in rows], ["0001", "0002"])
        self.assertEqual([r["contract_labor_usd"] for r in rows], [50, None])
        self.assertEqual(set(rows[0]), {"report_key", "ccn", "state", "period_begin", "period_end", "contract_labor_usd"})
        self.assertEqual(rows[0]["ccn"], "012345")

    def test_conflicts_and_unqualified_domains_fail_closed(self):
        for v, state in [(Decimal("0"), "zero"), (Decimal("-1"), "negative"), (Decimal("1.5"), "positive"), (Decimal("9007199254740992"), "positive"), (None, "suppressed")]:
            self.numeric["0001"]["Contract Labor"] = (v, state)
            with self.assertRaises(ValueError):
                project(self.pack, self.identity, self.numeric, self.expected)
        self.numeric["0001"]["Contract Labor"] = (Decimal("50"), "positive")
        self.identity["0001"] = ("012346", "NY", "1/1/2024", "12/31/2024")
        with self.assertRaises(ValueError):
            project(self.pack, self.identity, self.numeric, self.expected)
        self.identity["0001"] = ("012345", "NY", "1/1/2024", "12/31/2024")
        self.pack["records"].append(self.pack["records"][0])
        with self.assertRaises(ValueError):
            project(self.pack, self.identity, self.numeric, self.expected)

    def test_receipt_drift_rejected(self):
        self.expected["counts"]["equal_positive_integer"] = 2
        with self.assertRaises(ValueError):
            project(self.pack, self.identity, self.numeric, self.expected)

    def test_delivery_readback_requires_exact_bytes_and_cohort(self):
        raw = project(self.pack, self.identity, self.numeric, self.expected)
        pin = {"projection_bytes": len(raw), "projection_sha256": hashlib.sha256(raw).hexdigest(),
               "reports": 2, "counts": self.expected["counts"]}
        self.assertEqual(validate_delivery_bytes(raw, self.pack, pin)["reports"], 2)
        with self.assertRaises(ValueError):
            validate_delivery_bytes(raw + b" ", self.pack, pin)
        self.pack["records"][0]["ccn"] = "099999"
        with self.assertRaises(ValueError):
            validate_delivery_bytes(raw, self.pack, pin)

    def test_delivery_rejects_scope_and_value_drift_even_with_new_hash(self):
        raw = project(self.pack, self.identity, self.numeric, self.expected)
        for field, value in [("private_extra", 1), ("contract_labor_usd", True),
                             ("contract_labor_usd", 0), ("contract_labor_usd", 1.5)]:
            pack = json.loads(raw)
            pack["records"][0][field] = value
            changed = (json.dumps(pack, sort_keys=True, separators=(",", ":")) + "\n").encode()
            pin = {"projection_bytes": len(changed), "projection_sha256": hashlib.sha256(changed).hexdigest(),
                   "reports": 2, "counts": self.expected["counts"]}
            with self.assertRaises(ValueError):
                validate_delivery_bytes(changed, self.pack, pin)

    def test_delivery_requires_separate_policy_and_full_rehearsal_pin(self):
        raw = project(self.pack, self.identity, self.numeric, self.expected)
        capacity = json.dumps(self.pack).encode()
        prior = {"source_sha256": "a" * 64, "capacity_sha256": hashlib.sha256(capacity).hexdigest(),
                 "reports": 2, "projection_bytes": len(raw), "projection_sha256": hashlib.sha256(raw).hexdigest(),
                 "counts": {**self.expected["counts"], "other_classified_states": 0},
                 "artifact_independently_rehashed": True, "receipt_parsed_and_log_matched": True}
        policy = {**prior, "status": "SOURCE_USE_ADMITTED_NARROW_PUF_PROJECTION_DELIVERY_CANDIDATE_ONLY",
                  "publisher_version": "test", "counts": self.expected["counts"],
                  "allowlist": ["report_key", "ccn", "state", "period_begin", "period_end", "contract_labor_usd"],
                  "unit": "USD", "delivery_candidate_allowed": True, "public_serving_allowed": False,
                  "azure_delivery_verified": False, "native_accepted": False}
        scope = {"delivery_scope_decision_20261210": policy,
                 "field_use_decision_20261210": {"publisher_version": "test",
                                                "actual_rehearsal_receipt_20261210": prior}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "research").mkdir()
            (root / "web/hcris-capacity").mkdir(parents=True)
            (root / "web/hcris-capacity/snf.json").write_bytes(capacity)
            file = root / "research/snf_contract_labor_scope_20261129.json"
            file.write_text(json.dumps(scope))
            with patch("scripts.qualify_snf_contract_labor_projection._rehearse_projection",
                       return_value=(raw, prior)) as replay:
                self.assertEqual(delivery_candidate(root, b"test"), raw)
                policy["public_serving_allowed"] = True
                file.write_text(json.dumps(scope))
                with self.assertRaises(ValueError):
                    delivery_candidate(root, b"test")
                self.assertEqual(replay.call_count, 1)
