"""Acceptance register scope and pinned utilization reconciliation."""
import json
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads((ROOT/path).read_text())

class ProductRegisterTest(unittest.TestCase):
    def test_pinned_public_and_private_grains(self):
        r=read("research/product_capability_register_20261201.json")
        u=read("research/product_data_utilization_20261201.json")
        self.assertEqual(r["baseline_commit"],u["baseline_commit"])
        self.assertEqual(r["status"],"PARTIAL")
        self.assertEqual(r["baseline"]["provider_records"],48004)
        self.assertEqual(r["baseline"]["jurisdictions"],56)
        self.assertEqual(r["baseline"]["archive_audit_run"],46641357016)
        self.assertEqual(r["baseline"]["archive_totals"]["payload_files"],276)
        self.assertEqual(r["baseline"]["archive_totals"]["source_observations"],118162346)
        self.assertEqual(r["baseline"]["original_sources_without_projection"],120)
        self.assertEqual(u["field_inventory"]["columns"],1433)
        self.assertEqual(sum(u["field_inventory"]["dispositions"].values()),1433)
        self.assertEqual(len(u["stages"]),10)
        known={x["id"] for x in u["families"]}
        self.assertEqual(len(known),len(u["families"]))
        self.assertTrue(all(set(x["stages"])==set(u["stages"]) for x in u["families"]))
        self.assertEqual({x["phase"] for x in r["capabilities"]},set("ABCDEFG"))
        self.assertEqual(len({x["id"] for x in r["capabilities"]}),len(r["capabilities"]))
        for c in r["capabilities"]:
            self.assertTrue(set(c["data_families"])<=known)
            self.assertTrue((ROOT/c["test_coverage"]["existing_test_path"]).is_file())
            self.assertNotEqual(c["status"],"VERIFIED COMPLETE")
            self.assertFalse(c["deployment"]["candidate_deployed"])
            self.assertEqual(c["live_visual"]["manual_current_review"],"NOT PERFORMED")
        for x in u["archive_receipt_families"]:
            self.assertIn(x["family"],known|{"evidence_bundle_not_publisher"})
            self.assertFalse(x["public_row_promotion_from_archive"])
        self.assertTrue(all(not x["public_row_promotion_from_archive"] for x in u["base_layers"]))
        # Snapshot reference: future ingestion extends inventory and must not invalidate this historical register.
        inv=read("research/azure_archive_inventory_20261126.json")
        actual={(x["key"],x["source_sha256"],x["run"]) for x in inv["receipts"]}
        pinned={(x["key"],y["source_sha256"],y["run"]) for x in u["archive_receipt_families"] for y in x["releases"]}
        self.assertTrue(pinned<=actual)
        self.assertEqual(sum(len(x["releases"]) for x in u["archive_receipt_families"]),len(pinned))

if __name__=="__main__":unittest.main()
