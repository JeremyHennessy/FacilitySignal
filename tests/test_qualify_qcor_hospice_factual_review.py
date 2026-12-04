import unittest
from scripts import qualify_qcor_hospice_factual_review as q

def row(ordinal,authority,day,kind="documented_same_state",ident="A01501"):
    d={"source_ordinal":ordinal,"reported_state":"California","reported_state_status":"qualified","qualified_ccn_literal":ident,
       "ccn_prefix_state":"CA","ccn_qualification":kind,"survey_authority":authority,"survey_authority_status":"qualified",
       "survey_end_date":day,"survey_end_date_status":"qualified","row_kind":"nonmemo_tag","deficiency_tag":"L1234"}
    return tuple(d.get(k) for k in q.assoc.enriched.COLS)

class FactualReview(unittest.TestCase):
    def test_exact_pin(self):self.assertEqual(q.proof()["source_observations"],89041)
    def test_held_ao_and_exact_eligible_parity(self):
        rows=[row(2,"State Agency","2021-10-01"),row(3,"ACHC","2022-09-30"),row(4,"CHAP","2022-10-01"),
              row(5,"TJC","2026-01-01",kind="reported_state_conflict")]
        pairs=[(2,"hospice_directory_candidate",("hospice","CA","A01501"),"iqies_hospice_registry_candidate",("iqies",3)),
               (3,"hospice_directory_candidate",("hospice","CA","A01501"),"iqies_hospice_registry_candidate",("iqies",3)),
               (4,"no_hospice_directory_candidate",None,"no_iqies_candidate",None),
               (5,"source_reported_state_conflict",None,"source_reported_state_conflict",None)]
        selected,s=q.project(rows,pairs)
        self.assertEqual([x[0] for x in selected],[2,4,5])
        self.assertEqual(s["held_dispositions"],{"held_ao_before_2022_10_01":1})
        self.assertIsNone(dict(zip(q.FIELDS,selected[-1]))["qualified_ccn_literal"])
        self.assertEqual(s["retained_public_rows"],0);self.assertFalse(s["public_promotion"])
        self.assertNotIn("reported_ccn",q.FIELDS)
    def test_invalid_candidate_and_ordinal_fail_closed(self):
        with self.assertRaises(ValueError):q.project([row(2,"State Agency","2024-01-01")],[(2,"hospice_directory_candidate",("hospice","NV","A01501"),"no_iqies_candidate",None)])
        with self.assertRaises(ValueError):q.project([row(2,"State Agency","2024-01-01")],[(3,"no_hospice_directory_candidate",None,"no_iqies_candidate",None)])
