"""Read-only reconciliation of the pinned FacilitySignal archive inventory.
No writes, deletes, source retrieval, public-pack changes or pointer promotion.
Metadata mode checks completion receipts, sizes, exact list/HEAD inventory and
stable ETags; full mode additionally streams SHA-256 for every pinned payload.
"""
import argparse,hashlib,json,os,re
from pathlib import Path
import azure_national_archive as a
from scripts import azure_verified_extension as ext, azure_source_archive as src
from scripts.recover_azure_extension import validate_receipt,load_pin
from scripts.azure_inventory import verify_inventory
from scripts.archive_qualified_data import DATA_PATH
from build_combined import require

ROOT=Path(__file__).resolve().parents[1]
LEDGER=ROOT/"research/azure_archive_inventory_20261126.json"

class ReadOnlyAzure(src.SourceAzure):
    def blob(self,name):
        if name==ext.EXT_POINTER or "/releases/extension-" in name:
            ext.extension_name(name)
            return self.container.get_blob_client(name)
        return super().blob(name)
    def list(self,prefix):
        if prefix.startswith(src.PREFIX+"/"):
            src.safe(prefix,directory=True)
        elif "/releases/extension-" in prefix:
            ext.extension_name(prefix)
        else:
            a.allowed_name(prefix)
        for p in self.container.list_blobs(name_starts_with=prefix+"/",include=["metadata"]):
            yield {"name":p.name,"bytes":p.size,"etag":str(p.etag),"folder":str((p.metadata or {}).get("hdi_isfolder","")).lower()=="true"}
    def create(self,*args,**kwargs):
        raise ValueError("read-only inventory")
    def delete_probe(self,*args,**kwargs):
        raise ValueError("read-only inventory")

def observation_count(rec):
    s=rec["summary"]
    for field in ("source_observations","organization_observations","organization_role_rows","stored_rows","stored_candidate_rows"):
        if field in s:
            n=s[field]
            require(type(n) is int and n>0,"invalid observation count")
            return n
    raise ValueError("unrecognized source count")

def totals(ledger):
    layers=ledger["layers"]; receipts=ledger["receipts"]
    require(ledger["format_version"]==1 and [x["key"] for x in layers]==["national","extension"],"ledger layer scope")
    require(len({(x["key"],x["source_sha256"]) for x in receipts})==len(receipts),"duplicate source version")
    for x in receipts:
        src.prefix_for(x["key"],x["source_sha256"])
        require(x["kind"] in ("publisher","derived","aggregate","supplemental_numeric","institutional_fields","evidence_bundle","enrollment_corroboration") and (x["key"] in ("pecos-nppes-identity-candidates","census-hospital-range-geography-candidates"))== (x["kind"]=="derived") and (x["key"] in src.SUPPLEMENTAL_NUMERIC_PARENTS)==(x["kind"]=="supplemental_numeric"),"source grain")
        require((x["key"]=="institutional-field-observations")== (x["kind"]=="institutional_fields") and (x["key"]=="repository-data-evidence")== (x["kind"]=="evidence_bundle"),"qualified supplement grain")
        require((x["key"]=="pecos-ppef-enrollment-corroboration")== (x["kind"]=="enrollment_corroboration"),"enrollment evidence grain")
        if x["kind"]=="enrollment_corroboration":
            p=x["inputs"];parents=p["archives"]
            require(p["policy_version"]==1 and p["base_receipt_sha256"]==x["base_receipt_sha256"] and hashlib.sha256(a.encode(p)).hexdigest()==x["source_sha256"],"enrollment identity digest")
            require(set(parents)=={"pecos-nppes-identity-candidates","hha-enrollment-organizations","hospice-enrollment-organizations","ppef-type2-enrollment"},"enrollment input scope")
            for k,v in parents.items():
                prior=[r for r in receipts if r["key"]==k and r["source_sha256"]==v["source_sha256"]]
                require(len(prior)==1 and prior[0]["observations"]==v["observations"] and prior[0]["base_receipt_sha256"]==x["base_receipt_sha256"] and next(f["sha256"] for f in prior[0]["files"] if f["path"]=="projection.sqlite3")==v["database_sha256"],"enrollment parent receipt drift")
            require(x["observations"]==sum(v["observations"] for k,v in parents.items() if k!="ppef-type2-enrollment"),"enrollment evidence count")
        if x["kind"]=="evidence_bundle":require(x["observations"]==0 and type(x["tracked_data_file_count"]) is int and type(x["supplemental_file_count"]) is int and 0<=x["supplemental_file_count"]<=x["tracked_data_file_count"],"evidence bundle counts")
        if x["kind"]=="supplemental_numeric":
            parents=[p for p in receipts if p["key"]==src.SUPPLEMENTAL_NUMERIC_PARENTS[x["key"]] and p["source_sha256"]==x["source_sha256"] and p["kind"]=="publisher"]
            require(len(parents)==1 and x["parent_database_sha256"]==next(f["sha256"] for f in parents[0]["files"] if f["path"]=="projection.sqlite3"),"supplemental parent pin")
            if x["key"] in src.HISTORICAL_NUMERIC_YEARS:
                require(x["years"]==src.HISTORICAL_NUMERIC_YEARS[x["key"]] and "2024" not in x["years"],"historical ledger year scope")
            if x["key"] in src.LARGE_NUMERIC_SCOPES:
                form,start,end=src.LARGE_NUMERIC_SCOPES[x["key"]]
                require(x["ordinal_start"]==start and x["ordinal_end"]==end and x["observations"]<=end-start+1,"large numeric ledger ordinal scope")
        require(len(x["files"])==2 and {f["path"] for f in x["files"]}=={"projection.sqlite3","audit.json"},"receipt payload scope")
        require(type(x["observations"]) is int and (x["observations"]==0 and type(x.get("screened_observations")) is int and x["screened_observations"]>0 if x["kind"]=="aggregate" else x["observations"]==0 if x["kind"]=="evidence_bundle" else x["observations"]>0),"source count")
        for f in x["files"]:
            require(type(f["bytes"]) is int and f["bytes"]>0 and re.fullmatch(r"[a-f0-9]{64}",f["sha256"]),"payload pin")
    result={"publisher_releases":sum(x["source_releases"] for x in layers)+sum(x["kind"]=="publisher" for x in receipts),
            "source_observations":sum(x["observations"] for x in layers)+sum(x["observations"] for x in receipts if x["kind"] in ("publisher","supplemental_numeric")),
            "supplemental_numeric_archives":sum(x["kind"]=="supplemental_numeric" for x in receipts),
            "supplemental_numeric_observations":sum(x["observations"] for x in receipts if x["kind"]=="supplemental_numeric"),
            "derived_candidate_observations":sum(x["observations"] for x in receipts if x["kind"]=="derived"),
            "aggregate_evidence_releases":sum(x["kind"]=="aggregate" for x in receipts),
            "aggregate_source_rows_screened":sum(x["screened_observations"] for x in receipts if x["kind"]=="aggregate"),
            "payload_files":sum(x["files"] for x in layers)+sum(len(x["files"]) for x in receipts),
            "payload_bytes":sum(x["payload_bytes"] for x in layers)+sum(f["bytes"] for x in receipts for f in x["files"])}
    if any(x["kind"]=="institutional_fields" for x in receipts):result["derived_institutional_observations"]=sum(x["observations"] for x in receipts if x["kind"]=="institutional_fields")
    if any(x["kind"]=="evidence_bundle" for x in receipts):
        result["repository_data_evidence_files"]=sum(x["tracked_data_file_count"] for x in receipts if x["kind"]=="evidence_bundle")
        result["repository_supplemental_data_files"]=sum(x["supplemental_file_count"] for x in receipts if x["kind"]=="evidence_bundle")
    if any(x["kind"]=="enrollment_corroboration" for x in receipts):result["derived_enrollment_corroboration_rows"]=sum(x["observations"] for x in receipts if x["kind"]=="enrollment_corroboration")
    require(result==ledger["totals"],"ledger total drift")
    return result

def verify_files(store,prefix,files,full):
    etags={}
    for f in files:
        name=prefix+"/"+f["path"]
        h=store.head(name)
        require(h["bytes"]==f["bytes"],"payload size mismatch")
        etags[name]=a.verify(store,name,f) if full else h["etag"]
    verify_inventory(store,prefix,files,etags)

def source_matches(rec,pin,national):
    require(rec["status"]=="COMPLETE" and rec["domain"]=="FACILITYSIGNAL_PRIVATE_SOURCE" and rec["format_version"]==1 and rec["projector_version"]==1,"source receipt scope")
    require(rec["key"]==pin["key"] and rec["source_sha256"]==pin["source_sha256"] and rec["payload_prefix"]==src.prefix_for(pin["key"],pin["source_sha256"])+"/files","source receipt identity")
    require(rec["base_receipt_sha256"]==pin["base_receipt_sha256"]==national["receipt_sha256"] and rec["base_release"]==national["pointer"]["release"],"source base lineage")
    require(rec["files"]==pin["files"] and rec["total_bytes"]==sum(f["bytes"] for f in pin["files"]),"source payload drift")
    require(rec["sha256_readback"] is True and rec["public_promotion"] is False ,"source count or qualification drift")
    if pin["kind"]=="aggregate":
        require(rec["summary"].get("aggregate_rows")==1 and rec["summary"].get("source_rows_screened")==pin["screened_observations"] and pin["observations"]==0,"aggregate receipt scope")
    elif pin["kind"]=="institutional_fields":
        s=rec["summary"];p=rec["publisher"];prior=json.loads((ROOT/"research/institutional_observations_qualification_20261126.json").read_text())
        require(p["kind"]=="derived_institutional_field_projection" and p["base_database_sha256"]==national["receipt"]["database_sha256"] and p["qualification_sha256"]==a.sha(ROOT/"research/institutional_observations_qualification_20261126.json") and hashlib.sha256(a.encode({k:v for k,v in p.items() if k!="sha256"})).hexdigest()==pin["source_sha256"],"institutional lineage")
        require(s["stored_field_observations"]==pin["observations"]==prior["observations"] and s["source_provider_records"]==prior["source_records"] and s["field_rules"]==prior["field_rules"] and s["membership_and_state_filter_checks"]=="passed" and s["new_publisher_release"] is False,"institutional counts")
        require(s["sources"]=={k:{"providers":v["providers"],"field_observations":v["observations"],"fields":v["fields"]} for k,v in prior["sources"].items()},"institutional source counts")
        require(p["inputs"]=={k:{"source_sha256":v["source_sha256"],"release":v["release"],"directory_sha256":v["public_sha256"]} for k,v in prior["sources"].items()},"institutional input pins")
    elif pin["kind"]=="evidence_bundle":
        s=rec["summary"];p=rec["publisher"];m=s["complete_manifest"]
        require(p["kind"]=="repository_data_evidence_snapshot" and p["inputs"]["base_receipt_sha256"]==national["receipt_sha256"] and p["inputs"]["tracked_data_files"]==m and hashlib.sha256(a.encode(p["inputs"])).hexdigest()==pin["source_sha256"],"evidence bundle lineage")
        require(s["new_publisher_release"] is False and pin["observations"]==0 and len(m)==len({r["path"] for r in m})==s["tracked_data_file_count"]==pin["tracked_data_file_count"],"evidence manifest count")
        for r in m:require(DATA_PATH.fullmatch(r["path"]) and type(r["bytes"]) is int and r["bytes"]>0 and re.fullmatch(r"[a-f0-9]{64}",r["sha256"]),"evidence manifest file")
        changed=[r for r in m if national["files"].get(r["path"])!=r]
        require(len(changed)==s["supplemental_file_count"]==pin["supplemental_file_count"] and s["base_file_count"]+len(changed)==len(m) and s["supplemental_paths"]==[r["path"] for r in changed] and s["supplemental_data_bytes"]==sum(r["bytes"] for r in changed) and s["tracked_data_bytes"]==sum(r["bytes"] for r in m),"evidence supplement coverage")
    elif pin["kind"]=="enrollment_corroboration":
        s=rec["summary"];p=rec["publisher"];inputs=pin["inputs"]
        require(p["kind"]=="derived_enrollment_corroboration" and p["inputs"]==inputs and p["sha256"]==pin["source_sha256"]==hashlib.sha256(a.encode(inputs)).hexdigest() and inputs["national_database_sha256"]==national["receipt"]["database_sha256"] and inputs["base_receipt_sha256"]==national["receipt_sha256"],"enrollment input lineage")
        require(s["stored_enrollment_evidence_rows"]==pin["observations"] and s["new_publisher_release"] is False and s["publisher_downloads"]==s["canonical_merges"]==s["raw_identifiers_in_projection"]==0,"enrollment summary scope")
        states=("exact_all_keys","exact_enrollment_id_conflict","no_exact_enrollment_id","key_shape_review");families=s["by_family"];d=s["dispositions"]
        require(set(families)=={"hospital-enrollment","snf-enrollment","hha-enrollment-organizations","hospice-enrollment-organizations"} and set(d)<=set(states),"enrollment domain")
        require(families["hospital-enrollment"]["rows"]+families["snf-enrollment"]["rows"]==inputs["archives"]["pecos-nppes-identity-candidates"]["observations"] and all(families[k]["rows"]==inputs["archives"][k]["observations"] for k in ("hha-enrollment-organizations","hospice-enrollment-organizations")),"enrollment family count")
        for v in families.values():
            require(all(type(x) is int and x>=0 for x in v.values()) and sum(v.get(k,0) for k in states)==v["rows"],"enrollment disposition count")
            for prefix,target in (("conflict_pac_","exact_enrollment_id_conflict"),("conflict_npi_","exact_enrollment_id_conflict"),("conflict_type_","exact_enrollment_id_conflict"),("alternative_key_","no_exact_enrollment_id"),("all_keys_care_","exact_all_keys"),("all_keys_region_","exact_all_keys"),("all_keys_owner_","exact_all_keys")):
                require(sum(n for k,n in v.items() if k.startswith(prefix))==v.get(target,0),"enrollment subgroup reconciliation")
        require(d=={k:sum(v.get(k,0) for v in families.values()) for k in states if sum(v.get(k,0) for v in families.values())} and sum(d.values())==pin["observations"] and 0<=s["distinct_ppef_ordinals_with_all_key_agreement"]<=d.get("exact_all_keys",0),"enrollment aggregate reconciliation")
    else:
        require(observation_count(rec)==pin["observations"] and "aggregate_rows" not in rec["summary"],"source observation drift")
    require((rec["publisher"].get("kind") in ("derived_identity_candidate_release","derived_census_hospital_range_geography"))== (pin["kind"]=="derived"),"derived/publisher mismatch")
    require((rec["publisher"].get("kind")=="supplemental_numeric_projection")== (pin["kind"]=="supplemental_numeric"),"supplemental source mismatch")
    require((rec["publisher"].get("kind")=="derived_institutional_field_projection")== (pin["kind"]=="institutional_fields") and (rec["publisher"].get("kind")=="repository_data_evidence_snapshot")== (pin["kind"]=="evidence_bundle"),"qualified supplement kind")
    require((rec["publisher"].get("kind")=="derived_enrollment_corroboration")== (pin["kind"]=="enrollment_corroboration"),"enrollment receipt kind")
    if pin["key"] in ("hrsa-grants-program-cohorts","epa-rcra-institutional-history","epa-npdes-institutional-history","mn-boiler-institutional-candidates","mn-elevator-institutional-candidates"):
        proofs=json.loads((ROOT/"research/grants_epa_mn_six_recovery_receipts_20261130.json").read_text())["proofs"]
        hits=[p for p in proofs if p["receipt"]["source_sha256"]==pin["source_sha256"] and p["receipt"]["key"]==pin["key"]]
        require(len(hits)==1,"new cohort exact version")
        proof=hits[0];restored=proof["independent_restore"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and restored["status"]=="PASS" and restored["checksum_files"]==2 and restored["sqlite_integrity"]=="passed" and restored["public_promotion"] is False,"new cohort exact recovery pin")
        require(rec["summary"]["stored_rows"]==pin["observations"] and rec["summary"]["candidate_pair_rows"]==restored["restored_candidate_pairs"] and rec["summary"]["public_promotion"] is False,"new cohort count and scope")
    if pin["key"]=="osha-enforcement-healthcare-aggregate" and pin["run"]==46556788418:
        proof=json.loads((ROOT/"research/osha_enforcement_refresh_20261201.json").read_text())
        z=proof["independent_restore"];s=rec["summary"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and z["status"]=="PASS" and z["checksum_files"]==2 and z["sqlite_integrity"]=="passed" and z["source_rows_screened"]==pin["screened_observations"] and s["site_or_event_rows_retained"]==s["source_keys_retained"]==0 and s["public_promotion"] is False and z["public_promotion"] is False,"OSHA exact refreshed recovery scope")
        require(s["source_rows_screened"]==s["inspection"]["source_rows_screened"]+s["violation"]["source_rows_screened"] and proof["publisher_downloads"]==2,"OSHA source count reconciliation")
    if pin["key"]=="epa-portfolio-manager-wui-2019-aggregate":
        proof=json.loads((ROOT/"research/epa_wui_archive_20261130.json").read_text())
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and proof["status"]=="PASS" and proof["checksum_files"]==2,"WUI exact recovered receipt")
        s=rec["summary"];p=rec["publisher"]
        require(pin["kind"]=="aggregate" and p["kind"]=="epa_portfolio_manager_2019_wui_reference_aggregate" and p["sha256"]==pin["source_sha256"] and p["reporting_year"]==2019 and s["source_rows_screened"]==len(s["reference_rows"])==3 and pin["observations"]==s["site_or_system_rows_retained"]==0 and s["public_promotion"] is False,"WUI aggregate scope")
    if pin["key"]=="usgs-hospital-structure-candidates":
        proof=json.loads((ROOT/"research/usgs_hospital_structures_archive_20261130.json").read_text())
        restored=proof["independent_restore"];s=rec["summary"];p=rec["publisher"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and restored["status"]=="PASS" and restored["checksum_files"]==2 and restored["sqlite_integrity"]=="passed","USGS exact recovery pin")
        require(p["kind"]=="usgs_hospital_structure_candidate_projection" and hashlib.sha256(json.dumps(p["identity"],sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()).hexdigest()==pin["source_sha256"],"USGS source identity")
        require(s["stored_rows"]==restored["restored_rows"]==pin["observations"] and s["candidate_pair_rows"]==restored["restored_candidate_pairs"] and s["source_feature_count"]==sum(s["source_dispositions"].values()) and s["confirmed_property_links"]==s["confirmed_building_links"]==s["confirmed_campus_links"]==s["raw_names_addresses_coordinates_retained"]==0 and p["identity"]["source"]["geometry_requested"] is False and s["public_promotion"] is False and restored["public_promotion"] is False,"USGS candidate scope")
    if pin["key"]=="epa-icis-air-institutional-history":
        proof=json.loads((ROOT/"research/epa_icis_air_archive_20261130.json").read_text())
        restored=proof["independent_restore"];s=rec["summary"];p=rec["publisher"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and restored["status"]=="PASS" and restored["checksum_files"]==2 and restored["sqlite_integrity"]=="passed","ICIS-Air exact recovery pin")
        require(p["kind"]=="epa_icis_air_institutional_historical_projection" and hashlib.sha256(json.dumps(p["identity"],sort_keys=True,separators=(",",":")).encode()).hexdigest()==pin["source_sha256"] and p["raw_source"]["sha256"]==p["identity"]["raw_sha256"],"ICIS-Air source identity")
        require(s["stored_rows"]==restored["restored_program_keys"]==pin["observations"] and s["candidate_pair_rows"]==restored["restored_candidate_pairs"] and s["historical_table_year_count_rows"]==restored["restored_table_year_counts"] and s["confirmed_property_links"]==s["confirmed_current_compliance"]==s["event_identities_retained"]==s["penalties_narratives_retained"]==s["raw_names_addresses_coordinates_retained"]==0 and s["public_promotion"] is False and restored["public_promotion"] is False,"ICIS-Air candidate scope")
    if pin["run"] in (46553858720,46554531727,46554166355) or pin["key"]=="nc-con-2026-decisions":
        proofs=json.loads((ROOT/"research/shared_edition_and_nc_con_recovery_receipts_20261201.json").read_text())["proofs"]
        hits=[p for p in proofs if p["archive_created"] and p["receipt"]["key"]==pin["key"] and p["receipt"]["source_sha256"]==pin["source_sha256"]]
        require(len(hits)==1,"shared edition or NC exact version")
        proof=hits[0];z=proof["independent_restore"];s=rec["summary"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and z["status"]=="PASS" and z["checksum_files"]==2 and z["sqlite_integrity"]=="passed" and s["public_promotion"] is False and z["public_promotion"] is False,"shared edition or NC exact recovery")
        if pin["kind"]=="aggregate":
            require(proof["same_edition_projection_parity"] is True and proof["publisher_downloads"]==1 and proof["raw_source_sha256"]==pin["source_sha256"] and z["restored_aggregate_rows"]==1 and z["source_rows_screened"]==pin["screened_observations"] and (s["site_or_equipment_rows_retained"]==s["source_identifiers_retained"]==0 if pin["key"].startswith("mn-") else s["site_or_system_rows_retained"]==0),"shared edition aggregate scope")
        else:
            require(pin["key"]=="nc-con-2026-decisions" and pin["kind"]=="publisher" and z["restored_decision_rows"]==s["stored_rows"]==pin["observations"] and z["restored_description_mentions"]==s["description_mention_rows"] and s["confirmed_current_projects"]==s["confirmed_facility_links"]==s["confirmed_installed_units"]==s["raw_facility_names_descriptions_contacts_addresses_retained"]==0 and sum(s["reported_decisions"].values())==s["stored_rows"] and sum(s["description_mention_counts"].values())==s["description_mention_rows"],"NC CON decision scope")
    if pin["key"]=="nc-con-2026-no-review-exemptions":
        proof=json.loads((ROOT/"research/nc_con_no_review_exemptions_archive_20261201.json").read_text())
        z=proof["independent_restore"];s=rec["summary"];p=rec["publisher"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and z["status"]=="PASS" and z["checksum_files"]==2 and z["sqlite_integrity"]=="passed","NC response exact recovered receipt")
        require(pin["kind"]=="publisher" and p["kind"]=="nc_con_no_review_exemptions_2026_jan_oct_projection" and p["sha256"]==pin["source_sha256"] and s["stored_rows"]==z["restored_response_rows"]==pin["observations"] and s["description_mention_rows"]==z["restored_description_mentions"]==sum(s["description_mention_counts"].values()),"NC response native source count")
        require(sum(s["reported_requests"].values())==sum(s["reported_approved"].values())==sum(s["response_rows_by_month"].values())==sum(s["fid_value_states"].values())==s["stored_rows"] and s["confirmed_current_project_status"]==s["confirmed_installed_units"]==s["confirmed_property_links"]==s["raw_names_descriptions_contacts_addresses_asset_serials_retained"]==0 and s["public_promotion"] is False and z["public_promotion"] is False,"NC response scope")
    if pin["key"]=="epa-echo-air-emissions-institutional-history":
        proof=json.loads((ROOT/"research/echo_air_emissions_private_archive_20261201.json").read_text())
        z=proof["independent_restore"];s=rec["summary"];p=rec["publisher"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and z["status"]=="PASS" and z["checksum_files"]==2 and z["sqlite_integrity"]=="passed","ECHO exact recovered receipt")
        require(pin["kind"]=="publisher" and p["kind"]=="epa_echo_air_emissions_institutional_history" and p["sha256"]==pin["source_sha256"] and s["stored_rows"]==z["restored_rows"]==pin["observations"],"ECHO native source count")
        require(sum(s["dispositions"].values())==s["source_rows_screened"] and s["dispositions"]["retained"]==s["stored_rows"] and sum(s["program_counts"].values())==sum(s["numeric_states"].values())==sum(s["year_states"].values())==sum(s["unit_states"].values())==s["stored_rows"] and 0<s["distinct_matched_registry_keys"]<=s["parent_registry_keys"] and s["confirmed_property_links"]==s["confirmed_risk_or_exposure"]==0 and s["public_promotion"] is False and z["public_promotion"] is False,"ECHO candidate scope")
    if pin["key"]=="nc-dhsr-acute-licensure-institutional":
        proof=json.loads((ROOT/"research/nc_dhsr_acute_licensure_archive_20261201.json").read_text())
        z=proof["independent_restore"];s=rec["summary"];p=rec["publisher"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and z["status"]=="PASS" and z["checksum_files"]==2 and z["sqlite_integrity"]=="passed","NC acute exact recovery pin")
        require(pin["kind"]=="publisher" and p["kind"]=="nc_dhsr_acute_licensure_exact_edition_pair" and p["sha256"]==pin["source_sha256"] and hashlib.sha256(a.encode(p["identity"])).hexdigest()==pin["source_sha256"],"NC acute publisher edition")
        require(s["stored_rows"]==z["restored_observations"]==pin["observations"]==sum(s["stored_rows_by_source"].values())==sum(s["provider_number_states"].values()) and s["source_record_rows"]==sum(sum(v.values()) for v in s["source_row_dispositions"].values()) and all(s["stored_rows_by_source"][k]==v["retained"] for k,v in s["source_row_dispositions"].items()),"NC acute native row reconciliation")
        require(s["capacity_field_observations"]==z["restored_capacity_fields"]==sum(s["capacity_field_counts"].values()) and s["confirmed_site_or_parcel_links"]==s["contact_or_person_fields_retained"]==0 and all(s[k] is False for k in ("facility_address_retained","raw_source_retained","facility_name_retained","provider_ccn_equivalence","fid_equivalence","capacity_unit_qualification","public_promotion")) and z["public_promotion"] is False,"NC acute projection limits")
    if pin["key"]=="nc-smfp-2027-recommended-needs":
        proof=json.loads((ROOT/"research/nc_smfp_2027_recommended_needs_archive_20261201.json").read_text())
        z=proof["independent_restore"];s=rec["summary"];p=rec["publisher"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and z["status"]=="PASS" and z["checksum_files"]==2 and z["sqlite_integrity"]=="passed","NC planning exact recovery pin")
        require(pin["kind"]=="publisher" and p["kind"]=="nc_smfp_draft_recommended_needs_exact_edition" and p["sha256"]==p["identity"]["source_sha256"]==pin["source_sha256"],"NC planning publisher edition")
        require(s["stored_rows"]==z["restored_observations"]==pin["observations"]==96 and s["area_recommendation_rows"]==z["area_rows"]==34 and s["facility_recommendation_rows"]==z["facility_rows"]==62 and sum(s["area_recommendations_by_type"].values())==34 and s["recommended_dialysis_stations"]==433,"NC planning separate native grains")
        require(s["publication_state"]=="draft_recommended_not_governor_approved" and s["planning_year"]==2027 and s["confirmed_facility_links"]==s["confirmed_property_links"]==s["individual_contact_fields_retained"]==0 and all(s[k] is False for k in ("raw_pdf_retained","facility_name_retained","public_promotion")) and z["public_promotion"] is False,"NC planning scope")
    if pin["key"]=="epa-nei-2023-native-healthcare":
        proof=json.loads((ROOT/"research/nei_native_healthcare_archive_20261201.json").read_text())
        z=proof["independent_restore"];s=rec["summary"];p=rec["publisher"]
        require(rec==proof["receipt"] and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"] and z["status"]=="PASS" and z["checksum_files"]==2 and z["sqlite_integrity"]=="passed","NEI exact recovered receipt")
        require(pin["kind"]=="publisher" and p["kind"]=="epa_nei_2023_native_healthcare_projection" and p["sha256"]==pin["source_sha256"] and hashlib.sha256(json.dumps(p["identity"],sort_keys=True,separators=(",",":")).encode()).hexdigest()==pin["source_sha256"],"NEI exact native edition")
        require(s["stored_rows"]==z["restored_rows"]==pin["observations"]==s["dispositions"]["retained"]==sum(s["retained_sector_counts"].values())==sum(s["native_unit_counts"].values())==sum(s["numeric_states"].values())==sum(s["period_states"].values()) and sum(s["dispositions"].values())==s["source_rows_screened"],"NEI native counts")
        require(set(s["retained_sector_counts"])<={"621","622","623"} and set(s["native_unit_counts"])<={"LB","TON"} and 0<s["distinct_native_eis_literals"]<=s["stored_rows"] and s["confirmed_facility_links"]==s["confirmed_property_links"]==s["confirmed_risk_or_exposure"]==0 and s["public_promotion"] is False and z["public_promotion"] is False,"NEI native scope")
    # Exact source-specific receipt pins preserve independently recovered evidence.
    exact={"census-hospital-range-geography-candidates":"census_hospital_geography_archive_20261130.json",
           "fema-nri-county-context":"fema_nri_county_archive_20261130.json"}
    if pin["key"] in exact:
        proof=json.loads((ROOT/"research"/exact[pin["key"]]).read_text())
        require(rec==proof["receipt"] and proof["independent_restore"]["status"]=="PASS" and
                proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"],"new geographic archive exact recovery pin")
        p=rec["publisher"];s=rec["summary"]
        require(hashlib.sha256(json.dumps(p["identity"],sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()==pin["source_sha256"],"geographic publisher identity")
        if pin["key"]=="census-hospital-range-geography-candidates":
            require(p["kind"]=="derived_census_hospital_range_geography" and
                    s["range_geography_candidates"]+s["unresolved_provider_rows"]==s["stored_candidate_rows"]==pin["observations"] and
                    s["qualified_building_links"]==s["canonical_property_links"]==0 and
                    s["precise_coordinates_retained"] is False and s["street_addresses_retained"] is False,
                    "geographic candidate limits")
        else:
            require(p["kind"]=="fema_nri_county_selected_attributes" and
                    s["stored_rows"]==p["independent_count"]==s["county_fips_count"]==pin["observations"] and
                    s["facility_links"]==0 and s["geometry_retained"] is False,"county context limits")
    institutional_contracts={
        "4032a0df5e24104f17c753cea1deaadd3088c6de93b92de669712551544e780e":"epa_frs_institutional_archive_20261130.json",
        "1521409bf1ee008241b458571cc1f5ad6215811136dda5f32d7a5139d684baa9":"usaspending_va_contract_archive_20261130.json",
        "3dc61afe270d55bd9a7a24c56c82f0aec9c35b6d6fee8f26e69cbc2aa1cf67b5":"usaspending_hhs_contract_archive_20261130.json"}
    if pin["key"] in ("epa-frs-institutional-corroboration","usaspending-federal-contract-awards"):
        require(pin["source_sha256"] in institutional_contracts,"unqualified institutional/contract receipt")
        proof=json.loads((ROOT/"research"/institutional_contracts[pin["source_sha256"]]).read_text())
        require(rec==proof["receipt"] and proof["independent_restore"]["status"]=="PASS" and proof["workflow_run"]==pin["run"] and proof["workflow_job"]==pin["job"],"institutional/contract exact recovery pin")
        p=rec["publisher"];s=rec["summary"];restored=proof["independent_restore"]
        require(hashlib.sha256(json.dumps(p["identity"],sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()==pin["source_sha256"] and s["public_promotion"] is False and restored["public_promotion"] is False,"institutional/contract publisher identity")
        if pin["key"]=="epa-frs-institutional-corroboration":
            require(p["kind"]=="epa_frs_selected_registry_projection" and s["stored_rows"]==restored["restored_registry_rows"]==pin["observations"] and s["candidate_pair_rows"]==restored["restored_candidate_pairs"]==s["one_to_one_candidate_pairs"]+s["ambiguous_candidate_pairs"] and s["confirmed_current_compliance"]==s["confirmed_property_links"]==s["retained_names_addresses_contacts_coordinates"]==s["retained_program_identifiers"]==0,"FRS candidate scope")
        else:
            require(p["kind"]=="usaspending_new_contract_award_cohort" and s["stored_rows"]==p["independent_award_count"]==restored["restored_awards"]==pin["observations"] and sum(s["base_date_counts"].values())==s["stored_rows"] and s["confirmed_active_opportunities"]==s["confirmed_facility_relationships"]==s["recipient_identifiers_retained"]==0,"contract cohort scope")
    if pin["key"]=="cms-hpt-enforcement-july-2026":
        proof=json.loads((ROOT/"research/cms_hpt_enforcement_receipt_20261201.json").read_text())
        z=proof["independent_readback"];arch=proof["archive"];s=rec["summary"]
        require(rec==arch["receipt"]==z["receipt"] and proof["run"]==pin["run"] and proof["archive_job"]==pin["job"] and z["status"]==arch["status"]=="PASS" and z["independent_sqlite_reconciliation"] is True and z["publisher_downloads"]==0 and arch["publisher_downloads"]==1,"HPT exact recovered receipt")
        require(s["source_observations"]==s["stored_rows"]==pin["observations"]==sum(s["action_categories"].values())==sum(s["action_date_states"].values())==sum(s["directory_association_rows"].values()) and s["canonical_properties_confirmed"]==0 and s["public_promotion"] is False,"HPT source grain and candidate scope")
    if pin["key"]=="cms-hpt-cmp-notice-index":
        proof=json.loads((ROOT/"research/cms_hpt_cmp_notice_index_receipt_20261201.json").read_text())
        z=proof["independent_readback"];arch=proof["archive"];s=rec["summary"]
        require(rec==arch["receipt"]==z["receipt"] and proof["run"]==pin["run"] and proof["archive_job"]==pin["job"] and z["status"]==arch["status"]=="PASS" and z["independent_sqlite_reconciliation"] is True and z["publisher_downloads"]==0 and arch["publisher_downloads"]==1,"CMP exact recovered receipt")
        require(s["source_observations"]==s["stored_rows"]==s["notice_index_rows"]==pin["observations"]==28 and s["action_date_mentions"]==29 and s["pdf_path_qualified_references"]==27 and s["unresolved_document_references"]==2 and s["pdfs_retrieved"]==s["monetary_amounts_retained"]==s["confirmed_property_links"]==0 and s["public_promotion"] is False,"CMP separate historical index grain")
    if pin["key"]=="cms-public-certification-notices":
        proof=json.loads((ROOT/"research/cms_public_notices_archive_receipt_20261202.json").read_text())
        z=proof["independent_readback"];arch=proof["archive"];s=rec["summary"]
        require(rec==arch["receipt"]==z["receipt"] and proof["run"]==pin["run"] and proof["archive_job"]==pin["job"] and z["status"]==arch["status"]=="PASS" and z["independent_sqlite_reconciliation"] is True and z["publisher_downloads"]==0 and arch["publisher_downloads"]==1,"CMS legal notice exact receipt")
        require(s["source_observations"]==s["stored_rows"]==pin["observations"]==382 and sum(s["action_counts"].values())+s["unresolved_action_rows"]==382 and s["unresolved_action_rows"]==1 and s["unresolved_identifier_rows"]==2 and s["missing_reported_state_rows"]==1 and s["provider_names_retained"]==s["document_downloads"]==s["confirmed_property_links"]==0 and s["public_promotion"] is False,"CMS notice grain and privacy")
    if pin["key"]=="wa-dshs-nursing-institutional-identity":
        proof=json.loads((ROOT/"research/wa_dshs_nursing_identity_archive_receipt_20261202.json").read_text())
        v=proof.pop("verification");s=rec["summary"]
        require(rec==proof and pin["run"]==v["run"] and pin["job"]==v["archive_job"] and v["independent_sqlite_reconciliation"] is True and v["publisher_projection_retrievals_archive"]==1 and v["publisher_projection_retrievals_readback"]==0,"WA nursing exact independent recovery")
        require(pin["kind"]=="publisher" and s["stored_rows"]==s["unique_state_license_literals"]==pin["observations"]==198 and s["counts"]=={"IM_rows":3,"NF_rows":195,"missing":2,"other_format":4,"other_provider_type":3,"rows":198,"single_directory_candidate":189} and s["federal_states"]=={"null":2,"other_format_omitted":7,"six_digit_literal":189},"WA nursing observation grain")
        require(s["null_report_markers"]==198 and s["confirmed_provider_links"]==s["confirmed_property_links"]==s["personal_or_address_fields_retained"]==0 and s["public_promotion"] is False and rec["publisher"]["raw_source_retained"] is False and rec["reuse_review"]=="pending","WA nursing association and privacy limits")
    if pin["key"]=="cms-qcor-cah-structured-fields":
        proof=json.loads((ROOT/"research/qcor_cah_structured_archive_receipt_20261202.json").read_text())
        v=proof.pop("verification");s=rec["summary"];h=s["historical_reduced_comparison"]
        require(rec==proof and pin["run"]==v["run"] and pin["job"]==v["archive_job"] and v["independent_sqlite_reconciliation"] is True and v["publisher_downloads_archive"]==1 and v["publisher_downloads_readback"]==0,"CAH exact independent recovery")
        require(pin["kind"]=="publisher" and s["source_observations"]==s["stored_rows"]==pin["observations"]==56226 and s["distinct_provider_keys"]==1407 and s["source_scoped_event_keys"]==10718 and s["row_kinds"]=={"memo":10667,"nonmemo_tag":45559},"CAH structured observation grain")
        require(h["exact_reduced_tuple_multiset_overlap"]==h["same_ordinal_reduced_tuple_matches"]==h["prior_observations"]==h["new_observations"]==56226 and h["prior_only_tuple_occurrences"]==h["new_only_tuple_occurrences"]==0 and h["same_raw_workbook"] is False and h["same_reduced_ordinal_population"] is True,"CAH exact historical overlap")
        require(s["association_states"]=={"no_ccn_candidate":2205,"one_exact_ccn_state_candidate":54021} and s["distinct_exact_directory_candidates"]==1326 and s["confirmed_provider_links"]==s["confirmed_property_links"]==s["names_addresses_narratives_retained"]==0 and s["correction_fields_present"] is False and s["public_promotion"] is False and rec["publisher"]["source_workbook_retained"] is False and rec["reuse_review"]=="pending","CAH association and privacy limits")
    if pin["key"]=="cms-qcor-opo-2567":
        proof=json.loads((ROOT/"research/qcor_opo_archive_receipt_20261202.json").read_text())
        z=proof["independent_readback"];arch=proof["archive"];s=rec["summary"]
        require(rec==arch["receipt"]==z["receipt"] and proof["workflow_run"]==pin["run"] and proof["archive_job"]==pin["job"] and z["status"]==arch["status"]=="PASS" and z["independent_sqlite_reconciliation"] is True and z["publisher_downloads"]==0 and arch["publisher_downloads"]==1,"OPO exact recovered receipt")
        require(s["source_observations"]==s["stored_rows"]==pin["observations"]==917 and s["distinct_provider_keys"]==58 and s["distinct_survey_event_keys"]==263 and s["row_kinds"]=={"memo":342,"nonmemo_tag":575} and s["state_status_counts"]=={"qualified_postal_code":917} and s["confirmed_property_links"]==s["names_addresses_narratives_retained"]==0 and s["public_promotion"] is False,"OPO source grain and privacy")
    if pin["kind"]=="supplemental_numeric":
        s=rec["summary"];require(s["source_index_key"]==src.SUPPLEMENTAL_NUMERIC_PARENTS[pin["key"]] and s["source_index_publisher_sha256"]==pin["source_sha256"] and s["source_index_sha256"]==pin["parent_database_sha256"] and s["supplemental_numeric_rows"]==pin["observations"] and s["new_publisher_release"] is False and s["alpha_values_retained"]==0,"supplemental lineage")
        if pin["key"] in src.HISTORICAL_NUMERIC_YEARS:
            require(sorted(s["annual_partitions"])==pin["years"]==src.HISTORICAL_NUMERIC_YEARS[pin["key"]] and s["input_numeric_rows"]==sum(s[k] for k in ("stored_rows","unresolved_parent_rows","coordinate_review_rows","numeric_syntax_review_rows")),"historical receipt scope")
        if pin["key"] in src.LARGE_NUMERIC_SCOPES:
            form,start,end=src.LARGE_NUMERIC_SCOPES[pin["key"]]
            require(s["ordinal_start"]==pin["ordinal_start"]==start and s["ordinal_end"]==pin["ordinal_end"]==end and s["source_year"]=="2024" and s["whole_member_rows"]==src.LARGE_NUMERIC_ROWS[form] and s["whole_member_reconciled"] is True and s["input_numeric_rows"]==end-start+1 and s["stored_rows"]+s["unresolved_parent_rows"]+s["coordinate_review_rows"]+s["numeric_syntax_review_rows"]==s["input_numeric_rows"],"large numeric receipt scope")

def verify_archive(store,ledger,full=False):
    result=totals(ledger)
    national=ext.national_manifest(store)
    pointer,psha,phead=ext.read_small(store,ext.EXT_POINTER)
    require(pointer["format_version"]==1 and pointer["domain"]==ext.EXT_DOMAIN and pointer["release"]==ledger["layers"][1]["release"] and pointer["base_receipt_sha256"]==national["receipt_sha256"],"extension pointer mismatch")
    expected=ext.archive.PREFIX+"/releases/"+pointer["release"]+"/complete.json"
    require(pointer["receipt"]==expected,"extension receipt path")
    er,_,_=ext.read_small(store,expected,pointer["receipt_sha256"])
    validate_receipt(er,national,load_pin())
    for pin,rec in zip(ledger["layers"],(national["receipt"],er)):
        require(rec["release"]==pin["release"] and rec["source_records"]==pin["observations"] and rec["file_count"]==pin["files"] and rec["total_bytes"]==pin["payload_bytes"],"layer receipt drift")
        verify_files(store,rec["payload_prefix"],rec["files"],full)
    for pin in ledger["receipts"]:
        name=src.prefix_for(pin["key"],pin["source_sha256"])+"/complete.json"
        rec,digest,head=ext.read_small(store,name)
        source_matches(rec,pin,national)
        verify_files(store,rec["payload_prefix"],rec["files"],full or pin["kind"] in ("institutional_fields","evidence_bundle","enrollment_corroboration"))
        require(ext.read_small(store,name,digest)[2]==head,"source receipt changed")
    ext.unchanged(store,national)
    require(ext.read_small(store,ext.EXT_POINTER,psha)[2]==phead,"extension pointer changed")
    return {"status":"PASS","scope":"pinned completed archive only","totals":result,"mode":"full_sha256" if full else "metadata_inventory","payload_sha256_recomputed":full,"national_and_extension_pointers_unchanged":True,"writes":0,"public_promotion":False}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);p.add_argument("--full",action="store_true");args=p.parse_args()
    require(not args.receipt.exists(),"receipt exists");a.run_key(os.environ)
    store=ReadOnlyAzure(os.environ)
    try:result=verify_archive(store,json.loads(LEDGER.read_text()),args.full)
    finally:store.close()
    with args.receipt.open("xb") as out:out.write(a.encode(result))
    print("FACILITYSIGNAL_CONSOLIDATED_ARCHIVE_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
if __name__=="__main__":main()
