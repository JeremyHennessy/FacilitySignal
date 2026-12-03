import unittest
from scripts import qualify_qcor_hospice_association as q

class Lookup:
    def __init__(self):
        self.directory={("hospice","A01501"):"CA",("hospice","A01502"):"NV"}
    def get(self,registry,key):
        if registry=="qies":return {"record":[1,"CA","1"],"directory_candidates":[]} if key=="A01504" else None
        if key=="A01501":return {"record":[3,"CA","12"],"directory_candidates":[["hospice","CA","same_state",None,None,None]]}
        if key=="A01502":return {"record":[4,"CA","12"],"directory_candidates":[]}
        if key=="A01503":return {"record":[5,"NV","12"],"directory_candidates":[]}
        return None

def row(o,ccn,state,kind="documented_same_state",prefix="CA"):
    fields={"source_ordinal":o,"qualified_ccn_literal":ccn,"reported_state":state,
            "ccn_prefix_state":prefix,"ccn_qualification":kind}
    return tuple(fields.get(k) for k in q.enriched.COLS)

class HospiceAssociation(unittest.TestCase):
    def test_pins_and_mapping(self):
        self.assertEqual(q.pinned()["source_observations"],89041)
        self.assertEqual(q.type_code(),"12")
    def test_exact_and_unmatched(self):
        rows=[row(2,"A01501","California"),row(3,"A01502","California"),
              row(4,"A01503","California"),row(5,"A01504","California"),
              row(6,None,"California","pending",None)]
        pairs,s=q.analyze(rows,Lookup(),5,"12")
        self.assertEqual(pairs[0][1:5],("hospice_directory_candidate",("hospice","CA","A01501"),"iqies_hospice_registry_candidate",("iqies",3)))
        self.assertEqual(pairs[1][1],"directory_state_mismatch")
        self.assertEqual(pairs[2][3],"registry_state_mismatch")
        self.assertEqual(pairs[3][3],"qies_namespace_collision")
        self.assertEqual(pairs[4][1],"source_pending")
        self.assertEqual(s["distinct_registry_candidate_ordinals"],2)
        self.assertEqual(s["source_observations"],5)
        self.assertEqual(s["confirmed_facility_associations"],0)
    def test_hold_entire_conflicting_identifier_context(self):
        rows=[row(2,"A01501","California"),row(3,"A01501","Nevada","reported_state_conflict")]
        pairs,s=q.analyze(rows,Lookup(),2,"12")
        self.assertEqual(pairs[0][1],"conflicting_source_state")
        self.assertEqual(pairs[1][1],"source_reported_state_conflict")
        self.assertTrue(all(p[2] is None and p[4] is None for p in pairs))
        self.assertEqual(s["multi_context_source_identifiers"],1)
    def test_disclosure_policy_boundary_and_unknowns(self):
        def d(authority,day,authority_status="qualified",day_status="qualified"):
            return {"survey_authority":authority,"survey_end_date":day,
                    "survey_authority_status":authority_status,"survey_end_date_status":day_status}
        self.assertEqual(q.disclosure_eligibility(d("State Agency","2021-10-01")),"posted_state_agency_factual_review_candidate")
        for authority in ("ACHC","CHAP","TJC"):
            self.assertEqual(q.disclosure_eligibility(d(authority,"2022-09-30")),"held_ao_before_2022_10_01")
            self.assertEqual(q.disclosure_eligibility(d(authority,"2022-10-01")),"posted_ao_factual_review_candidate")
        for x in (d("Other","2024-01-01"),d("ACHC","2024-02-30"),d("CHAP","2024-01-01","unqualified_literal"),
                  d("SA","2024-01-01",day_status="blank"),d("TJC","2026-10-01")):
            self.assertEqual(q.disclosure_eligibility(x),"held_unqualified_authority_or_date")
    def test_reject_ordinal_and_registry_pair_drift(self):
        with self.assertRaises(ValueError):q.analyze([row(3,"A01501","California")],Lookup(),1,"12")
        l=Lookup();l.directory={}
        with self.assertRaises(ValueError):q.analyze([row(2,"A01501","California")],l,1,"12")
