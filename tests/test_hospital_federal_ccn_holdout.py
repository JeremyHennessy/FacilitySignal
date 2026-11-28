"""Offline guards for the published federal-hospital CCN holdout evidence."""
import json
from pathlib import Path
import unittest
from scripts import audit_hospital_federal_ccn_holdout as q

ROOT = Path(__file__).resolve().parents[1]


class HospitalFederalHoldoutTest(unittest.TestCase):
    def test_exact_released_projection(self):
        raw = (ROOT / "web/public-directory/hospital.json").read_bytes()
        expected, count = q.local_cohort(raw)
        self.assertEqual(len(expected), 164)
        self.assertEqual(count["numeric"], 5271)
        with self.assertRaises(ValueError):
            q.local_cohort(raw + b"\n")

    def test_literal_publisher_membership_and_projection(self):
        ids = {"12345F", "54321F"}
        rows = [{"facility_id": i, "hospital_type": t}
                for i,t in zip(sorted(ids), q.TYPES)]
        ok = q.corroborate({"count":2,"results":rows}, ids)
        self.assertTrue(ok["exact_membership"])
        for bad in (rows[:1], [rows[0], rows[0]], [dict(rows[0], name="unexpected"), rows[1]],
                    [dict(rows[0], facility_id="00000F"), rows[1]]):
            with self.assertRaises(ValueError):
                q.corroborate({"count":2,"results":bad}, ids)

    def test_aggregate_is_not_route_approval(self):
        data=json.loads((ROOT/"research/hospital_federal_ccn_holdout_20261128.json").read_bytes())
        x=data["publisher_subtype_cross_check"]
        self.assertEqual(x["acute_care_veterans_administration"]+x["acute_care_department_of_defense"],164)
        self.assertTrue(x["exact_unmodified_id_set_matches_held_projection"])
        self.assertEqual(data["publisher_navigation"]["verified_held_representative_destination_count"],0)
