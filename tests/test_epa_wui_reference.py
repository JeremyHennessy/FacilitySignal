import copy
import json
import unittest
from scripts.archive_epa_wui_reference import CANDIDATE, verify_text

METHODOLOGY = "calendar year 2019. None of these submissions is verified by EPA. The data should not be interpreted as being statistically representative."
TABLE = """June 2023 WUI Percentile Number of Observations
Hospital (General Medical &
Surgical) 347 14.30 38.28 55.71 77.44 151.18 107,000 Gal/hospital bed/year
Hotel 1488
Medical Offices (includes Urgent
Care/Clinic/Other Outpatient) 1,177 5.73 12.86 23.40 38.82 84.71 N/A
Multifamily 258
Senior Living Community 1,232 22.18 39.80 56.41 77.69 129.26 39,800 Gal/resident/year
Supermarket 432"""

class WuiReferenceTests(unittest.TestCase):
    def setUp(self):
        self.candidate = json.loads(CANDIDATE.read_text())

    def test_exact_aggregate_rows(self):
        summary = verify_text(METHODOLOGY,TABLE,self.candidate)
        self.assertEqual(summary["source_rows_screened"],3)
        self.assertEqual(summary["site_or_system_rows_retained"],0)
        self.assertFalse(summary["public_promotion"])
        self.assertIsNone(summary["reference_rows"][1]["operating_median"])

    def test_numerical_drift_fails(self):
        with self.assertRaises(ValueError):
            verify_text(METHODOLOGY,TABLE.replace("55.71","55.72"),self.candidate)

    def test_unit_drift_fails(self):
        with self.assertRaises(ValueError):
            verify_text(METHODOLOGY,TABLE.replace("Gal/hospital bed/year","Gal/worker/year"),self.candidate)

    def test_methodology_drift_fails(self):
        with self.assertRaises(ValueError):
            verify_text("calendar year 2020",TABLE,self.candidate)

    def test_candidate_scope_drift_fails(self):
        changed=copy.deepcopy(self.candidate)
        changed["percentile_order"]=[95,75,50,25,5]
        with self.assertRaises(ValueError):
            verify_text(METHODOLOGY,TABLE,changed)
