import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from scripts import build_qcor_icf_native_candidate as m

def row(o=2,k="011300",st="AL"):
    return (o,k,"AB12","2026-01-01",st,"qualified_postal_code","Complaint","recognized_literal","KA123","Standard","recognized_literal","nonmemo_tag","nonmemo_tag")
def item(st="AL",typ="8",o=7):
    return {"record":[o,st,typ,None],"directory_candidates":[]}
class Lookup:
    def __init__(self,d):self.d=d
    def get(self,r,k):return self.d.get((r,k))
class ICFNativeTests(unittest.TestCase):
    def test_proof_type(self):self.assertEqual(m.proof()["summary"]["stored_rows"],385707);self.assertEqual(m.type_code(),"8")
    def test_exact_identity(self):
        r=m.project([row()],Lookup({("iqies","011300"):item()}),{"01":"AL"})
        self.assertEqual(r[0][-2:],["iqies_icf_registry_candidate",7]);self.assertEqual(r[0][:13],list(row()))
    def test_holds(self):
        for d,p,state in [({},{"01":"AL"},"no_iqies_candidate"),({},{},"unqualified_source_prefix"),
                          ({},{"01":"AK"},"source_prefix_state_conflict"),({("iqies","011300"):item("AK")},{"01":"AL"},"registry_state_mismatch"),
                          ({("iqies","011300"):item(typ="11")},{"01":"AL"},"registry_type_mismatch"),
                          ({("qies","011300"):item()},{"01":"AL"},"qies_namespace_collision")]:
            r=m.project([row()],Lookup(d),p);self.assertEqual(r[0][-2:],[state,None])
        r=m.project([row(),row(3,st="AK")],Lookup({}),{"01":"AL"})
        self.assertTrue(all(x[-2:]==["conflicting_reported_states",None] for x in r))
    def test_pack_roundtrip_and_chunking(self):
        rows=m.project([row(),row(3),row(4,k="021301",st="AK")],Lookup({("iqies","011300"):item()}),{"01":"AL","02":"AK"})
        meta={"source_sha256":"a"*64}
        with tempfile.TemporaryDirectory() as td,patch.object(m,"MAX_ROWS",1):
            p=Path(td)/"pack";m.write_pack(p,meta,rows);r=m.verify_pack(p,meta,rows)
            self.assertEqual(r["shards"],3);self.assertEqual(r["source_observations"],3)
            self.assertEqual(r["summary"]["registry_association_states"],{"iqies_icf_registry_candidate":2,"no_iqies_candidate":1})
            self.assertFalse(r["public_promotion"])
            f=p/"shards"/"AL-000.json";f.write_bytes(f.read_bytes()+b" ")
            with self.assertRaises(ValueError):m.verify_pack(p,meta,rows)
    def test_source_ordinal_drift(self):
        with self.assertRaises(ValueError):m.project([row(3)],Lookup({}),{"01":"AL"})
if __name__=="__main__":unittest.main()
