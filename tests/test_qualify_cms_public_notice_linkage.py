import unittest
from scripts import qualify_cms_public_notice_linkage as m
from scripts import archive_cms_public_notices as a

class Lookup:
    def __init__(self):
        self.directory={("hospital","001234"):"AL"}
        self.items={("qies","001234"):{"record":[12,"AL","1"],"directory_candidates":[["hospital","AL","same_state",1,1,1]]},
                    ("clia","01D1234567"):{"record":[23,"AL","12"],"directory_candidates":[]}}
    def get(self,r,k):return self.items.get((r,k))

def row(o,typ,state,ident,shape,action="Termination Notice"):
    return (o,a.digest([o]),"2025-01-02",typ,state,action,a.digest(action),ident,a.digest(ident),shape)

class LinkageTests(unittest.TestCase):
    def test_exact_namespace_candidates(self):
        rows=[row(1,"Hospital","AL","001234","numeric_6"),row(2,"Clinical Lab","AL","01D1234567","clia_10","Limitation of CLIA cert")]
        pairs,s=m.analyze(rows,Lookup(),2)
        self.assertEqual(pairs[0],(1,"registry_and_directory_candidate",("qies",12),("hospital","AL","001234")))
        self.assertEqual(pairs[1],(2,"clia_registry_candidate",("clia",23),None))
        self.assertEqual(s["confirmed_property_links"],0)
        self.assertNotIn("001234",str(s));self.assertNotIn("01D1234567",str(s))
    def test_conflict_missing_and_incompatible_fail_closed(self):
        rows=[row(1,"Hospital","AL","001234","numeric_6"),row(2,"Hospital","AK","001234","numeric_6"),
              row(3,"Clinical Lab",None,"01D9876543","clia_10"),row(4,"Rural Health Clinic (RHC)","AL","01D1234567","clia_10"),
              row(5,"Clinical Lab","AL",None,"other"),row(6,"Hospital","AL","001235","numeric_6",None)]
        pairs,s=m.analyze(rows,Lookup(),6)
        self.assertEqual(s["association_states"],{"conflicting_notice_context":2,"missing_reported_state":1,"unsupported_provider_type":1,"unresolved_action":1,"unresolved_identifier":1})
        self.assertTrue(all(x[2] is None and x[3] is None for x in pairs))
    def test_registry_state_type_and_directory_conflict(self):
        rows=[row(1,"Hospital","AK","001234","numeric_6")]
        _,s=m.analyze(rows,Lookup(),1);self.assertEqual(s["association_states"],{"registry_state_mismatch":1})
        lookup=Lookup();lookup.items[("qies","001234")]["record"][2]="9"
        _,s=m.analyze([row(1,"Hospital","AL","001234","numeric_6")],lookup,1)
        self.assertEqual(s["association_states"],{"registry_type_mismatch":1})

if __name__=="__main__":unittest.main()
