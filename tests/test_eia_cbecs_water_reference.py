"""Guard the distinct survey and response-quality grains of EIA water evidence."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research"


class EiaWaterReferenceTest(unittest.TestCase):
    def test_scope_and_published_summary(self):
        d = json.loads((ROOT / "eia_cbecs_water_2012_aggregate_20261130.json").read_text())
        c = d["consumption_scope"]
        self.assertEqual(d["survey_year"], 2012)
        self.assertEqual(d["publication_date"], "2017-02-09")
        self.assertEqual(c["building_area_sqft_exclusive_lower_bound"], 200000)
        a, h = c["all_large_commercial"], c["inpatient_healthcare"]
        self.assertEqual(a["annual_water_billion_us_gallons_approx"], 359)
        self.assertLessEqual(a["water_using_building_count_estimate"], a["building_count_estimate"])
        self.assertEqual([h[k] for k in ("share_large_building_count_pct_rounded",
            "share_large_building_floorspace_pct_rounded", "share_large_building_water_pct_rounded")], [7, 11, 26])
        self.assertEqual(h["approximation_direction"], "publisher says almost 50")
        self.assertEqual(h["annual_water_us_gallons_per_sqft_pre1960_rounded"], 55)
        self.assertEqual(h["annual_water_us_gallons_per_sqft_2000_or_later_rounded"], 45)
        self.assertNotIn("annual_water_us_gallons_per_sqft_1960_or_later_rounded", h)
        self.assertEqual(len(a) + sum(type(v) in (int, float) for v in h.values()), 10)
        self.assertIsNone(c["rse"])
        self.assertIsNone(d["acquisition"]["raw_sha256"])
        self.assertEqual(d["counts"]["facility_records"], 0)
        self.assertEqual(d["counts"]["canonical_matches"], 0)

    def test_reporting_grain_and_unpublished_tower_volume(self):
        d = json.loads((ROOT / "eia_cbecs_water_2012_aggregate_20261130.json").read_text())
        q = d["response_quality_scope"]
        rows = {r["id"]: (r["before"], r["after"]) for r in q["rows"]}
        self.assertEqual(len(rows), len(q["rows"]))
        self.assertEqual(rows, {"all": (31, 26), "large_over_200000_sqft": (48, 40),
            "inpatient_healthcare": (51, 44), "outpatient_healthcare": (26, 24),
            "nursing": (18, 16), "laboratory": (49, 46)})
        for before, after in rows.values():
            self.assertTrue(0 <= after <= before <= 100)
        self.assertEqual(q["cooling_tower_water_reporting_pct"], 8)
        self.assertIn("not published", q["cooling_tower_estimates_status"])
        self.assertIn("not restricted to large buildings", q["grain"])
        self.assertEqual(d["counts"]["published_reporting_rate_observations"], 2 * len(rows) + 1)
        self.assertIn("No water expenditure collected", " ".join(d["limitations"]))


if __name__ == "__main__":
    unittest.main()
