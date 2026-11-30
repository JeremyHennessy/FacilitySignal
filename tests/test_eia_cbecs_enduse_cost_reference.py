"""Cross-table reconciliation of published EIA national estimates."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research"


class EiaEndUseCostReferenceTest(unittest.TestCase):
    def test_published_grains_and_cross_table_reconciliation(self):
        d = json.loads((ROOT / "eia_cbecs_c3_e1_e2_2018_aggregate_20261130.json").read_text())
        c12 = json.loads((ROOT / "eia_cbecs_c12_2018_aggregate_20261130.json").read_text())
        previous = {r["id"]: r["estimates"] for r in c12["rows"]}
        rows = {r["id"]: r for r in d["rows"]}
        self.assertEqual(len(d["rows"]), 3)
        self.assertEqual(set(rows), {"health_care", "inpatient", "outpatient"})
        self.assertIsNone(rows["health_care"]["parent"])
        fields = {"total", "space_heating", "cooling", "ventilation", "water_heating",
                  "lighting", "cooking", "refrigeration", "office_equipment", "computing", "other"}
        estimates = rse = 0
        for key, r in rows.items():
            if key != "health_care":
                self.assertEqual(r["parent"], "health_care")
            c, s = r["c3_estimates"], r["c3_rse_pct"]
            e, i = r["e1_consumption_trillion_btu"], r["e2_conditional_intensity_thousand_btu_sqft"]
            self.assertEqual(set(c), set(s))
            self.assertEqual(len(c), 5)
            self.assertEqual(set(e), fields)
            self.assertEqual(set(i), fields)
            for group in (c, s, e, i):
                self.assertTrue(all(type(v) in (int, float) and v >= 0 for v in group.values()))
            for name in c:
                if name != "major_fuels_expenditure_million_usd":
                    self.assertEqual(c[name], previous[key][name])
            self.assertEqual(e["total"], c["major_fuels_total_trillion_btu"])
            # Ten rounded components and one rounded total: maximum 5.5 trillion Btu.
            self.assertLessEqual(abs(sum(v for k, v in e.items() if k != "total") - e["total"]), 5.5)
            estimates += len(c) + len(e) + len(i)
            rse += len(s)
        self.assertEqual((estimates, rse), (81, 15))
        self.assertEqual(d["counts"], {"categories": 3, "published_estimates": 81,
            "published_rse_pct": 15, "end_use_rse_not_acquired": 66, "facility_records": 0})
        for table in ("E1", "E2"):
            self.assertEqual(d["sources"][table]["rse_status"], "not_acquired_separate_excel_tab")
        for k, v in rows["health_care"]["e1_consumption_trillion_btu"].items():
            children = sum(rows[r]["e1_consumption_trillion_btu"][k] for r in ("inpatient", "outpatient"))
            self.assertLessEqual(abs(v - children), 1.5)
        spend = lambda k: rows[k]["c3_estimates"]["major_fuels_expenditure_million_usd"]
        self.assertEqual(spend("health_care"), 10852)
        self.assertEqual(spend("health_care"), spend("inpatient") + spend("outpatient"))
        self.assertEqual(rows["inpatient"]["e2_conditional_intensity_thousand_btu_sqft"]["water_heating"], 14.6)
        self.assertIn("not additive", " ".join(d["limitations"]))


if __name__ == "__main__":
    unittest.main()
