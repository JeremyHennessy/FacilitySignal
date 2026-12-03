import unittest
from scripts import enrich_qcor_hha_current as m

def row(ordinal=2,authority="SA",tag="G0574",day="2021-11-01"):
    d={k:None for k in m.prior.COLS};d.update(source_ordinal=ordinal, survey_authority=authority,
        survey_authority_status="qualified",survey_date=day,survey_date_status="qualified",
        deficiency_tag=tag,deficiency_tag_status="qualified" if tag else "blank")
    return tuple(d[k] for k in m.prior.COLS)

class TestHHAEnrichment(unittest.TestCase):
    def test_header_mapping(self):
        h=[f"unused {i}" for i in range(30)]
        h[7]="Certification Status";h[15]="Cited Regulation, CFR";h[16]="Condition, Standard, or Memo Tag"
        h[17]="Immediate\nJeopardy (IJ)";h[12]="Survey Visit Number"
        self.assertEqual(m.mapping(h),{"reported_tag_level":16,"reported_ij":17,"reported_certification":7,"reported_cfr":15,"reported_visit":12})
        h[18]="Tag Type"
        with self.assertRaises(Exception):m.mapping(h)
    def test_unknown_header_not_guessed(self):
        h=[f"unused {i}" for i in range(30)];h[7]="Certification Status";h[15]="Cited Regulation, CFR";h[16]="Condition, Standard, or Memo Tag"
        h[17]="Something else";self.assertNotIn("reported_ij",m.mapping(h))
    def test_original_row_unchanged_and_actual_levels(self):
        old=row();raw=["Standard","Yes","Certified","484.60(a)",2]
        result=m.extend(old,raw,{k:i for i,k in enumerate(m.ROLES)})
        d=dict(zip(m.COLS,result));self.assertEqual(result[:len(old)],old);self.assertEqual(d["enriched_row_kind"],"nonmemo_tag")
        self.assertEqual(d["reported_ij"],"Yes");self.assertEqual(d["reported_cfr"],"484.60(a)")
        self.assertEqual(d["reported_visit"],"2");self.assertEqual(d["reported_certification"],"Certified")
    def test_hha_ao_pre_2022_not_hospice_cutoff(self):
        old=row(authority="CHAP");raw=["Standard","No","Certified","484.60(a)",2]
        d=dict(zip(m.COLS,m.extend(old,raw,{k:i for i,k in enumerate(m.ROLES)})))
        self.assertEqual(d["disclosure_review_state"],"posted_ao_hha_factual_review_candidate")
        self.assertIsNone(d["reported_certification"]);self.assertEqual(d["reported_certification_status"],"authority_scope_held")
        self.assertIsNone(d["reported_visit"])
    def test_no_false_memo_or_no_deficiency(self):
        self.assertEqual(m.kind("G0000","qualified","Standard","qualified"),"tag_level_conflict")
        self.assertEqual(m.kind("G0000","qualified","Memo","qualified"),"memo")
        self.assertEqual(m.kind(None,"blank",None,"blank"),"no_tag_reported")
        self.assertEqual(m.kind(None,"blank",None,"unresolved_header"),"unresolved_tag_kind")
    def test_unknown_and_narrative_never_retained(self):
        old=row();d=dict(zip(m.COLS,m.extend(old,["unrecognized","patient narrative","other","personal text","free text"],{k:i for i,k in enumerate(m.ROLES)})))
        for role in m.ROLES:self.assertIsNone(d[role]);self.assertEqual(d[role+"_status"],"unqualified_literal")
        self.assertEqual(d["enriched_row_kind"],"unresolved_tag_kind")
    def test_unknown_authority_held(self):
        self.assertEqual(m.disclosure(dict(zip(m.prior.COLS,row(authority="Unknown")))),"held_unqualified_authority_or_date")
if __name__=="__main__":unittest.main()
