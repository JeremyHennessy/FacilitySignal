"""Validate the bounded CBECS C12 reference, not a facility dataset."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "research/eia_cbecs_c12_2018_aggregate_20261130.json"


class EiaCbecsC12Test(unittest.TestCase):
    def test_grain_counts_and_rounding(self):
        d = json.loads(PATH.read_text())
        self.assertEqual(d["source_id"], "FS-082")
        self.assertEqual(d["survey_year"], 2018)
        self.assertEqual(d["counts"]["facility_records"], 0)
        rows = {r["id"]: r for r in d["rows"]}
        self.assertEqual(len(rows), len(d["rows"]))
        self.assertEqual(set(rows), {"health_care", "inpatient", "outpatient",
                         "diagnostic_office", "clinic_other_outpatient",
                         "nursing_home_assisted_living", "medical_non_diagnostic"})
        self.assertEqual(rows["nursing_home_assisted_living"]["parent"], "lodging")
        self.assertEqual(rows["medical_non_diagnostic"]["parent"], "office")
        n_est = n_rse = n_missing = 0
        for r in rows.values():
            v, s = r["estimates"], r["relative_standard_error_pct"]
            self.assertEqual(set(v), set(s))
            self.assertEqual(len(v), 9)
            self.assertEqual(r["rse_page"], r["table_page"] + 2)
            self.assertTrue(all(type(x) in (int, float) and x >= 0 for x in v.values()))
            for k, x in s.items():
                if k.startswith("building_intensity_"):
                    self.assertIsNone(x)
                    n_missing += 1
                else:
                    self.assertIsNotNone(x)
                    self.assertGreaterEqual(x, 0)
                    n_rse += 1
            n_est += len(v)
            e = v["major_fuels_total_trillion_btu"]
            a = v["floorspace_million_sqft"]
            g = v["major_fuels_gross_intensity_thousand_btu_sqft"]
            self.assertLessEqual((e-.5)/(a+.5)*1000, g+.05)
            self.assertGreaterEqual((e+.5)/(a-.5)*1000, g-.05)
            self.assertLessEqual(v["building_intensity_p25_thousand_btu_sqft"],
                                 v["building_intensity_median_thousand_btu_sqft"])
            self.assertLessEqual(v["building_intensity_median_thousand_btu_sqft"],
                                 v["building_intensity_p75_thousand_btu_sqft"])
        self.assertEqual((n_est, n_rse, n_missing), (63, 42, 21))
        self.assertEqual(rows["inpatient"]["estimates"]["major_fuels_gross_intensity_thousand_btu_sqft"], 193.3)
        self.assertEqual(rows["outpatient"]["estimates"]["major_fuels_gross_intensity_thousand_btu_sqft"], 82.0)


if __name__ == "__main__":
    unittest.main()
