import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from scripts import build_qcor_asc_native_candidate as m

def row(o=2,k="01C0001000",st="AL"):
    return (o,k,"AB12","2026-01-01",st,"qualified_postal_code","Complaint","recognized_literal","Q0181","Standard","recognized_literal","nonmemo_tag","nonmemo_tag")
def item(st="AL",typ="11",o=7):
    return {"record":[o,st,typ,None],"directory_candidates":[]}
class Lookup:
    def __init__(self,d):self.d=d
    def get(self,r,k):return self.d.get((r,k))
class ASCNativeTests(unittest.TestCase):
    def test_proof_type(self):self.assertEqual(m.proof()[0]["summary"]["stored_rows"],61524);self.assertEqual(m.linkage.type_code(),"11")
    def test_exact_identity(self):
        r,d=m.project([row()],Lookup({("iqies","01C0001000"):item()}),"11")
        self.assertEqual(r[0][-2:],["iqies_asc_registry_candidate",7]);self.assertEqual(r[0][:13],list(row()))
        self.assertEqual(d,m.linkage.analyze([row()],Lookup({("iqies","01C0001000"):item()}),1,"11")["candidate_rows_sha256"])
    def test_holds(self):
        for entries,state in [({},"no_iqies_candidate"),({("iqies","010000"):item()},"no_iqies_candidate"),
                    ({("iqies","01C0001000"):item("AK")},"registry_state_mismatch"),
                    ({("iqies","01C0001000"):item(typ="8")},"registry_type_mismatch"),
                    ({("qies","01C0001000"):item()},"qies_namespace_collision")]:
            r,_=m.project([row()],Lookup(entries),"11");self.assertEqual(r[0][-2:],[state,None])
        r,_=m.project([row(),row(3,st="AK")],Lookup({}),"11")
        self.assertTrue(all(x[-2:]==["conflicting_source_states",None] for x in r))
    def test_pack_roundtrip_and_chunking(self):
        rows,_=m.project([row(),row(3),row(4,k="02C0001002",st="AK")],Lookup({("iqies","01C0001000"):item()}),"11")
        meta={"source_sha256":"a"*64}
        with tempfile.TemporaryDirectory() as td,patch.object(m,"MAX_ROWS",1):
            p=Path(td)/"pack";m.write_pack(p,meta,rows);r=m.verify_pack(p,meta,rows)
            self.assertEqual(r["shards"],3);self.assertEqual(r["source_observations"],3)
            self.assertEqual(r["summary"]["registry_association_states"],{"iqies_asc_registry_candidate":2,"no_iqies_candidate":1})
            self.assertFalse(r["public_promotion"])
            f=p/"shards"/"AL-000.json";f.write_bytes(f.read_bytes()+b" ")
            with self.assertRaises(ValueError):m.verify_pack(p,meta,rows)
    def test_wrong_namespace_or_ordinal(self):
        with self.assertRaises(ValueError):m.project([row(3)],Lookup({}),"11")
        with self.assertRaises(ValueError):m.project([row(k="011300")],Lookup({}),"11")
if __name__=="__main__":unittest.main()
