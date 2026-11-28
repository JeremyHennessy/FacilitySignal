"""Reconcile published count-only service ZIP packs with their distinct cohorts."""
from hashlib import sha256
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ServiceZipCohortCoverageTest(unittest.TestCase):
    def test_pinned_count_packs_and_directory_cohorts(self):
        ledger = json.loads((ROOT / "research/coverage_status.json").read_text())
        receipt = ledger["public_service_zip_coverage_20261128"]
        self.assertEqual(receipt["bins"], ["1", "2-10", "11-50", "51-100", "101+"])
        self.assertEqual([d["adapter"] for d in receipt["datasets"]], ["home-health", "hospice"])
        matched_keys = []
        for item in receipt["datasets"]:
            with self.subTest(adapter=item["adapter"]):
                raw = (ROOT / item["pack"]).read_bytes()
                self.assertEqual(sha256(raw).hexdigest(), item["pack_sha256"])
                pack = json.loads(raw)
                directory = (ROOT / "web/public-directory" / (item["adapter"] + ".json")).read_bytes()
                self.assertEqual(sha256(directory).hexdigest(), pack["public_" + item["adapter"].replace("-", "_") + "_directory_sha256"])
                rows = json.loads(directory)
                self.assertEqual(rows["release"], item["release"])
                self.assertEqual(pack["dataset"], item["dataset"])
                self.assertEqual(pack["publisher_release"], item["release"])
                self.assertEqual(pack["publisher_modified"], item["modified"])
                keys = {r["ccn"] for r in rows["records"]}
                self.assertEqual(len(keys), len(rows["records"]))
                counts = pack["records"]
                self.assertTrue(set(counts).issubset(keys))
                self.assertEqual(len(keys), item["directory_records"])
                self.assertEqual(len(counts), item["matched_directory_records"])
                self.assertEqual(len(keys - counts.keys()), item["unmatched_directory_records"])
                self.assertEqual(pack["unmatched_directory_count"], item["unmatched_directory_records"])
                self.assertEqual(pack["qualified_provider_count"], len(counts))
                self.assertEqual(pack["source_rows"], item["source_rows"])
                self.assertEqual(sum(counts.values()), item["matched_distinct_provider_zip_rows"])
                self.assertEqual(sum(counts.values()), pack["qualified_distinct_provider_zip_rows"])
                self.assertEqual(item["source_rows"] - sum(counts.values()), item["unmatched_source_rows"])
                bins = [0] * 5
                for v in counts.values():
                    self.assertTrue(type(v) is int and v > 0)
                    bins[0 if v == 1 else 1 if v <= 10 else 2 if v <= 50 else 3 if v <= 100 else 4] += 1
                self.assertEqual(bins, item["count_distribution"])
                self.assertEqual(sum(bins), len(counts))
                matched_keys.append(set(counts))
        self.assertEqual(len(matched_keys[0] & matched_keys[1]), receipt["cross_category_literal_ccn_overlap"])
