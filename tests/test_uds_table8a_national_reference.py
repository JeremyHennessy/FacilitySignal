"""Regression checks for the publisher's national Table 8A historical reference."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class UdsTable8aReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "research/uds_table8a_national_reference_20261129.json").read_text())

    def test_grain_and_no_promotion(self):
        d = self.data
        self.assertEqual(d["reporting_year"], 2024)
        self.assertEqual(set(d["cohorts"]), {"awardee", "look_alike"})
        self.assertEqual(d["currency"], "USD")
        self.assertFalse(d["full_source_qualified"])
        self.assertFalse(d["public_app_promotion"])
        self.assertEqual(d["retained_institutional_rows"], 0)
        self.assertEqual(d["reuse_review"], "pending")
        self.assertEqual(d["reference_2025_semantics"]["workbook_column_mapping"], "unverified")

    def test_selected_line_schema_and_blanks(self):
        for cohort in self.data["cohorts"].values():
            v = cohort["lines"]
            self.assertEqual(set(v), {"2","4","5","8a","10","13","14","15","16","17","18","19"})
            self.assertEqual(sum(x is not None for row in v.values() for x in row), 25)
            for row in v.values():
                self.assertEqual(len(row), 3)
                self.assertTrue(all(x is None or type(x) is int for x in row))
            for k in ("14","15","16"):
                self.assertEqual(v[k][1:], [None,None])
            self.assertIsNone(v["17"][1])
            for k in ("18","19"):
                self.assertEqual(v[k][:2], [None,None])

    def test_reconciliation_and_no_double_count(self):
        for cohort in self.data["cohorts"].values():
            v = cohort["lines"]
            for k in ("2","4","5","8a","10","13"):
                self.assertEqual(v[k][0]+v[k][1], v[k][2])
            self.assertEqual(v["14"][0]+v["15"][0],v["16"][0])
            self.assertEqual(sum(v[k][1] for k in ("4","10","13")),v["16"][0])
            self.assertEqual(sum(v[k][0] for k in ("4","10","13","16")),v["17"][0])
            self.assertEqual(sum(v[k][2] for k in ("4","10","13")),v["17"][2])
            self.assertEqual(v["17"][0],v["17"][2])
            self.assertEqual(v["17"][2]+v["18"][2],v["19"][2])

    def test_same_year_independent_publisher_totals(self):
        self.assertEqual(self.data["cohorts"]["awardee"]["lines"]["17"][0], 50678195543)
        self.assertEqual(self.data["cohorts"]["look_alike"]["lines"]["17"][0], 2504104682)
        self.assertEqual(self.data["cohorts"]["awardee"]["reporters"], 1359)
        self.assertEqual(self.data["cohorts"]["look_alike"]["reporters"], 153)
