import hashlib
import unittest
from scripts import qualify_cms_cmp_native_fields as m

def ref(day,suffix="a"):
    url="https://www.cms.gov/files/document/"+suffix+".pdf"
    return (day,url,hashlib.sha256(url.encode()).hexdigest(),"pdf_path_qualified")

class CMPNativeQualificationTests(unittest.TestCase):
    def test_exact_date_and_category_only(self):
        rows=[(1,"Example Hospital","2024-01-01",0,[ref("2025-01-02")]),
              (2,"Other Hospital Under Review","2024-01-01",1,[ref("2025-01-03","b")]),
              (3,"Ambiguous Hospital","2024-01-01",0,[ref("2025-01-04","c")])]
        actions=[(1,"example  hospital","CMP Notice","2025-01-02","mdy_only",[("hospital","AA","123456")]),
                 (2,"Example Hospital","Warning Notice","2025-01-02","mdy_only",[("hospital","AA","123456")]),
                 (3,"Other Hospital","CMP Notice","2025-01-03","mdy_only",[]),
                 (4,"Ambiguous Hospital","CMP Notice",None,"ambiguous",[])]
        x=m.analyze(rows,actions,3,3)
        self.assertEqual(x["exact_hpt_action_candidate_mentions"],{"none":2,"single":1,"multiple":0})
        self.assertEqual(x["unmatched_mentions_with_ambiguous_date_name_only"],1)
        self.assertEqual(x["indirect_directory_candidate_states"]["single_action_single_directory_candidate"],1)
        self.assertEqual(x["confirmed_property_links"],0)
        self.assertNotIn("Example Hospital",str(x))
    def test_multiple_action_candidates_not_resolved(self):
        rows=[(1,"Example Hospital","2024-01-01",0,[ref("2025-01-02")])]
        actions=[(i,"Example Hospital","CMP Notice","2025-01-02","mdy_only",[("hospital","AA","123456")]) for i in (1,2)]
        x=m.analyze(rows,actions,1,1)
        self.assertEqual(x["exact_hpt_action_candidate_mentions"]["multiple"],1)
        self.assertEqual(x["indirect_directory_candidate_states"],{"no_unique_action":1})
    def test_field_domain_failure_and_invalid_ambiguous_date(self):
        rows=[(1,"Fixture Hospital contact@example.test","2024-01-01",0,[ref("2025-01-02")])]
        x=m.analyze(rows,[],1,1)
        self.assertTrue(x["name_field_domain_exceptions"])
        self.assertNotIn("contact@example.test",str(x))
        with self.assertRaises(ValueError):m.analyze(rows,[(1,"Hospital","CMP Notice","2025-01-02","ambiguous",[])],1,1)
if __name__=="__main__":unittest.main()
