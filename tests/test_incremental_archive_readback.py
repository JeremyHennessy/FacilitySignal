import copy
import json
import unittest
from scripts import audit_azure_archive_inventory as inv
from scripts import verify_incremental_archive_readback as inc

class IncrementalArchiveReadbackTests(unittest.TestCase):
    def setUp(self):
        self.current = json.loads(inv.LEDGER.read_text())
        # Historical four-file audit: preserve its exact 75-receipt prefix and totals.
        historical = json.loads((inv.ROOT / "docs/azure_incremental_readback_receipt_20261130.json").read_text())
        self.current["receipts"] = self.current["receipts"][:75]
        self.current["totals"] = historical["result"]["current_inventory_totals"]
        self.evidence = json.loads((inv.ROOT / "docs/azure_full_readback_receipt_20261126.json").read_text())
        self.prior = copy.deepcopy(self.current)
        self.prior["receipts"] = [p for p in self.prior["receipts"] if p["key"] not in inc.EXPECTED]
        self.prior["totals"] = self.evidence["full_readback"]["totals"]

    def test_exact_added_scope(self):
        additions = inc.delta(self.prior, self.current, self.evidence)
        self.assertEqual({p["key"] for p in additions}, set(inc.EXPECTED))
        self.assertEqual(sum(len(p["files"]) for p in additions), 4)
        self.assertEqual(sum(f["bytes"] for p in additions for f in p["files"]), 22351259)

    def test_refuses_changed_historical_pin(self):
        bad = copy.deepcopy(self.current)
        bad["receipts"][0]["files"][0]["sha256"] = "a"*64
        with self.assertRaises(ValueError):
            inc.delta(self.prior, bad, self.evidence)

    def test_refuses_changed_prior_evidence(self):
        bad = copy.deepcopy(self.evidence)
        bad["full_readback"]["payload_sha256_recomputed"] = False
        with self.assertRaises(ValueError):
            inc.delta(self.prior, self.current, bad)
