import unittest
from scripts import qualify_qcor_hha_current_association as m

class Lookup:
    def __init__(self,directory=None,records=None):
        self.directory=directory or {};self.records=records or {}
    def get(self,registry,ident):return self.records.get((registry,ident))

def row(o,ccn="010001",state="Alabama",status="qualified"):
    d={k:None for k in m.hha.COLS}
    d.update(source_ordinal=o,reported_ccn=ccn,reported_ccn_status=status,reported_state=state,reported_state_status="qualified")
    return tuple(d[k] for k in m.hha.COLS)

def record(state="AL",code="3",pairs=None):
    return {"record":[5,state,code],"directory_candidates":pairs or []}

class TestHHA(unittest.TestCase):
    def setUp(self):
        self.prefixes={"01":"AL","02":"AK"};self.directory={("home-health","010001"):"AL"}
        self.registry={("iqies","010001"):record(pairs=[["home-health","AL","same_state"]])}
    def analyze(self,rows,lookup):return m.analyze(rows,lookup,self.prefixes,len(rows),"3")
    def test_exact_repeated_observations(self):
        p,r=self.analyze([row(2),row(3)],Lookup(self.directory,self.registry))
        self.assertEqual(r["joint_candidate_states"],{"directory_registry":2})
        self.assertEqual(r["distinct_directory_candidates"],1)
        self.assertEqual(r["distinct_registry_candidate_ordinals"],1)
        self.assertEqual([x[0] for x in p],[2,3]);self.assertFalse(r["public_promotion"])
    def test_conflicting_context(self):
        p,r=self.analyze([row(2),row(3,state="Alaska")],Lookup(self.directory,self.registry))
        self.assertEqual(p[0][1],"conflicting_source_state")
        self.assertEqual(p[1][1],"reported_state_prefix_conflict")
        self.assertEqual(r["joint_candidate_states"],{"no_directory_no_registry":2})
    def test_namespace_collision(self):
        reg=dict(self.registry);reg[("qies","010001")]=record()
        p,r=self.analyze([row(2)],Lookup(self.directory,reg))
        self.assertEqual(p[0][3],"qies_namespace_collision")
        self.assertEqual(r["joint_candidate_states"],{"directory_no_registry":1})
    def test_wrong_registry_type_or_state(self):
        for s,c,expected in [("AL","12","registry_type_mismatch"),("AK","3","registry_state_mismatch")]:
            p,_=self.analyze([row(2)],Lookup(records={("iqies","010001"):record(s,c)}))
            self.assertEqual(p[0][3],expected);self.assertIsNone(p[0][4])
    def test_unqualified_ccn(self):
        p,r=self.analyze([row(2,status="numeric_source_value"),row(3,ccn=None,status="unqualified_literal")],Lookup(self.directory,self.registry))
        self.assertEqual(r["source_context_counts"],{"unqualified_reported_ccn":2})
        self.assertTrue(all(x[2] is None and x[4] is None for x in p))
    def test_registry_only(self):
        p,r=self.analyze([row(2)],Lookup(records={("iqies","010001"):record()}))
        self.assertEqual(r["joint_candidate_states"],{"no_directory_registry":1})
        self.assertEqual(p[0][4],("iqies",5))
    def test_source_ordinal(self):
        with self.assertRaises(Exception):self.analyze([row(3)],Lookup())
if __name__=="__main__":unittest.main()
