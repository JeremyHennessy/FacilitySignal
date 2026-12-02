import copy
import tempfile
import unittest
from pathlib import Path
from scripts import build_cms_public_notice_candidate as m
from scripts import archive_cms_public_notices as a

class Lookup:
    def __init__(self):
        self.directory={("hospital","001234"):"AL"}
        self.items={("qies","001234"):{"record":[12,"AL","1"],"directory_candidates":[["hospital","AL","same_state",1,1,1]]},
                    ("clia","01D1234567"):{"record":[23,"AL","12"],"directory_candidates":[]}}
    def get(self,r,k):return self.items.get((r,k))
def row(o,typ,state,ident,shape,action="Termination Notice"):
    return (o,a.digest([o]),"2025-01-02",typ,state,action,a.digest(action),ident,a.digest(ident),shape)

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.lookup=Lookup()
        self.private=[row(1,"Hospital","AL","001234","numeric_6"),row(2,"Clinical Lab","AL","01D1234567","clia_10","Limitation of CLIA cert"),row(3,"Hospital","AK","123456","numeric_6"),row(4,"Hospital",None,"654321","numeric_6",None)]
        pairs,self.expected=m.qual.analyze(self.private,self.lookup,4)
        self.expected["candidate_rows_sha256"]=a.digest(pairs)
        self.source={"action_counts":{"Termination Notice":2,"Limitation of CLIA cert":1},"unresolved_action_rows":1,
                     "provider_type_counts":{"Hospital":3,"Clinical Lab":1},"jurisdiction_counts":{"AL":2,"AK":1,"missing":1},
                     "identifier_shape_counts":{"numeric_6":3,"clia_10":1},"notice_date_min":"2025-01-02","notice_date_max":"2025-01-02"}
        self.rows=m.project(self.private,pairs)
    def test_public_scope_and_parity(self):
        s=m.validate(self.rows,self.lookup,self.expected,self.source)
        self.assertEqual(s["withheld_identifier_rows"],2)
        self.assertNotIn("123456",str(self.rows[2]))
        self.assertNotIn("654321",str(self.rows[3]))
        self.assertEqual(s["confirmed_property_links"],0)
        self.assertEqual(self.rows[1][7],["clia",23,"01D1234567","AL"])
        self.assertIsNone(self.rows[1][8]);self.assertIsNone(self.rows[3][4])
    def test_reject_unqualified_identifier_or_link(self):
        for i,k,val in ((2,7,["qies",12,"001234","AL"]),(1,8,["hospital","AL","001234"]),(0,7,["qies",13,"001234","AL"]),(3,4,"Private Fixture"),(1,2,"Private Fixture")):
            bad=copy.deepcopy(self.rows);bad[i][k]=val
            with self.assertRaises(ValueError):m.validate(bad,self.lookup,self.expected,self.source)
    def test_pack_contract(self):
        meta={"source_sha256":"a"*64}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"pack"
            m.write_pack(root,meta,self.rows,m.validate(self.rows,self.lookup,self.expected,self.source))
            self.assertEqual(m.verify_pack(root,meta,self.lookup,self.expected,self.source)["source_rows"],4)
            (root/"shards/notices.json").write_text("{}")
            with self.assertRaises((ValueError,KeyError)):m.verify_pack(root,meta,self.lookup,self.expected,self.source)

if __name__=="__main__":unittest.main()
