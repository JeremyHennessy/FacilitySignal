"""Protect source-grain separation for the real FY2026 Q1 VAC3 receipt."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class VASourceGrainTests(unittest.TestCase):
    def setUp(self):
        self.coverage = json.loads((ROOT / "research/coverage_status.json").read_text(encoding="utf-8"))
        self.receipt = json.loads((ROOT / "research/vac3_fy2026q1_title_coverage.json").read_text(encoding="utf-8"))
        self.entry = next(s for s in self.coverage["sources"] if s["id"] == "FS-012")

    def test_separate_publisher_receipt(self):
        e = self.entry["related_source_evidence"]
        for a, b in (("archive_sha256", "archive_sha256"),
                     ("workbooks_screened", "worksheets_title_screened"),
                     ("exact_cms_va_title_intersection", "exact_title_intersection"),
                     ("provider_identity_joins", "accepted_provider_identity_joins"),
                     ("published_metrics", "published_metrics")):
            self.assertEqual(e[a], self.receipt[b])
        self.assertEqual(e["workbooks_screened"], 132)
        self.assertTrue(self.receipt["exact_title_sets_equal"])
        self.assertEqual(e["provider_identity_joins"], 0)
        self.assertEqual(e["published_metrics"], 0)

    def test_api_not_acquired_by_archive_qualification(self):
        self.assertEqual(self.entry["status"], "discovered_not_tested")
        self.assertNotIn("source_records", self.entry)
        self.assertEqual(self.entry["publisher_documentation_review"]["native_identifier"], "vha_<stationNumber>")
        self.assertIn("production approval", self.entry["publisher_documentation_review"]["production_access"])
        self.assertNotEqual(self.entry["related_source_evidence"]["status"], self.entry["status"])

if __name__ == "__main__":
    unittest.main()
