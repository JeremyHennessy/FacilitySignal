import unittest
from scripts.qualify_nc_planning_overlap import compare


class PlanningOverlapTests(unittest.TestCase):
    def test_disjoint_partition_and_multiplicity(self):
        p = [("000001","1"),("000002","7"),("000003","2"),("000004","3")]
        d = [(1,"000001","single_six_digit_fid"),(2,"000003","single_six_digit_fid"),(3,"000003","single_six_digit_fid"),(4,None,"missing")]
        r = [(1,"000002","single_six_digit_fid"),(2,"000003","single_six_digit_fid"),(3,None,"unresolved_fid_literal"),(4,"000005","single_six_digit_fid")]
        x = compare(p,d,r)
        self.assertEqual(x["planning_fid_partition"], {"decision_only":1,"response_only":1,"both_prior_registers":1,"neither_prior_register":1})
        self.assertEqual(x["decision_observations_with_shared_fid"],3)
        self.assertEqual(x["response_observations_with_shared_fid"],2)
        self.assertEqual(x["decision_response_observations_for_three_register_fids"],{"decision":2,"response":1})
        self.assertEqual(x["decision_fid_states_unqualified"],{"missing":1})
        self.assertEqual(x["response_fid_states_unqualified"],{"unresolved_fid_literal":1})
        self.assertNotIn("000003",str(x))
        for key in ("retained_pair_rows","confirmed_same_projects","confirmed_facility_or_property_links","confirmed_installed_equipment","confirmed_procurement_intent"):
            self.assertEqual(x[key],0)
        self.assertIs(x["public_promotion"],False)

    def test_no_matches(self):
        x=compare([("000001","1")],[(1,"000002","single_six_digit_fid")],[])
        self.assertEqual(x["planning_fid_partition"]["neither_prior_register"],1)
        self.assertEqual(x["decision_observations_with_shared_fid"],0)

    def test_fail_closed_on_invalid_literals_and_duplicates(self):
        for p,d in [
            ([("000001","1"),("000001","2")],[]),
            ([("1","2")],[]),
            ([("000001","0")],[]),
            ([("000001","1")],[(1,"000001","missing")]),
            ([("000001","1")],[(1,"123456","single_six_digit_fid"),(1,"123456","single_six_digit_fid")]),
        ]:
            with self.subTest(p=p,d=d), self.assertRaises(ValueError):
                compare(p,d,[])


if __name__=="__main__":
    unittest.main()
