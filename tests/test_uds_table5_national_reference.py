"""National historical UDS Table 5 evidence: no institutional inference."""
import json
from decimal import Decimal
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "research"

def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))

class UdsTable5ReferenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = load("uds_table5_national_reference_20261129.json")
        cls.services = load("uds_national_services_20261129.json")
        cls.costs = load("uds_table8a_national_reference_20261129.json")

    def test_scope_and_nulls(self):
        d = self.d
        self.assertEqual(d["reporting_year"], 2024)
        self.assertEqual(set(d["cohorts"]), {"awardee", "look_alike"})
        self.assertFalse(d["full_source_qualified"])
        self.assertFalse(d["public_app_promotion"])
        self.assertEqual(d["reuse_review"], "pending")
        self.assertEqual(d["retained_institutional_rows"], 0)
        for c in d["cohorts"].values():
            lines = c["lines"]
            self.assertEqual(set(lines), set(d["line_labels"]))
            self.assertEqual(len(lines), 19)
            self.assertEqual(sum(x is not None for row in lines.values() for x in row), 42)
            for row in lines.values():
                self.assertEqual(len(row), 4)
                self.assertGreaterEqual(Decimal(row[0]), 0)
                self.assertTrue(all(x is None or (type(x) is int and x >= 0) for x in row[1:]))
            for k in ("13","14","23","29a","29b","30a","30b","30c","31","32","33"):
                self.assertEqual(lines[k][1:], [None,None,None])
            self.assertIsNone(lines["34"][3])

    def test_publisher_totals(self):
        total_lines = ("15","19","20","21","22","22d","23","29","29a","29b","33")
        for cohort, c in self.d["cohorts"].items():
            lines = c["lines"]
            self.assertEqual(sum(Decimal(lines[k][0]) for k in ("30a","30b","30c","31","32")), Decimal(lines["33"][0]))
            self.assertEqual(sum(Decimal(lines[k][0]) for k in total_lines), Decimal(lines["34"][0]))
            for j in (1,2):
                self.assertEqual(sum(lines[k][j] for k in total_lines if lines[k][j] is not None), lines["34"][j])
            self.assertEqual(self.d["reconciliation"]["results"][cohort]["fte_rounding_delta_hundredths"], [0,0])
            self.assertEqual(self.d["reconciliation"]["results"][cohort]["visit_deltas"], [0,0])

    def test_same_year_service_patients(self):
        observed = {(r["cohort"],r["service"]):r["reported_service_patients"] for r in self.services["records"] if r["year"] == 2024}
        self.assertEqual(len(observed), 12)
        for cohort,c in self.d["cohorts"].items():
            for line, service in self.d["service_line_map"].items():
                self.assertEqual(c["lines"][line][3], observed[(cohort,service)])
        self.assertEqual(self.d["reconciliation"]["checks"], 22)

    def test_official_cost_center_crosswalk(self):
        mapping = self.d["cross_table"]
        self.assertEqual(mapping["printed_page"], 6)
        self.assertEqual(self.costs["reporting_year"], self.d["reporting_year"])
        self.assertEqual({m["cost_line"]:m["staff_lines"] for m in mapping["mappings"]}, {
            "2":["13","14"],"5":["19"],"8a":["23"],"14":["31"],"15":["30a","30b","30c","32"]})
        for cohort,c in self.d["cohorts"].items():
            financial = self.costs["cohorts"][cohort]
            self.assertEqual(financial["reporters"], c["reporters"])
            for m in mapping["mappings"]:
                self.assertIsInstance(financial["lines"][m["cost_line"]][0], int)
                self.assertGreater(sum(Decimal(c["lines"][k][0]) for k in m["staff_lines"]),0)
