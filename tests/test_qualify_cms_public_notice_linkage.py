import unittest
from scripts import qualify_cms_public_notice_linkage as m

class Registry:
    def __init__(self,rows=None):self.rows=rows or {}
    def get(self,reg,key):return self.rows.get((reg,key))

def row(i,typ,st,ident,shape="numeric_6",action="Termination Notice"):
    return (i,"a"*64,"2026-01-01",typ,st,action,"b"*64,ident,m.notice.digest(ident),shape)

class LinkageTests(unittest.TestCase):
    def test_scoped_exact_candidates_and_conflicts(self):
        d={("hospital","123456"):"CA",("rehabilitation","123456"):"CA",("hospital","123457"):"CA",("nursing","123458"):"NY"}
        reg=Registry({("qies","123456"):([1,"CA","01"],[]),("qies","123457"):([2,"CA","01"],[])})
        rows=[row(1,"Hospital","CA","123456"),row(2,"Critical Access Hospital (CAH)","CA","123457"),
              row(3,"Skilled Nursing Facility (SNF)","CA","123458"),row(4,"Hospital",None,"123459"),
              row(5,"Ambulatory Surgical Center (ASC)","CA","123460"),row(6,"Hospital","CA",None,"other",None)]
        p,s=m.project(rows,d,reg,6)
        self.assertEqual(s["directory_candidate_pairs"],3)
        self.assertEqual(s["eligible_public_identifier_rows"],2)
        self.assertEqual([x[7] for x in p],["multiple_directory_candidates","single_directory_candidate",
            "directory_state_conflict","state_missing","provider_family_not_supported","identifier_unresolved"])
        self.assertIsNone(p[2][6]);self.assertIsNone(p[3][6]);self.assertIsNone(p[4][6]);self.assertIsNone(p[5][4])
        self.assertEqual(s["confirmed_property_links"],0)
        self.assertNotIn("a"*64,str(p))
    def test_clia_namespace_is_separate(self):
        reg=Registry({("clia","12D1234567"):([1,"CA",None],[]),("clia","12D1234568"):([2,"CA",None],[])})
        rows=[row(1,"Clinical Lab","CA","12D1234567","clia_10"),
              row(2,"Clinical Lab","NY","12D1234568","clia_10"),
              row(3,"Clinical Lab","CA","123456"),
              row(4,"Hospital","CA","12D1234569","clia_10")]
        p,s=m.project(rows,{("hospital","123456"):"CA"},reg,4)
        self.assertEqual([x[7] for x in p],["clia_same_state_registry_candidate","clia_registry_state_conflict",
            "identifier_namespace_unqualified","identifier_namespace_unqualified"])
        self.assertEqual(s["directory_candidate_pairs"],0)
        self.assertEqual(s["registry_candidate_observations"],{"clia":1})
        self.assertEqual(p[0][9],["clia","12D1234567","CA"])
    def test_cross_context_and_unresolved_action_are_withheld(self):
        d={("hospital","123456"):"CA",("hospital","123457"):"CA"}
        reg=Registry({("qies","123456"):([1,"CA","1"],[]),("qies","123457"):([2,"CA","1"],[])})
        rows=[row(1,"Hospital","CA","123456"),row(2,"Hospital","NY","123456"),
              row(3,"Hospital","CA","123457",action=None)]
        p,s=m.project(rows,d,reg,3)
        self.assertEqual(s["association_states"],{"conflicting_notice_context":2,"unresolved_action":1})
        self.assertEqual(s["multi_context_reported_identifiers"],1)
        self.assertTrue(all(x[6] is None and not x[8] and x[9] is None for x in p))
    def test_registry_contradiction_withholds_directory_candidate(self):
        d={("hospital","123456"):"CA"}
        for record,reason in [([1,"NY","1"],"registry_state_conflict"),([1,None,"1"],"registry_state_missing"),([1,"CA","7"],"registry_type_conflict")]:
            p,s=m.project([row(1,"Hospital","CA","123456")],d,Registry({("qies","123456"):(record,[])}),1)
            self.assertEqual(p[0][7],reason)
            self.assertIsNone(p[0][6]);self.assertFalse(p[0][8])
    def test_registry_only_and_no_current_status(self):
        p,s=m.project([row(1,"Hospice","CA","123456")],{},Registry({("iqies","123456"):([1,"CA","12"],[])}),1)
        self.assertEqual(p[0][7],"registry_candidate_only")
        self.assertEqual(s["eligible_public_identifier_rows"],1)
        self.assertEqual(s["confirmed_property_links"],0)
        with self.assertRaises(ValueError):m.project([row(2,"Hospice","CA","123456")],{},Registry(),1)

if __name__=="__main__":unittest.main()
