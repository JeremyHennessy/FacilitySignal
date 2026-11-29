"""Regression gates over the retained national HRSA aggregate receipt (not raw rows)."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
class HrsaFieldContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads((ROOT / "research/coverage_status.json").read_text())
        cls.baseline = cls.ledger["hrsa_sites_screening_baseline"]
        cls.audit = cls.baseline["audit"]
        cls.contract = json.loads((ROOT / "research/hrsa_site_field_contract_20261128.json").read_text())
        cls.fields = {f["header"]: f for f in cls.contract["fields"]}

    def test_exact_release_and_header_partition(self):
        c, a = self.contract, self.audit
        self.assertEqual(c["source_id"], "FS-009")
        self.assertEqual(c["pinned_source_sha256"], a["source"]["sha256"])
        self.assertEqual(c["pinned_dictionary_sha256"], a["dictionary"]["sha256"])
        self.assertEqual(c["source_run"], self.baseline["run"])
        self.assertEqual(c["receipt_artifact"], self.baseline["artifact"])
        self.assertEqual([f["header"] for f in c["fields"]], a["headers"])
        self.assertEqual([f["ordinal"] for f in c["fields"]], list(range(1, 56)))
        self.assertEqual(len(self.fields), 55)
        self.assertEqual(a["metadata_exact_header_matches"], 44)

    def test_retained_aggregate_reconciles_without_public_rows(self):
        a = self.audit
        self.assertEqual(a["input_rows"], 18367)
        self.assertEqual(a["privacy_screened_rows"], 16657)
        self.assertEqual(a["excluded_protected_or_incomplete_rows"], 1710)
        self.assertEqual(a["input_rows"], sum(a[k] for k in (
            "privacy_screened_rows", "excluded_protected_or_incomplete_rows",
            "missing_site_id", "duplicate_site_id")))
        self.assertEqual(sum(a["status_counts"].values()), a["privacy_screened_rows"])
        self.assertEqual(a["retained_row_level_records"], 0)
        self.assertFalse(self.baseline["included_in_integrated_national_baseline"])
        self.assertEqual(a["header_repair"]["row_width_counts"], {"55": 18367})
        self.assertEqual(a["header_repair"]["unexpected_width_or_nonempty_extra_rows"], 0)

    def test_no_field_promoted_by_policy_review_alone(self):
        self.assertEqual(self.contract["status"], "header_disposition_and_policy_review_only")
        for f in self.fields.values():
            self.assertFalse(f["dictionary_definition_verified"])
            self.assertFalse(f["observed_domain_qualified"])
            self.assertFalse(f["row_level_publication"])
            self.assertIn(f["disposition"], {"candidate", "exclude", "defer"})
            self.assertTrue(f["limits"])
        self.assertEqual(sum(f["disposition"] == "candidate" for f in self.fields.values()), 30)
        self.assertEqual(sum(f["disposition"] == "exclude" for f in self.fields.values()), 15)
        self.assertEqual(sum(f["disposition"] == "defer" for f in self.fields.values()), 10)

    def test_distinct_grains_and_suppression(self):
        f = self.fields
        for header in ("Health Center Organization Street Address",
                       "Health Center Organization ZIP Code",
                       "Geocoding Artifact Address Primary X Coordinate",
                       "Geocoding Artifact Address Primary Y Coordinate"):
            self.assertEqual(f[header]["disposition"], "exclude")
        self.assertEqual(f["BPHC Assigned Number"]["category"], "site_identity")
        self.assertEqual(f["BHCMIS Organization Identification Number"]["category"], "organization_identity")
        self.assertEqual(f["FQHC Site Medicare Billing Number"]["category"], "crosswalk")
        self.assertEqual(f["FQHC Site NPI Number"]["category"], "crosswalk")
        self.assertEqual(f["Health Center Operator Description"]["category"], "operator")
        self.assertNotEqual(f["Data Warehouse Record Create Date"]["category"],
                            f["Site Added to Scope this Date"]["category"])
        self.assertIn("parking base", f["Health Center Location Type Description"]["limits"])
        self.assertIn("not current operational", f["Site Status Description"]["limits"])
