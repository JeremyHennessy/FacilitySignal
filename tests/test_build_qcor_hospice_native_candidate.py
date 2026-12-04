import json,tempfile,unittest
from pathlib import Path
from scripts import build_qcor_hospice_native_candidate as m

def fixture(ordinal=2,authority="SA",day="2022-10-01",opaque=False,ident=None):
    d={k:None for k in m.review.FIELDS}
    d.update(source_ordinal=ordinal,reported_state="Alabama",reported_state_status="qualified",
             reported_ccn_status="qualified" if ident else "pending",qualified_ccn_literal=ident,
             ccn_prefix_state="AL" if ident else None,ccn_qualification="documented_same_state" if ident else "pending",
             survey_authority=authority,survey_authority_status="qualified",survey_end_date=day,survey_end_date_status="qualified",
             survey_type="Complaint",survey_type_status="qualified",survey_event=None if opaque else "1234567",
             survey_event_status="unqualified_literal" if opaque else "qualified",
             survey_visit_status="blank",certification_status_status="blank",deficiency_tag="L0123",deficiency_tag_status="qualified",
             tag_level="Standard",tag_level_status="qualified",immediate_jeopardy="No",immediate_jeopardy_status="qualified",
             row_kind="nonmemo_tag",event_literal="ABC1234/DEF/123/A" if opaque else "1234567",
             event_literal_status="opaque_compound" if opaque else "prior_qualified",cfr_literal="418.56(a)",cfr_literal_status="bounded_reported_reference",
             disclosure_eligibility="posted_state_agency_factual_review_candidate" if authority=="SA" else "posted_ao_factual_review_candidate",
             directory_association_state="hospice_directory_candidate" if ident else "source_pending",
             directory_candidate=("hospice","AL",ident) if ident else None,
             registry_association_state="iqies_hospice_registry_candidate" if ident else "source_pending",
             registry_candidate=("iqies",123) if ident else None)
    return tuple(d[k] for k in m.review.FIELDS)

class TestNativeHospice(unittest.TestCase):
    def test_receipt(self):self.assertEqual(m.proof()["eligible_review_observations"],78509)
    def test_source_and_held_opaque(self):
        rows=m.project([fixture(opaque=True)]);d=dict(zip(m.FIELDS,rows[0]))
        self.assertEqual(d["state_code"],"AL");self.assertIsNone(d["survey_event"])
        self.assertEqual(d["additional_event_disposition"],"held_opaque_compound")
        self.assertNotIn("ABC1234/DEF/123/A",rows[0]);self.assertNotIn("event_literal",m.FIELDS)
    def test_cutoff(self):
        with self.assertRaises(Exception):m.project([fixture(authority="CHAP",day="2022-09-30")])
        self.assertEqual(len(m.project([fixture(authority="CHAP")])),1)
        self.assertEqual(len(m.project([fixture(day="2021-10-01")])),1)
    def test_association(self):
        rows=m.project([fixture(ident="011501")]);d=dict(zip(m.FIELDS,rows[0]))
        self.assertEqual(d["qualified_ccn_literal"],"011501");self.assertTrue(d["directory_candidate"])
        self.assertEqual(d["registry_candidate_ordinal"],123)
    def test_ao_certification_held(self):
        d=dict(zip(m.review.FIELDS,fixture(authority="CHAP")));d.update(certification_status="Certified",certification_status_status="qualified")
        with self.assertRaises(Exception):m.project([tuple(d[k] for k in m.review.FIELDS)])
    def test_bad_field_and_duplicate(self):
        d=dict(zip(m.review.FIELDS,fixture()));d["survey_type"]="unqualified free text"
        with self.assertRaises(Exception):m.project([tuple(d[k] for k in m.review.FIELDS)])
        with self.assertRaises(Exception):m.project([fixture(),fixture()])
    def test_pack_roundtrip_and_tamper(self):
        rows=m.project([fixture(2),fixture(4,opaque=True)])
        meta={"source_sha256":"a"*64,"source_observations":3,"held_observations":1}
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"pack";m.write_pack(p,meta,rows,m.summarize(rows,2))
            r=m.verify_pack(p,meta,rows);self.assertEqual(r["eligible_observations"],2)
            self.assertFalse(r["public_promotion"]);self.assertFalse(r["row_artifacts_uploaded"])
            f=p/"shards"/"AL.json";f.write_text(f.read_text()+" ")
            with self.assertRaises(Exception):m.verify_pack(p,meta,rows)
if __name__=="__main__":unittest.main()
