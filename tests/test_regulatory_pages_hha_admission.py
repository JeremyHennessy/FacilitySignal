import copy,unittest
from scripts import hha_public_admission as a
from scripts import build_regulatory_pages_bundle as bundle
from scripts import regulatory_pages_deployment as pages

class HhaPublicAdmissionTests(unittest.TestCase):
    def test_pin_policy_and_previous_release(self):
        p=a.validate_pin();policy=a.d.decode(a.POLICY_PIN.read_bytes())
        self.assertEqual(bundle.edition_pin("hha-factual"),a.RECEIPT_PIN)
        self.assertEqual(bundle.edition_pin("hospice"),a.hospice.RECEIPT_PIN)
        self.assertFalse(p["public_promotion"])
        for mutate in (lambda x:x["field_policy"].update(narrative="allowed"),lambda x:x.update(private_archive_hold_preserved=False),
                       lambda x:x.update(hospice_cutoff_not_applied_to_hha=False),lambda x:x.update(authority_counts={}),
                       lambda x:x["sa_only_fields"].remove("reported_visit"),lambda x:x.update(manifest_sha256="b"*64)):
            bad=copy.deepcopy(policy);mutate(bad)
            with self.assertRaises(ValueError):a.validate_pin(p,bad)
        for mutate in (lambda x:x.update(independent_prior_zip_map_equality=False),lambda x:x.update(release="b"*64)):
            bad=copy.deepcopy(p);mutate(bad)
            with self.assertRaises(ValueError):a.validate_pin(bad,policy)
    def test_live_exact_scope(self):
        specs=a.d.twentyfive_private_specs()
        m={"source_observations":4526547,"regulatory_files":3722,"release":a.RELEASE,"receipt_sha256":a.RECEIPT,
           "files":[{"path":"web/"+k+"/manifest.json","sha256":v[0],"bytes":100,"origin":"verified-regulatory-blob"} for k,v in specs.items()]}
        self.assertEqual(len(pages.live_manifest_pins(m)),25)
        for mutate in (lambda x:x.update(receipt_sha256="b"*64),lambda x:x.update(release=a.hospice.RELEASE),
                       lambda x:x.update(source_observations=1),lambda x:x["files"].pop()):
            bad=copy.deepcopy(m);mutate(bad)
            with self.assertRaises(ValueError):pages.live_manifest_pins(bad)
    def fixture(self):
        x={k:None for k in a.FIELDS}
        x.update(source_ordinal=2,state_code="AL",reported_state="AL",reported_ccn_status="qualified",
                 qualified_ccn_literal="017000",source_context="same_state",survey_authority="SA",survey_type_status="blank",
                 survey_date="2021-11-01",survey_event_status="blank",deficiency_tag_status="blank",
                 reported_tag_level_status="blank",reported_ij_status="blank",reported_certification_status="blank",
                 reported_cfr_status="blank",reported_visit_status="blank",enriched_row_kind="no_tag_reported",
                 disclosure_review_state="posted_sa_factual_review_candidate",directory_association_state="hha_directory_candidate",
                 directory_candidate=True,registry_association_state="iqies_hha_registry_candidate",registry_candidate_ordinal=7)
        return x
    def test_factual_fields_and_hha_ao_period(self):
        x=self.fixture();prefixes=a.candidate.assoc.state_ref.codes()
        row=lambda v:[v[k] for k in a.FIELDS]
        self.assertEqual(a.review_row(row(x),prefixes),("posted_sa_factual_review_candidate","no_tag_reported"))
        ao={**x,"survey_authority":"CHAP","disclosure_review_state":"posted_ao_hha_factual_review_candidate"}
        self.assertEqual(a.review_row(row(ao),prefixes),("posted_ao_hha_factual_review_candidate","no_tag_reported"))
        for bad in ({**ao,"survey_date":"2021-09-30"},{**ao,"reported_visit":"1","reported_visit_status":"qualified"},
                    {**x,"qualified_ccn_literal":"027000"},{**x,"directory_candidate":False},
                    {**x,"reported_cfr":"unqualified text","reported_cfr_status":"bounded_reported_reference"},
                    {**x,"enriched_row_kind":"memo"}):
            with self.assertRaises(ValueError):a.review_row(row(bad),prefixes)
        with self.assertRaises(ValueError):a.review_row(row(x)+["narrative"],prefixes)
    def test_unlinked_identity_stays_unlinked(self):
        x={**self.fixture(),"qualified_ccn_literal":None,"reported_ccn_status":"unqualified_literal",
           "source_context":"unqualified_reported_ccn","directory_association_state":"unqualified_reported_ccn",
           "directory_candidate":False,"registry_association_state":"unqualified_reported_ccn","registry_candidate_ordinal":None}
        p=a.candidate.assoc.state_ref.codes()
        a.review_row([x[k] for k in a.FIELDS],p)
        x["registry_candidate_ordinal"]=7
        with self.assertRaises(ValueError):a.review_row([x[k] for k in a.FIELDS],p)
if __name__=="__main__":unittest.main()
