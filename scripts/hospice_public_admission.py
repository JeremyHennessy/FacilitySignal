"""Exact source-use admission for the already posted CMS hospice factual projection.

No general private archive approval. The immutable candidate metadata and source
holds are unchanged; only the separately reviewed 31-field payload may pass.
"""
from collections import Counter
from datetime import date
import re
from scripts import regulatory_blob_delivery as d
from scripts import extend_hospice_private_delivery as private
from scripts import build_qcor_hospice_native_candidate as candidate

ROOT=d.ROOT
RECEIPT_PIN=ROOT/"research/qcor_hospice_private_delivery_receipt_20261204.json"
POLICY_PIN=ROOT/"research/qcor_hospice_public_admission_20261204.json"
RELEASE="14e2b857885204124db5e2d0b0ed3ec11be6dee8f7d0fda284031448d9bf33f9"
RECEIPT="1fe2a2fa9cdf8e1904889a1b45239760cbe1ac096b5b59a0fb28cfab219fbc93"
SOURCE="a553bf377fa9a6fb4ec27c11c822bfe4f65c22ca9a5cec84c2010623c9817ef6"
MANIFEST="2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3"
ROW_DIGEST="7ffc719f8f366910a7dbf0cf98a12962a10ac643b5962e118e39d5eae2d88864"
ARCHIVE={"path":"cms-qcor-hospice.zip","bytes":1308249,"sha256":"a36beff9480661008ba3a6887a39d46963b83e16e3f58b64eb4745baf61f182b"}
FIELDS=("source_ordinal","state_code","reported_state","reported_ccn_status","qualified_ccn_literal",
        "ccn_qualification","survey_authority","survey_type","survey_type_status","survey_end_date",
        "survey_event","survey_event_status","additional_event_disposition","survey_visit","survey_visit_status",
        "certification_status","certification_status_status","deficiency_tag","deficiency_tag_status",
        "tag_level","tag_level_status","immediate_jeopardy","immediate_jeopardy_status","row_kind",
        "cfr_literal","cfr_literal_status","disclosure_eligibility","directory_association_state",
        "directory_candidate","registry_association_state","registry_candidate_ordinal")
FACTS={"reported_state","qualified_ccn_literal","survey_authority","survey_type","survey_end_date",
       "survey_event","survey_visit","certification_status","deficiency_tag","tag_level",
       "immediate_jeopardy","cfr_literal"}
FIELD_POLICY={k:"bounded_cms_published_factual_value" if k in FACTS else "derived_provenance_scope_or_association_state" for k in FIELDS}
AUTHORITIES=["https://qcor.cms.gov/hosp_surveys/Hospice_Survey_Reports","https://qcor.cms.gov/Hospice_2567_Reports",
             "https://www.cms.gov/files/document/qso-25-19-all.pdf",
             "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol5/xhtml/CFR-2025-title42-vol5-part488.html",
             "https://data.cms.gov/about"]
EXCLUDED=["pre_cutoff_ao_rows","provider_names_and_addresses","personal_information","generic_descriptions",
          "survey_narratives","opaque_additional_event_literals","unqualified_conflicting_identifier_literals",
          "correction_plans_and_inferred_corrections","raw_workbook_or_private_archive"]

def validate_pin(pin=None,policy=None):
    p=d.decode(RECEIPT_PIN.read_bytes()) if pin is None else pin
    a=d.decode(POLICY_PIN.read_bytes()) if policy is None else policy
    d.require(p["status"]=="PASS" and p["source_commit"]=="1f3434fb2c44f25913f0af9d709e8d0a7b69b277"
              and p["workflow_run"]==47237095257 and p["archive_job"]==144718986279 and p["readback_job"]==144721604555
              and p["release"]==RELEASE and p["receipt_sha256"]==RECEIPT and p["prior_release"]==private.PRIOR
              and p["packs"]==24 and p["source_observations"]==4391777 and p["shards"]==3642
              and p["payload_files"]==25 and p["payload_bytes"]==63117666
              and p["hospice_source_rows"]==78509 and p["hospice_held_rows"]==10532 and p["hospice_shards"]==54
              and p["hospice_manifest_sha256"]==MANIFEST and p["hospice_source_sha256"]==SOURCE
              and p["hospice_archive"]==ARCHIVE and p["shared_fields_compared"]==15
              and p["archive_artifact"]=={"id":15790395186,"bytes":2327,"sha256":"daaf4ead4ee6c7d5c6d7a13bc3c3aa0a95de78a3102fa24b274a6861cb1a7084"}
              and p["readback_artifact"]=={"id":15790230358,"bytes":695,"sha256":"8803ef6f4cc0d4ae825d52eb92d467b40bffd440d373d74dbb2b4ec6605f7127"}
              and p["prior_archive_artifact"]=={"id":15764409612,"sha256":"4642a18b18225dabec91ef92f67702e1fecb0fb813bdfd00a84a4d915728576c"}
              and all(p[k] is True for k in ("independent_artifact_byte_rehash","independent_receipt_shared_field_parity",
                  "independent_nested_receipt_hash","independent_inventory_reconciliation","independent_prior_zip_map_equality",
                  "prior_twentythree_zip_hashes_unchanged"))
              and p["public_promotion"] is p["live_acceptance"] is False and p["publisher_downloads"]==0
              and p["publication_status"]=="CANDIDATE_NOT_APPROVED","exact independently restored private receipt")
    b=p["independent_restore"]
    d.require(b["status"]=="PASS" and b["public_promotion"] is False
              and all(b[k]==p[k] for k in ("release","receipt_sha256","source_observations","shards","prior_release",
                  "hospice_source_rows","hospice_held_rows","hospice_shards","hospice_manifest_sha256",
                  "hospice_source_sha256","publisher_downloads","publication_status","prior_twentythree_zip_hashes_unchanged"))
              and b["inventory"]=={"files":25,"folder_markers":0,"list_head_etag_relations":{"different":0,"exact":0,"quote_only":25}},
              "independent restore parity")
    d.require(a["format_version"]==1 and a["status"]=="SOURCE_USE_ADMITTED_EXACT_FACTUAL_PROJECTION"
              and a["release"]==RELEASE and a["receipt_sha256"]==RECEIPT
              and a["manifest_sha256"]==MANIFEST and a["source_sha256"]==SOURCE and a["ordered_rows_sha256"]==ROW_DIGEST
              and a["source_observations"]==89041 and a["eligible_observations"]==78509 and a["held_observations"]==10532
              and a["shards"]==54 and a["shard_bytes"]==50397820
              and a["field_policy"]==FIELD_POLICY and tuple(candidate.FIELDS)==FIELDS
              and a["source_authorities"]==AUTHORITIES and a["excluded"]==EXCLUDED
              and a["held_dispositions"]=={"held_ao_before_2022_10_01":10532}
              and a["private_archive_hold_preserved"] is True
              and a["public_promotion"] is a["live_acceptance"] is False,"separate exact factual source-use admission")
    q=private.proof()
    d.require(q["manifest_sha256"]==MANIFEST and q["source_sha256"]==SOURCE
              and q["summary"]["projected_rows_sha256"]==ROW_DIGEST and q["projected_fields"]==list(FIELDS),
              "actual reviewed candidate evidence")
    return p

def validate_index(index,pin):
    d.validate_index(index)
    d.require(set(index["packs"])==set(d.twentyfour_private_specs())
              and index["packs"][d.HOSPICE_NAME]["archive"]==ARCHIVE
              and index["source_observations"]==pin["source_observations"]==4391777
              and index["shards"]==pin["shards"]==3642,"exact admitted release index")
    return index["packs"][d.HOSPICE_NAME]["qualification"]

def review_row(row,prefixes):
    d.require(type(row) is list and len(row)==len(FIELDS),"exact allowed field width")
    x=dict(zip(FIELDS,row));o=candidate.assoc.original
    d.require(type(x["source_ordinal"]) is int and 2<=x["source_ordinal"]<=89042,"source ordinal")
    st=x["state_code"]
    d.require(st in o.STATES and candidate.assoc.reported_state(x)==st,"reported state")
    authority=x["survey_authority"]
    d.require(isinstance(authority,str) and authority.casefold() in o.AUTHORITY,"bounded survey authority")
    day=date.fromisoformat(x["survey_end_date"])
    sa=authority.casefold() in o.STATE_AUTHORITY
    d.require(day.isoformat()==x["survey_end_date"] and date(2021,10,1)<=day<=date(2026,9,30)
              and x["disclosure_eligibility"]==("posted_state_agency_factual_review_candidate" if sa else "posted_ao_factual_review_candidate")
              and (sa or day>=date(2022,10,1)),"source-use date and authority")
    if not sa:
        d.require(x["certification_status"] is None and x["survey_visit"] is None,"SA-only fields held for AO")
    ident=x["qualified_ccn_literal"]
    if ident is not None:
        d.require(x["ccn_qualification"]=="documented_same_state"
                  and candidate.assoc.enriched.provider(ident,x["reported_state"],prefixes)==(ident,st,"documented_same_state"),
                  "only qualified reported identity")
    d.require(type(x["directory_candidate"]) is bool and x["directory_candidate"]==(x["directory_association_state"]=="hospice_directory_candidate")
              and (not x["directory_candidate"] or ident is not None),"exact directory candidate status")
    reg=x["registry_candidate_ordinal"]
    d.require((reg is not None)==(x["registry_association_state"]=="iqies_hospice_registry_candidate")
              and (reg is None or (ident is not None and type(reg) is int and 0<reg<=100335)),"exact registry candidate status")
    checkers={"survey_type":lambda v:o.literal(v,o.SURVEY_TYPES),"survey_event":o.event_id,"survey_visit":o.visit,
              "certification_status":lambda v:o.literal(v,o.CERTIFICATION),"deficiency_tag":o.tag,
              "tag_level":lambda v:o.literal(v,o.LEVEL),"immediate_jeopardy":lambda v:o.literal(v,o.YES_NO),
              "cfr_literal":candidate.assoc.enriched.cfr}
    for k,fn in checkers.items():
        v,s=x[k],x[k+"_status"]
        d.require(s in {"blank","unqualified_literal","qualified","authority_scope_held","bounded_reported_reference"},
                  "closed value status")
        d.require((v is None and s not in {"qualified","bounded_reported_reference"}) or
                  (v is not None and fn(v)==(v,s)),"bounded published fact")
    d.require(x["additional_event_disposition"] in {"prior_qualified","held_opaque_compound","held_opaque_padded_numeric","unqualified_literal","blank"}
              and (x["additional_event_disposition"]=="prior_qualified")== (x["survey_event"] is not None),
              "opaque event literals remain absent")
    d.require(x["row_kind"] in {"memo","no_tag_reported","nonmemo_tag"},"source observation kind")
    for k in ("reported_ccn_status","ccn_qualification","directory_association_state","registry_association_state"):
        d.require(isinstance(x[k],str) and re.fullmatch(r"[a-z0-9_]{1,100}",x[k]) is not None,"bounded derived status")
    return x["disclosure_eligibility"],x["row_kind"]

def qualify_restored(root,index,pin):
    expected=validate_index(index,pin)
    actual=private.qualify_pack(root)
    d.require(actual==expected,"entire restored pack qualification")
    m=d.decode((root/"manifest.json").read_bytes())
    d.require(m["source"]["publication_status"]=="CANDIDATE_NOT_APPROVED" and m["source"]["fields"]==list(FIELDS),
              "immutable original candidate scope retained")
    prefixes=candidate.assoc.enriched.codes();uses=Counter();kinds=Counter();n=0
    for state,p in sorted(m["shards"].items()):
        d.require(p["bytes"]<20_000_000,"browser shard bound")
        part=d.decode((root/"shards"/(state+".json")).read_bytes())
        for row in part["rows"]:
            use,kind=review_row(row,prefixes);uses[use]+=1;kinds[kind]+=1;n+=1
    d.require(n==78509 and dict(uses)==m["summary"]["disclosure_eligibility"]
              and dict(kinds)==m["summary"]["row_kinds"],"full source-use population parity")
    return {"eligible_observations":n,"held_observations":10532,"shards":54,"manifest_sha256":MANIFEST,
            "release":RELEASE,"public_promotion":False}
