import unittest
from scripts import qualify_qcor_asc_registry_linkage as m

def row(o=2,k="01C0001000",st="AL",status="qualified_postal_code"):
    return (o,k,"EV","2026-01-01",st,status,"Complaint","recognized_literal","Q0181","Standard","recognized_literal","nonmemo_tag","nonmemo_tag")

class Lookup:
    def __init__(self,entries):self.entries=entries
    def get(self,registry,key):return self.entries.get((registry,key))

def item(st="AL",typ="11",o=7,dirs=None):
    return {"record":[o,st,typ,None],"directory_candidates":dirs or []}

class ASCRegistryTests(unittest.TestCase):
    def test_documented_type(self):self.assertEqual(m.type_code(),"11")
    def test_exact_long_id_and_same_state(self):
        l=Lookup({("iqies","01C0001000"):item()})
        s=m.analyze([row(),row(3)],l,2,"11")
        self.assertEqual(s["association_states"],{"iqies_asc_registry_candidate":2})
        self.assertEqual(s["distinct_registry_candidate_ordinals"],1);self.assertEqual(s["confirmed_facility_associations"],0)
    def test_no_truncation_or_incompatible_scope(self):
        for entries,state in [
            ({("iqies","010000"):item()},"no_iqies_candidate"),
            ({("iqies","01C0001000"):item("AK")},"registry_state_mismatch"),
            ({("iqies","01C0001000"):item(typ="12")},"registry_type_mismatch"),
            ({("qies","01C0001000"):item(),("iqies","01C0001000"):item()},"qies_namespace_collision")]:
            s=m.analyze([row()],Lookup(entries),1,"11")
            self.assertEqual(s["association_states"],{state:1})
            self.assertEqual(s["distinct_registry_candidate_ordinals"],0)
    def test_conflicting_state_holds_both(self):
        l=Lookup({("iqies","01C0001000"):item()})
        s=m.analyze([row(),row(3,st="AK")],l,2,"11")
        self.assertEqual(s["association_states"],{"conflicting_source_states":2})
        self.assertEqual(s["multi_state_source_identifiers"],1)
    def test_unqualified_and_wrong_namespace(self):
        self.assertEqual(m.analyze([row(st=None,status="missing")],Lookup({}),1,"11")["association_states"],{"unqualified_reported_state":1})
        with self.assertRaises(ValueError):m.analyze([row(k="011500")],Lookup({}),1,"11")
        with self.assertRaises(ValueError):m.analyze([row(3)],Lookup({}),1,"11")
    def test_reject_invented_directory_candidate(self):
        l=Lookup({("iqies","01C0001000"):item(dirs=[["other"]])})
        with self.assertRaises(ValueError):m.analyze([row()],l,1,"11")
if __name__=="__main__":unittest.main()
