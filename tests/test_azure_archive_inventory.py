import copy,hashlib,json,unittest
from scripts import audit_azure_archive_inventory as audit

class ArchiveInventoryTests(unittest.TestCase):
    def setUp(self): self.ledger=json.loads(audit.LEDGER.read_text())
    def test_counts_and_grain(self):
        t=audit.totals(self.ledger)
        self.assertEqual(t["publisher_releases"],88)
        self.assertEqual(t["source_observations"],118288345)
        self.assertEqual(t["derived_candidate_observations"],28722)
        self.assertEqual(t["payload_files"],294)
        self.assertEqual(t["derived_enrollment_corroboration_rows"],40709)
        self.assertEqual(t["derived_institutional_observations"],101534)
        self.assertEqual(t["repository_data_evidence_files"],73)
        self.assertEqual(t["repository_supplemental_data_files"],13)
        self.assertEqual(t["supplemental_numeric_archives"],41)
        self.assertEqual(t["supplemental_numeric_observations"],107619587)
        self.assertEqual(t["aggregate_evidence_releases"],15)
        self.assertEqual(t["aggregate_source_rows_screened"],81144948)
    def test_osha_refreshed_exact_aggregate_recovery(self):
        proof=json.loads((audit.ROOT/"research/osha_enforcement_refresh_20261201.json").read_text())
        rec=proof["receipt"];pin=next(x for x in self.ledger["receipts"] if x["source_sha256"]==rec["source_sha256"])
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["source_keys_retained"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_nc_no_review_exact_recovery(self):
        proof=json.loads((audit.ROOT/"research/nc_con_no_review_exemptions_archive_20261201.json").read_text())
        rec=proof["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],246)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_property_links"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_echo_exact_recovered_emissions(self):
        proof=json.loads((audit.ROOT/"research/echo_air_emissions_private_archive_20261201.json").read_text())
        rec=proof["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],14073)
        self.assertEqual(rec["summary"]["unit_states"]["unqualified"],27)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_property_links"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_nc_acute_licensure_exact_recovery(self):
        proof=json.loads((audit.ROOT/"research/nc_dhsr_acute_licensure_archive_20261201.json").read_text())
        rec=proof["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],276)
        self.assertEqual(rec["summary"]["capacity_field_observations"],871)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["provider_ccn_equivalence"]=True
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_nc_draft_needs_exact_recovery(self):
        proof=json.loads((audit.ROOT/"research/nc_smfp_2027_recommended_needs_archive_20261201.json").read_text())
        rec=proof["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],96)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["publication_state"]="approved"
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_nei_exact_recovered_native_observations(self):
        proof=json.loads((audit.ROOT/"research/nei_native_healthcare_archive_20261201.json").read_text())
        rec=proof["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],48157)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_property_links"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_cms_public_notice_exact_recovery(self):
        proof=json.loads((audit.ROOT/"research/cms_public_notices_archive_receipt_20261202.json").read_text())
        rec=proof["archive"]["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_property_links"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)
    def test_wa_nursing_identity_exact_recovery(self):
        rec=json.loads((audit.ROOT/"research/wa_dshs_nursing_identity_archive_receipt_20261202.json").read_text())
        rec.pop("verification")
        pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        for field in ("confirmed_provider_links","confirmed_property_links","personal_or_address_fields_retained"):
            bad=copy.deepcopy(rec);bad["summary"][field]=1
            with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)
    def test_qcor_cah_structured_exact_recovery(self):
        rec=json.loads((audit.ROOT/"research/qcor_cah_structured_archive_receipt_20261202.json").read_text())
        rec.pop("verification")
        pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_provider_links"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["historical_reduced_comparison"]["exact_reduced_tuple_multiset_overlap"]=0
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)
    def test_qcor_opo_exact_recovery(self):
        proof=json.loads((audit.ROOT/"research/qcor_opo_archive_receipt_20261202.json").read_text())
        rec=proof["archive"]["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_property_links"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)
    def test_cmp_index_exact_recovery(self):
        proof=json.loads((audit.ROOT/"research/cms_hpt_cmp_notice_index_receipt_20261201.json").read_text())
        rec=proof["archive"]["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["monetary_amounts_retained"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)
    def test_hpt_exact_recovery(self):
        proof=json.loads((audit.ROOT/"research/cms_hpt_enforcement_receipt_20261201.json").read_text())
        rec=proof["archive"]["receipt"];pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],13355)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["canonical_properties_confirmed"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_reject_duplicate_release(self):
        self.ledger["receipts"].append(copy.deepcopy(self.ledger["receipts"][0]))
        with self.assertRaises(Exception): audit.totals(self.ledger)
    def test_reject_derived_as_publisher(self):
        next(x for x in self.ledger["receipts"] if x["kind"]=="derived")["kind"]="publisher"
        with self.assertRaises(Exception): audit.totals(self.ledger)
    def test_reject_byte_count_drift(self):
        self.ledger["receipts"][0]["files"][0]["bytes"]+=1
        with self.assertRaises(Exception): audit.totals(self.ledger)
    def test_read_only(self):
        store=audit.ReadOnlyAzure.__new__(audit.ReadOnlyAzure)
        with self.assertRaises(ValueError): store.create("anything",None,1,"text/plain")
        with self.assertRaises(ValueError): store.delete_probe("anything","etag")

    def test_supplemental_projection_requires_parent_and_not_new_publisher(self):
        parent=next(x for x in self.ledger["receipts"] if x["key"]=="hcris-cmhc-2017-index")
        existing=next((x for x in self.ledger["receipts"] if x["key"]=="hcris-cmhc-2017-numeric"),None)
        if existing:
            self.ledger["receipts"].remove(existing)
            t=self.ledger["totals"];t["source_observations"]-=existing["observations"];t["supplemental_numeric_archives"]-=1;t["supplemental_numeric_observations"]-=existing["observations"];t["payload_files"]-=len(existing["files"]);t["payload_bytes"]-=sum(f["bytes"] for f in existing["files"])
        p=copy.deepcopy(parent);p.update(key="hcris-cmhc-2017-numeric",kind="supplemental_numeric",observations=2,parent_database_sha256=next(f["sha256"] for f in parent["files"] if f["path"]=="projection.sqlite3"))
        self.ledger["receipts"].append(p)
        t=self.ledger["totals"];t["source_observations"]+=2;t["supplemental_numeric_archives"]+=1;t["supplemental_numeric_observations"]+=2;t["payload_files"]+=2;t["payload_bytes"]+=sum(f["bytes"] for f in p["files"])
        self.assertEqual(audit.totals(self.ledger)["publisher_releases"],self.ledger["totals"]["publisher_releases"])
        p["parent_database_sha256"]="f"*64
        with self.assertRaises(ValueError):audit.totals(self.ledger)

    def test_supplements_cannot_inflate_publisher_count(self):
        for kind in ("institutional_fields","evidence_bundle"):
            altered=copy.deepcopy(self.ledger)
            next(x for x in altered["receipts"] if x["kind"]==kind)["kind"]="publisher"
            with self.assertRaises(ValueError):audit.totals(altered)

    def test_evidence_receipt_path_and_manifest_reconciliation(self):
        pin=copy.deepcopy(next(x for x in self.ledger["receipts"] if x["kind"]=="evidence_bundle"))
        manifest=[{"path":"research/old.json","bytes":3,"sha256":"a"*64},{"path":"web/hcris-capacity/hospital.json","bytes":5,"sha256":"b"*64}]
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":"bootstrap-1-1"},"files":{manifest[0]["path"]:manifest[0]}}
        inputs={"base_receipt_sha256":national["receipt_sha256"],"policy_version":1,"tracked_data_files":manifest}
        pin.update(source_sha256=hashlib.sha256(audit.a.encode(inputs)).hexdigest(),tracked_data_file_count=2,supplemental_file_count=1)
        receipt={"status":"COMPLETE","domain":"FACILITYSIGNAL_PRIVATE_SOURCE","format_version":1,"projector_version":1,"key":pin["key"],"source_sha256":pin["source_sha256"],"payload_prefix":audit.src.prefix_for(pin["key"],pin["source_sha256"])+"/files","base_receipt_sha256":pin["base_receipt_sha256"],"base_release":"bootstrap-1-1","files":pin["files"],"total_bytes":sum(f["bytes"] for f in pin["files"]),"sha256_readback":True,"public_promotion":False,"publisher":{"kind":"repository_data_evidence_snapshot","inputs":inputs,"sha256":pin["source_sha256"]},"summary":{"complete_manifest":manifest,"new_publisher_release":False,"tracked_data_file_count":2,"supplemental_file_count":1,"base_file_count":1,"supplemental_paths":[manifest[1]["path"]],"supplemental_data_bytes":5,"tracked_data_bytes":8}}
        audit.source_matches(receipt,pin,national)
        manifest[1]["path"]="web/../secret.json"
        pin["source_sha256"]=hashlib.sha256(audit.a.encode(inputs)).hexdigest()
        receipt.update(source_sha256=pin["source_sha256"],payload_prefix=audit.src.prefix_for(pin["key"],pin["source_sha256"])+"/files")
        with self.assertRaisesRegex(ValueError,"evidence manifest file"):audit.source_matches(receipt,pin,national)

    def test_enrollment_corroboration_receipt_and_lineage(self):
        p=next(x for x in self.ledger["receipts"] if x["kind"]=="enrollment_corroboration")
        r=json.loads((audit.ROOT/"research/pecos_ppef_corroboration_qualification_20261126.json").read_text())["receipt"]
        national={"receipt_sha256":p["base_receipt_sha256"],"receipt":{"database_sha256":p["inputs"]["national_database_sha256"]},"pointer":{"release":r["base_release"]}}
        audit.source_matches(r,p,national)
        bad=copy.deepcopy(r);bad["summary"]["by_family"]["hospital-enrollment"]["exact_all_keys"]+=1
        with self.assertRaises(ValueError):audit.source_matches(bad,p,national)
        altered=copy.deepcopy(self.ledger);next(x for x in altered["receipts"] if x["kind"]=="enrollment_corroboration")["kind"]="publisher"
        with self.assertRaises(ValueError):audit.totals(altered)
        altered=copy.deepcopy(self.ledger);next(x for x in altered["receipts"] if x["kind"]=="enrollment_corroboration")["inputs"]["archives"]["ppef-type2-enrollment"]["database_sha256"]="a"*64
        with self.assertRaises(ValueError):audit.totals(altered)

    def test_geographic_receipt_grains_and_exact_recovery(self):
        for key,name,kind in (("census-hospital-range-geography-candidates","census_hospital_geography_archive_20261130.json","derived"),("fema-nri-county-context","fema_nri_county_archive_20261130.json","publisher")):
            pin=next(x for x in self.ledger["receipts"] if x["key"]==key)
            self.assertEqual(pin["kind"],kind)
            rec=json.loads((audit.ROOT/"research"/name).read_text())["receipt"]
            national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
            audit.source_matches(rec,pin,national)
            bad=copy.deepcopy(rec);bad["summary"]["public_promotion"]=True
            with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)
        altered=copy.deepcopy(self.ledger);next(x for x in altered["receipts"] if x["key"]=="census-hospital-range-geography-candidates")["kind"]="publisher"
        with self.assertRaises(ValueError):audit.totals(altered)

    def test_frs_and_contract_exact_recovery(self):
        for name,count in (("epa_frs_institutional_archive_20261130.json",420),("usaspending_va_contract_archive_20261130.json",4325),("usaspending_hhs_contract_archive_20261130.json",161)):
            proof=json.loads((audit.ROOT/"research"/name).read_text())
            rec=proof["receipt"]
            pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"] and x["source_sha256"]==rec["source_sha256"])
            self.assertEqual(pin["observations"],count)
            self.assertEqual(pin["kind"],"publisher")
            national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
            audit.source_matches(rec,pin,national)
            bad=copy.deepcopy(rec);bad["summary"]["stored_rows"]+=1
            with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_six_new_exact_recoveries(self):
        proofs=json.loads((audit.ROOT/"research/grants_epa_mn_six_recovery_receipts_20261130.json").read_text())["proofs"]
        self.assertEqual(len(proofs),6)
        for proof in proofs:
            rec=proof["receipt"]
            pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"] and x["source_sha256"]==rec["source_sha256"])
            national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
            audit.source_matches(rec,pin,national)
            bad=copy.deepcopy(rec);bad["summary"]["candidate_pair_rows"]+=1
            with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_wui_exact_recovery_and_grain(self):
        proof=json.loads((audit.ROOT/"research/epa_wui_archive_20261130.json").read_text())
        rec=proof["receipt"]
        pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["kind"],"aggregate")
        self.assertEqual(pin["observations"],0)
        self.assertEqual(pin["screened_observations"],3)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["reference_rows"][0]["area_intensity"][2]=0
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_usgs_exact_recovery_and_candidate_scope(self):
        proof=json.loads((audit.ROOT/"research/usgs_hospital_structures_archive_20261130.json").read_text())
        rec=proof["receipt"]
        pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],974)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_property_links"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_icis_air_exact_recovery_and_candidate_scope(self):
        proof=json.loads((audit.ROOT/"research/epa_icis_air_archive_20261130.json").read_text())
        rec=proof["receipt"]
        pin=next(x for x in self.ledger["receipts"] if x["key"]==rec["key"])
        self.assertEqual(pin["observations"],93)
        national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
        audit.source_matches(rec,pin,national)
        bad=copy.deepcopy(rec);bad["summary"]["confirmed_current_compliance"]=1
        with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_shared_edition_and_nc_con_exact_recovery(self):
        proofs=json.loads((audit.ROOT/"research/shared_edition_and_nc_con_recovery_receipts_20261201.json").read_text())["proofs"]
        self.assertEqual(len(proofs),11)
        self.assertEqual(sum(p["archive_created"] for p in proofs),6)
        for proof in proofs:
            rec=proof["receipt"]
            pin=next(p for p in self.ledger["receipts"] if p["key"]==rec["key"] and p["source_sha256"]==rec["source_sha256"])
            national={"receipt_sha256":pin["base_receipt_sha256"],"pointer":{"release":rec["base_release"]}}
            audit.source_matches(rec,pin,national)
            if proof["archive_created"]:
                self.assertEqual(pin["run"],proof["workflow_run"])
                bad=copy.deepcopy(rec);bad["summary"]["public_promotion"]=True
                with self.assertRaises(ValueError):audit.source_matches(bad,pin,national)

    def test_cms_hospital_new_exact_receipt_pins(self):
        proof=json.loads((audit.ROOT/"research/cms_hospital_completeness_register_20261202.json").read_text())
        for key in ("hospital_general_archive","leie_archive"):
            q=proof[key];p=next(x for x in self.ledger["receipts"] if x["key"]==q["key"])
            self.assertEqual(p,{k:q[k] for k in p})
            self.assertTrue(q["exact_receipt_equality"] and q["independent_sqlite_reconciliation"])
        self.assertEqual(len(proof["datasets"]),77)
        self.assertEqual(len({d["id"] for d in proof["datasets"]}),77)
