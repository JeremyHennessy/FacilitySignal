import copy
import tempfile
import unittest
from pathlib import Path
from scripts import build_qcor_opo_candidate as m

class Lookup:
    def get(self,r,k):
        return {"record":[12,"AL","13"],"directory_candidates":[]} if (r,k)==("iqies","001234") else None

class CandidateTests(unittest.TestCase):
    def setUp(self):
        self.lookup=Lookup()
        self.private=[(2,"001234","E1","2025-01-02","A0001","nonmemo_tag","AL","qualified_postal_code"),
                      (3,"001234","E1","2025-01-02","A0000","memo","AL","qualified_postal_code")]
        self.q={"blank_rows":0,"rejected_rows":0,"input_rows":2,"stored_rows":2,
                "row_kinds":{"nonmemo_tag":1,"memo":1},"distinct_provider_keys":1,
                "distinct_survey_event_keys":1,"events_with_nonmemo_tag":1,"events_without_nonmemo_tag":0}
        self.pin={"summary":m.archive.validate(self.private,self.q),
                  "publisher":{"projected_rows_sha256":m.archive.digest(self.private)}}
        pairs,self.expected=m.qual.analyze(self.private,self.lookup,"13",2)
        self.expected["candidate_rows_sha256"]=m.archive.digest(pairs)
        self.rows=m.project(self.private,pairs)
    def test_pins(self):
        self.assertEqual(m.proof()["source_observations"],917)
    def test_public_scope_and_exact_parity(self):
        s=m.validate(self.rows,self.lookup,self.expected,self.q,self.pin)
        self.assertEqual(s["source_observations"],2)
        self.assertEqual(s["distinct_survey_event_keys"],1)
        self.assertEqual(s["confirmed_property_links"],0)
        self.assertEqual(self.rows[0][-1],12)
    def test_reject_field_changes(self):
        for i,k,v in [(0,1,"001235"),(0,3,"2025-01-03"),(0,4,"A0002"),(0,6,"NY"),(0,8,13)]:
            bad=copy.deepcopy(self.rows);bad[i][k]=v
            with self.subTest(k=k),self.assertRaises(Exception):
                m.validate(bad,self.lookup,self.expected,self.q,self.pin)
        with self.assertRaises(Exception):m.project(self.private,[(2,"no_iqies_candidate",None),(3,"no_iqies_candidate",None)])
    def test_pack(self):
        meta={"source_sha256":"a"*64}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"pack"
            m.write_pack(root,meta,self.rows,m.validate(self.rows,self.lookup,self.expected,self.q,self.pin))
            self.assertEqual(m.verify_pack(root,meta,self.lookup,self.expected,self.q,self.pin)["source_rows"],2)
            (root/"shards/observations.json").write_text("{}")
            with self.assertRaises(Exception):m.verify_pack(root,meta,self.lookup,self.expected,self.q,self.pin)
