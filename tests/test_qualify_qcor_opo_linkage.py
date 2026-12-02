import unittest
from scripts import qualify_qcor_opo_linkage as m

def row(o=2,ccn="123456",state="NY",status="qualified_postal_code"):
    return (o,ccn,"EVENT","2020-01-01","A0001","nonmemo_tag",state,status)

class Lookup:
    def __init__(self,items):self.items=items
    def get(self,registry,key):return self.items.get((registry,key))

def item(state="NY",code="13",ordinal=4):
    return {"record":[ordinal,state,code],"directory_candidates":[]}

class OpoLinkage(unittest.TestCase):
    def test_pins(self):
        self.assertEqual(m.type_code(),"13")
        self.assertEqual(m.pinned()["summary"]["stored_rows"],917)
        self.assertEqual(m.pinned_delivery()["release"],m.DELIVERY_RELEASE)
    def test_exact_and_repeated(self):
        rows=[row(),row(3)]
        pairs,out=m.analyze(rows,Lookup({("iqies","123456"):item()}),"13",2)
        self.assertEqual(out["association_states"],{"iqies_registry_candidate":2})
        self.assertEqual(out["distinct_registry_candidate_ordinals"],1)
        self.assertEqual(out["provider_keys_by_state"],{"iqies_registry_candidate":1})
        self.assertEqual(out["survey_event_keys_by_state"],{"iqies_registry_candidate":1})
        self.assertEqual(out["confirmed_property_links"],0)
        self.assertEqual(pairs[1],(3,"iqies_registry_candidate",("iqies",4)))
    def test_mismatch(self):
        for items,status in [
            ({},"no_iqies_candidate"),
            ({("iqies","123456"):item("NJ")},"registry_state_mismatch"),
            ({("iqies","123456"):item(code="12")},"registry_type_mismatch"),
            ({("iqies","123456"):item(),("qies","123456"):item()},"qies_namespace_collision"),
            ({("qies","123456"):item()},"qies_namespace_collision")]:
            with self.subTest(status=status):
                self.assertEqual(m.classify(row(),{"123456":{"NY"}},Lookup(items),"13"),(status,None))
    def test_conflicts(self):
        rows=[row(),row(3,state="NJ")]
        pairs,out=m.analyze(rows,Lookup({("iqies","123456"):item()}),"13",2)
        self.assertEqual(out["association_states"],{"conflicting_workbook_state":2})
        self.assertEqual(out["multi_context_provider_keys"],1)
        self.assertTrue(all(p[2] is None for p in pairs))
    def test_missing_and_ordinal(self):
        self.assertEqual(m.classify(row(state=None,status="missing"),{"123456":{None}},Lookup({}),"13"),("unqualified_reported_state",None))
        with self.assertRaises(Exception):m.analyze([row(4)],Lookup({}),"13",1)
    def test_unexpected_directory(self):
        i=item();i["directory_candidates"]=[["hospital","NY","same_state",1,1,1]]
        with self.assertRaises(Exception):
            m.classify(row(),{"123456":{"NY"}},Lookup({("iqies","123456"):i}),"13")
