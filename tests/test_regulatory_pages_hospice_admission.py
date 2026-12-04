import copy
import unittest
from scripts import hospice_public_admission as a
from scripts import build_regulatory_pages_bundle as bundle
from scripts import regulatory_pages_deployment as pages

class HospicePublicAdmissionTests(unittest.TestCase):
    def test_separate_exact_policy(self):
        p=a.validate_pin()
        self.assertEqual(bundle.edition_pin("hospice"),a.RECEIPT_PIN)
        self.assertEqual(p["release"],a.RELEASE)
        self.assertFalse(p["public_promotion"])
        policy=a.d.decode(a.POLICY_PIN.read_bytes())
        for change in (
            lambda x:x["field_policy"].update(narrative="allowed"),
            lambda x:x["excluded"].remove("pre_cutoff_ao_rows"),
            lambda x:x.update(manifest_sha256="b"*64),
            lambda x:x.update(private_archive_hold_preserved=False),
            lambda x:x.update(status="CANDIDATE_NOT_APPROVED"),
        ):
            bad=copy.deepcopy(policy);change(bad)
            with self.assertRaises(ValueError):a.validate_pin(p,bad)
        for change in (lambda x:x.update(release="b"*64),lambda x:x.update(independent_prior_zip_map_equality=False),
                       lambda x:x["independent_restore"].update(shards=0)):
            bad=copy.deepcopy(p);change(bad)
            with self.assertRaises(ValueError):a.validate_pin(bad,policy)

    def test_live_guard_requires_release_and_receipt(self):
        specs=a.d.twentyfour_private_specs()
        m={"source_observations":4391777,"regulatory_files":3666,
           "release":a.RELEASE,"receipt_sha256":a.RECEIPT,
           "files":[{"path":"web/"+name+"/manifest.json","sha256":spec[0],"bytes":100,"origin":"verified-regulatory-blob"}
                    for name,spec in specs.items()]}
        self.assertEqual(len(pages.live_manifest_pins(m)),24)
        for change in (lambda x:x.update(receipt_sha256="b"*64),lambda x:x.pop("release"),
                       lambda x:x.update(source_observations=1),
                       lambda x:x["files"].append(dict(x["files"][0]))):
            bad=copy.deepcopy(m);change(bad)
            with self.assertRaises(ValueError):pages.live_manifest_pins(bad)
        # Every historical 23-pack selector remains independently available.
        self.assertEqual(bundle.edition_pin("clia"),bundle.CLIA_PIN)

    def fixture(self):
        x={k:None for k in a.FIELDS}
        x.update(source_ordinal=2,state_code="AL",reported_state="AL",reported_ccn_status="qualified",
                 qualified_ccn_literal="011501",ccn_qualification="documented_same_state",
                 survey_authority="SA",survey_end_date="2021-11-01",survey_type_status="blank",
                 survey_event_status="blank",additional_event_disposition="blank",survey_visit_status="blank",
                 certification_status_status="blank",deficiency_tag_status="blank",tag_level_status="blank",
                 immediate_jeopardy_status="blank",cfr_literal_status="blank",row_kind="no_tag_reported",
                 disclosure_eligibility="posted_state_agency_factual_review_candidate",
                 directory_association_state="hospice_directory_candidate",directory_candidate=True,
                 registry_association_state="iqies_hospice_registry_candidate",registry_candidate_ordinal=7)
        return x

    def test_source_scope_and_held_fields(self):
        x=self.fixture();prefixes=a.candidate.assoc.enriched.codes()
        row=lambda v:[v[k] for k in a.FIELDS]
        self.assertEqual(a.review_row(row(x),prefixes),("posted_state_agency_factual_review_candidate","no_tag_reported"))
        ao={**x,"survey_authority":"CHAP","survey_end_date":"2022-10-01",
            "disclosure_eligibility":"posted_ao_factual_review_candidate"}
        a.review_row(row(ao),prefixes)
        for bad in ({**ao,"survey_end_date":"2022-09-30"},{**ao,"survey_visit":"1","survey_visit_status":"qualified"},
                    {**x,"qualified_ccn_literal":"021501"},{**x,"directory_candidate":False},
                    {**x,"cfr_literal":"unqualified text","cfr_literal_status":"bounded_reported_reference"},
                    {**x,"survey_event":"ABC123","survey_event_status":"qualified","additional_event_disposition":"held_opaque_compound"}):
            with self.assertRaises(ValueError):a.review_row(row(bad),prefixes)
        with self.assertRaises(ValueError):a.review_row(row(x)+["unapproved field"],prefixes)
if __name__=="__main__":unittest.main()
