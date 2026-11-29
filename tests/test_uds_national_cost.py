"""Validate retained national UDS summary facts; no network or Azure."""
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class UdsNationalCostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((ROOT / "research/uds_national_cost_20261129.json").read_text())

    def test_unique_cohort_years_and_complete_selected_fields(self):
        records = self.data["records"]
        expected = {(c, y) for c in ("awardee", "look_alike") for y in range(2021, 2026)}
        self.assertEqual(len(records), 10)
        self.assertEqual({(r["cohort"], r["year"]) for r in records}, expected)
        for r in records:
            self.assertEqual(set(r), {"cohort", "year", "reported_patients", "total_cost_usd", "accrued_cost_per_patient_usd"})
            self.assertIs(type(r["reported_patients"]), int)
            self.assertIs(type(r["total_cost_usd"]), int)
            self.assertGreater(r["reported_patients"], 0)
            self.assertGreater(r["total_cost_usd"], 0)

    def test_reported_per_patient_cost_reconciles(self):
        for r in self.data["records"]:
            with self.subTest(cohort=r["cohort"], year=r["year"]):
                computed = (Decimal(r["total_cost_usd"]) / Decimal(r["reported_patients"])).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                self.assertEqual(computed, Decimal(r["accrued_cost_per_patient_usd"]))
        self.assertEqual(self.data["checks"]["arithmetic_reconciled"], len(self.data["records"]))

    def test_scope_does_not_inflate_source_or_facility_coverage(self):
        self.assertEqual(self.data["source_id"], "FS-010")
        self.assertFalse(self.data["full_source_qualified"])
        self.assertFalse(self.data["public_app_promotion"])
        self.assertEqual(self.data["retained_institutional_rows"], 0)
        self.assertEqual(self.data["reporting_organizations_2025"], {"awardee": 1356, "look_alike": 170})
        inventory = json.loads((ROOT / "research/facilitysignal_source_register_v0.2.json").read_text())
        self.assertEqual(len([s for s in inventory["sources"] if s["id"] == "FS-010"]), 1)
