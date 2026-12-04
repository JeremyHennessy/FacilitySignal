import tempfile,unittest
from pathlib import Path
from scripts import build_qcor_hha_native_candidate as m

def row(o=2,authority="SA",ccn="010001",state="Alabama",level="Standard",tag="G0574",day="2021-11-01"):
    d={k:None for k in m.enrich.COLS}
    d.update(source_ordinal=o,reported_ccn=ccn,reported_ccn_status="qualified" if ccn else "unqualified_literal",
             reported_state=state,reported_state_status="qualified",survey_authority=authority,survey_authority_status="qualified",
             survey_type="Complaint",survey_type_status="qualified",survey_date=day,survey_date_status="qualified",
             survey_event="ABC123",survey_event_status="qualified",deficiency_tag=tag,deficiency_tag_status="qualified" if tag else "blank",
             reported_tag_level=level,reported_tag_level_status="qualified" if level else "blank",
             reported_ij="No",reported_ij_status="qualified",reported_certification_status="blank",
             reported_cfr="484.60(a)",reported_cfr_status="bounded_reported_reference",reported_visit_status="blank")
    d["enriched_row_kind"]=m.enrich.kind(d["deficiency_tag"],d["deficiency_tag_status"],d["reported_tag_level"],d["reported_tag_level_status"])
    d["disclosure_review_state"]=m.enrich.disclosure(d)
    return tuple(d[k] for k in m.enrich.COLS)

def pair(o=2):return (o,"hha_directory_candidate",("home-health","AL","010001"),"iqies_hha_registry_candidate",("iqies",4))

class HhaNativeTests(unittest.TestCase):
    def setUp(self):self.prefixes={"01":"AL","02":"AK"}
    def project(self,rows,pairs):return m.project(rows,pairs,self.prefixes)
    def test_pin(self):self.assertEqual(m.proof()["source_observations"],134770)
    def test_linked_row(self):
        d=dict(zip(m.FIELDS,self.project([row()],[pair()])[0]))
        self.assertEqual(d["qualified_ccn_literal"],"010001");self.assertTrue(d["directory_candidate"])
        self.assertEqual(d["registry_candidate_ordinal"],4);self.assertEqual(d["reported_ij"],"No")
        self.assertEqual(d["enriched_row_kind"],"nonmemo_tag")
    def test_held_identity(self):
        a=(2,"reported_state_prefix_conflict",None,"reported_state_prefix_conflict",None)
        d=dict(zip(m.FIELDS,self.project([row(state="Alaska")],[a])[0]))
        self.assertEqual(d["state_code"],"AK");self.assertIsNone(d["qualified_ccn_literal"])
        self.assertFalse(d["directory_candidate"])
        with self.assertRaises(ValueError):self.project([row(state="Alaska")],[pair()])
    def test_hha_ao_pre_cutoff_and_sa_fields(self):
        d=dict(zip(m.FIELDS,self.project([row(authority="CHAP")],[pair()])[0]))
        self.assertEqual(d["disclosure_review_state"],"posted_ao_hha_factual_review_candidate")
        changed=dict(zip(m.enrich.COLS,row(authority="CHAP")));changed.update(reported_visit="1",reported_visit_status="qualified")
        with self.assertRaises(ValueError):self.project([tuple(changed[k] for k in m.enrich.COLS)],[pair()])
    def test_unknown_value_and_ordinal(self):
        changed=dict(zip(m.enrich.COLS,row()));changed.update(reported_cfr="arbitrary text",reported_cfr_status="bounded_reported_reference")
        with self.assertRaises(ValueError):self.project([tuple(changed[k] for k in m.enrich.COLS)],[pair()])
        with self.assertRaises(ValueError):self.project([row(o=3)],[pair(o=3)])
    def test_no_tag_and_pack_roundtrip(self):
        rows=self.project([row(),row(o=3,level=None,tag=None)],[pair(),pair(3)])
        s=m.summarize(rows,2);self.assertEqual(s["row_kinds"],{"no_tag_reported":1,"nonmemo_tag":1})
        meta={"source_sha256":"a"*64}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"pack";m.write_pack(p,meta,rows,s);v=m.verify_pack(p,meta,rows)
            self.assertEqual(v["source_observations"],2);self.assertFalse(v["public_promotion"])
            f=p/"shards"/"AL.json";f.write_text(f.read_text()+" ")
            with self.assertRaises(ValueError):m.verify_pack(p,meta,rows)
if __name__=="__main__":unittest.main()
