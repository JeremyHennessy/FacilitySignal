import unittest
from scripts.reconcile_hospital_county_membership import reconcile

class CountyMembershipTests(unittest.TestCase):
    def test_exact_membership_not_risk_attribution(self):
        rows=[(1,"AL","010001","Match","Exact","01001","01001000100"),
              (2,"AL","010002","Match","Exact","01003","01003000100"),
              (3,"AL","010003","No_Match",None,None,None),
              (4,"AL","010004","Match","Exact","01001","01001000200")]
        a=reconcile(rows,["01001","01005"])
        self.assertEqual(a["dispositions"],{"unresolved_geography":1,"candidate_county_present_in_fema":2,"candidate_county_absent_from_fema":1})
        self.assertEqual(a["distinct_matched_counties"],1)
        self.assertEqual(a["distinct_unmatched_candidate_counties"],1)
        self.assertEqual(a["property_risk_attributions"],0)
        self.assertEqual(a["retained_provider_join_rows"],0)
        self.assertFalse(a["public_promotion"])
        self.assertNotIn("010001",str(a))
    def test_reject_bad_keys(self):
        row=(1,"AL","010001","Match","Exact","01001","01001000100")
        with self.assertRaises(ValueError):reconcile([row,row],["01001"])
        with self.assertRaises(ValueError):reconcile([row],["01001","01001"])
        with self.assertRaises(ValueError):reconcile([row[:-1]+("01003000100",)],["01001"])
