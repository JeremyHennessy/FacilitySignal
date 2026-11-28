"""Guard separate CMS quality reporting grains and failed acquisition evidence."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research"

class CMSQualityGrainAccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ledger = json.loads((ROOT / "coverage_status.json").read_text(encoding="utf-8"))
        cls.rows = {row["id"]: row for row in ledger["sources"]}

    def test_hai_grains_are_distinct_and_unacquired(self):
        row = self.rows["FS-040"]
        self.assertEqual(row["status"], "discovered_not_tested")
        attempts = {r["dataset_id"]: r for r in row["related_source_attempts"]}
        self.assertEqual(set(attempts), {"yd3s-jyhd", "77hc-ibv8", "k2ze-bqvw"})
        self.assertEqual(attempts["yd3s-jyhd"]["status"], "blocked_publisher_access")
        self.assertEqual(attempts["77hc-ibv8"]["status"], "not_run_prerequisite_blocked")
        self.assertEqual(attempts["k2ze-bqvw"]["status"], "discovered_not_tested")

    def test_irf_benchmark_failure_does_not_erase_provider_qualification(self):
        row = self.rows["FS-043"]
        self.assertEqual(row["status"], "partial_structural_qualification")
        self.assertEqual(row["dataset_id"], "v9e4-nwhh")
        self.assertEqual(row["source_records"], 79430)
        self.assertEqual(row["retained_database_rows"], 0)
        attempts = row["related_source_attempts"]
        self.assertEqual(len(attempts), 1)
        self.assertEqual(attempts[0]["dataset_id"], "nasn-k89k")
        self.assertEqual(attempts[0]["grain"], "national_benchmark")
        self.assertEqual(attempts[0]["release"], row["source_release"])

    def test_no_failed_or_unrun_attempt_is_counted_as_acquired(self):
        blocked = []
        for key in ("FS-040", "FS-043"):
            for attempt in self.rows[key]["related_source_attempts"]:
                self.assertEqual(attempt["retrieved_rows"], 0)
                self.assertEqual(attempt["retained_database_rows"], 0)
                self.assertIsNone(attempt["source_sha256"])
                self.assertIs(attempt["public_promotion"], False)
                if attempt["status"] == "blocked_publisher_access":
                    self.assertEqual(attempt["http_status"], 403)
                    self.assertEqual(attempt["failed_stage"], "initial_metadata")
                    blocked.append((attempt["run"], attempt["job"], attempt["fixture_tests_passed"]))
        self.assertEqual(sorted(blocked), [(46125953372, 140920481548, 4), (46131236300, 140936612618, 5)])
