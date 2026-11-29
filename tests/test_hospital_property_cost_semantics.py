"""Reconcile historical cost semantics against pinned aggregate evidence."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class HospitalPropertyCostSemanticsTests(unittest.TestCase):
    def setUp(self):
        self.e = json.loads((ROOT / "research/hospital_property_cost_semantics_20261129.json").read_text())

    def test_pinned_measure_reconciliation(self):
        p = self.e["prior_evidence"]
        raw = (ROOT / p["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        self.assertEqual(blob, p["git_blob"])
        form = json.loads(raw)["forms"][p["form_key"]]
        self.assertEqual(form["archive_source_sha256"], p["archive_sha256"])
        self.assertEqual(form["report_key_intersection"], p["report_intersection"])
        self.assertFalse(form["monetary_scale_qualified"])
        for m in self.e["matched_measures"]:
            with self.subTest(field=m["field"]):
                prior = form["measures"][m["field"]]
                self.assertEqual(prior["coordinate"], m["coordinate"])
                self.assertEqual(prior["comparisons"], {
                    "equal_decimal": m["equal_decimal"],
                    "puf_missing_archive_absent": m["missing_both"],
                })
                self.assertEqual(m["equal_decimal"] + m["missing_both"], p["report_intersection"])
                self.assertEqual(prior["archive_report_keys_with_coordinate"], m["archive_keys"])
                self.assertEqual(prior["archive_duplicate_coordinate_report_keys"], 0)
                self.assertEqual(m["archive_keys"] - m["equal_decimal"], m["archive_only_coordinate_keys"])
                self.assertLessEqual(m["archive_only_coordinate_keys"], form["archive_only_report_keys"])

    def test_distinct_cost_and_contract_candidates(self):
        rows = self.e["additional_coordinate_candidates"]
        self.assertEqual(len(rows), 8)
        by_key = {(r["worksheet"], r["line"]): r for r in rows}
        self.assertEqual(len(by_key), len(rows))
        self.assertEqual({k[1] for k in by_key if k[0] == "A"}, {6, 7, 8, 9, 10})
        self.assertEqual({k[1] for k in by_key if k[0] == "S-3 II"}, {28, 33, 35})
        self.assertEqual(by_key[("A", 9)]["category"], "housekeeping")
        self.assertEqual(by_key[("S-3 II", 33)]["category"], "housekeeping")
        for row in rows:
            self.assertEqual(row["columns"], [1, 2, 3, 7] if row["worksheet"] == "A" else [2, 4, 5])

    def test_evidence_not_attribution_or_publication(self):
        self.assertEqual(self.e["form"], "CMS-2552-10")
        self.assertEqual(self.e["manual"]["transmittal"], 23)
        self.assertEqual({k for k, v in self.e["gates"].items() if v},
                         {"prior_aggregate_reconciled", "historical_manual_reviewed"})
        self.assertIn("Not a property-only", self.e["matched_measures"][0]["scope"])
        self.assertIn("Not capital purchases", self.e["matched_measures"][1]["scope"])
        self.assertTrue(any("no zero imputation" in x for x in self.e["limits"]))


if __name__ == "__main__":
    unittest.main()
