"""Validate national UDS service aggregate evidence without network access."""
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class UdsNationalServicesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "research/uds_national_services_20261129.json").read_text())
        cls.cost = json.loads((ROOT / "research/uds_national_cost_20261129.json").read_text())

    def test_grain_and_keys(self):
        services = {"medical", "dental", "mental_health", "substance_use_disorder", "vision", "patient_support"}
        expected = {(c, y, s) for c in ("awardee", "look_alike") for y in range(2021, 2026) for s in services}
        rows = self.data["records"]
        self.assertEqual(len(rows), 60)
        self.assertEqual({(r["cohort"], r["year"], r["service"]) for r in rows}, expected)
        self.assertEqual(set(self.data["service_labels"]), services)

    def test_denominators_and_published_percentages(self):
        base = {(r["cohort"], r["year"]): r["reported_patients"] for r in self.cost["records"]}
        denominator_rows = self.data["denominators"]
        self.assertEqual(len(denominator_rows), 10)
        self.assertEqual({(r["cohort"], r["year"]): r["reported_patients"] for r in denominator_rows}, base)
        for r in self.data["records"]:
            with self.subTest(row=r):
                self.assertEqual(set(r), {"cohort", "year", "service", "reported_service_patients", "reported_percent"})
                count = r["reported_service_patients"]
                total = base[(r["cohort"], r["year"])]
                self.assertIs(type(count), int)
                self.assertGreaterEqual(count, 0)
                self.assertLessEqual(count, total)
                pct = (Decimal(count) * 100 / Decimal(total)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                self.assertEqual(str(pct), r["reported_percent"])

    def test_nonpromotion_and_overlap(self):
        self.assertFalse(self.data["full_source_qualified"])
        self.assertFalse(self.data["public_app_promotion"])
        self.assertEqual(self.data["retained_institutional_rows"], 0)
        self.assertEqual(self.data["source_id"], "FS-010")
        self.assertTrue(any("overlap" in s for s in self.data["limits"]))
        self.assertEqual(self.data["checks"], {"records": 60, "distinct_keys": 60, "percentage_reconciled": 60, "missing_selected_values": 0})
