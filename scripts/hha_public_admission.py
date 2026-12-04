"""Separate source-use admission for exact posted HHA structured facts only."""
from collections import Counter
import re
from scripts import regulatory_blob_delivery as d
from scripts import extend_hha_private_delivery as private
from scripts import build_qcor_hha_native_candidate as candidate
from scripts import hospice_public_admission as hospice

ROOT=d.ROOT
RECEIPT_PIN=ROOT/"research/qcor_hha_private_delivery_receipt_20261204.json"
POLICY_PIN=ROOT/"research/qcor_hha_public_admission_20261204.json"
RELEASE="9a6439a7fbe4286082c9e91a79c74a182f782d7277659b9434da48b218200e2c"
RECEIPT="9fbde702fbd4a42f311eaccc30b02e82b8e652cba50f7e45ed81f43c2ed4ad73"
SOURCE="6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56"
MANIFEST="5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243"
ROW_DIGEST="d0e6b615d9e9183f166d95d34730460454ae78192483cd3e04e58aeb1088fbfa"
ARCHIVE={"path":"cms-qcor-hha-factual.zip","bytes":2224478,"sha256":"2947169744e4a3473ba3bf65fd9943f33e6452e529308bfdbccd82fbd2c42154"}
FIELDS=("source_ordinal","state_code","reported_state","reported_ccn_status","qualified_ccn_literal","source_context","survey_authority","survey_type","survey_type_status","survey_date","survey_event","survey_event_status","deficiency_tag","deficiency_tag_status","reported_tag_level","reported_tag_level_status","reported_ij","reported_ij_status","reported_certification","reported_certification_status","reported_cfr","reported_cfr_status","reported_visit","reported_visit_status","enriched_row_kind","disclosure_review_state","directory_association_state","directory_candidate","registry_association_state","registry_candidate_ordinal")
FACTS=set(["reported_state","qualified_ccn_literal","survey_authority","survey_type","survey_date","survey_event","deficiency_tag","reported_tag_level","reported_ij","reported_certification","reported_cfr","reported_visit"])
FIELD_POLICY={k:"bounded_cms_published_factual_value" if k in FACTS else "derived_provenance_scope_or_association_state" for k in FIELDS}
AUTHORITIES=["https://qcor.cms.gov/HHA_2567_Reports","https://www.cms.gov/files/document/qso-25-19-all.pdf","https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol2/xhtml/CFR-2025-title42-vol2-part401-subpartB.html","https://www.govinfo.gov/content/pkg/CFR-2024-title42-vol5/xhtml/CFR-2024-title42-vol5-sec488-7.html"]
EXCLUDED=["provider_names_and_addresses","individual_patient_practitioner_or_other_person_information","generic_descriptions","survey_narratives","unqualified_conflicting_identifier_literals","unresolved_original_field_literals","correction_plans_and_inferred_corrections","raw_workbook_or_private_archive"]
USES={"posted_ao_hha_factual_review_candidate":74969,"posted_sa_factual_review_candidate":59801}
KINDS={"memo":21740,"no_tag_reported":7880,"nonmemo_tag":86386,"unresolved_tag_kind":18764}
CONTEXTS={"same_state","reported_state_prefix_conflict","unqualified_ccn_shape_or_prefix","unqualified_reported_ccn"}
DIRECTORY={"hha_directory_candidate","no_hha_directory_candidate","reported_state_prefix_conflict","unqualified_ccn_shape_or_prefix","unqualified_reported_ccn"}
REGISTRY={"iqies_hha_registry_candidate","no_iqies_candidate","registry_type_mismatch","reported_state_prefix_conflict","unqualified_ccn_shape_or_prefix","unqualified_reported_ccn"}

def validate_pin(pin=None,policy=None):
    p=d.decode(RECEIPT_PIN.read_bytes()) if pin is None else pin
    a=d.decode(POLICY_PIN.read_bytes()) if policy is None else policy
    d.require(p["status"]=="BLOB_DELIVERY_VERIFIED_PRIVATE_ONLY" and p["source_commit"]=="2d9b448837c81406563bf94743fcdb3fa35ba4bd"
              and p["workflow_run"]==47299086847 and p["all_jobs_pass"] is True
              and p["jobs"]=={"qualify":144925811787,"archive":144925940726,"readback":144929429642}
              and p["release"]==RELEASE and p["receipt_sha256"]==RECEIPT and p["prior_release"]==hospice.RELEASE
              and p["packs"]==25 and p["source_observations"]==4526547 and p["shards"]==3697
              and p["payload_files"]==26 and p["payload_bytes"]==65349806 and p["hha_source_rows"]==134770
              and p["hha_shards"]==55 and p["projected_fields"]==30
              and p["hha_manifest_sha256"]==MANIFEST and p["hha_source_sha256"]==SOURCE and p["projected_rows_sha256"]==ROW_DIGEST
              and p["hha_archive"]==ARCHIVE and p["shared_fields_compared"]==14
              and p["archive_artifact"]=={"id":15822653688,"bytes":2355,"sha256":"da3b67c058091680d8fab019a7c11245e3faf01c7613de386fea42d4566244f7"}
              and p["readback_artifact"]=={"id":15823632773,"bytes":672,"sha256":"f5362fd123ba48f06dbde855cbb7166d50274799aa0a3e10d6c099e4cbf1796d"}
              and p["prior_archive_artifact"]=={"id":15790395186,"bytes":2327,"sha256":"daaf4ead4ee6c7d5c6d7a13bc3c3aa0a95de78a3102fa24b274a6861cb1a7084"}
              and all(p[k] is True for k in ("independent_artifact_byte_rehash","independent_receipt_shared_field_parity",
                  "independent_nested_receipt_hash","independent_prior_zip_map_equality","prior_twentyfour_zip_hashes_unchanged",
                  "independent_payload_inventory_reconciliation"))
              and p["readback_inventory"]=={"files":26,"folder_markers":0,"list_head_etag_relations":{"different":0,"exact":0,"quote_only":26}}
              and p["publication_status"]=="CANDIDATE_NOT_APPROVED" and p["publisher_downloads"]==0
              and p["public_promotion"] is p["live_acceptance"] is False,"exact independent HHA private delivery")
    d.require(a["format_version"]==1 and a["status"]=="SOURCE_USE_ADMITTED_EXACT_FACTUAL_PROJECTION"
              and a["release"]==RELEASE and a["receipt_sha256"]==RECEIPT and a["manifest_sha256"]==MANIFEST
              and a["source_sha256"]==SOURCE and a["ordered_rows_sha256"]==ROW_DIGEST
              and a["source_observations"]==134770 and a["shards"]==55 and a["shard_bytes"]==80735603
              and a["authority_counts"]==USES and a["field_policy"]==FIELD_POLICY and tuple(candidate.FIELDS)==FIELDS
              and a["source_authorities"]==AUTHORITIES and a["excluded"]==EXCLUDED
              and a["sa_only_fields"]==["reported_certification","reported_visit"]
              and a["hospice_cutoff_not_applied_to_hha"] is True and a["private_archive_hold_preserved"] is True
              and a["public_promotion"] is a["live_acceptance"] is False,"separate HHA factual source-use admission")
    q=private.proof()
    d.require(q["manifest_sha256"]==MANIFEST and q["source_sha256"]==SOURCE
              and q["summary"]["projected_rows_sha256"]==ROW_DIGEST and q["projected_fields"]==list(FIELDS)
              and q["summary"]["disclosure_review_states"]==USES and q["summary"]["row_kinds"]==KINDS,"exact qualified HHA candidate")
    hospice.validate_pin()
    return p

def validate_index(index,pin):
    d.validate_index(index)
    d.require(set(index["packs"])==set(d.twentyfive_private_specs())
              and index["packs"][d.HHA_FACTUAL_NAME]["archive"]==ARCHIVE
              and index["packs"][d.HOSPICE_NAME]["archive"]==hospice.ARCHIVE
              and index["source_observations"]==pin["source_observations"]==4526547
              and index["shards"]==pin["shards"]==3697,"exact admitted 25-pack index")
    return index["packs"][d.HHA_FACTUAL_NAME]["qualification"]

def review_row(row,prefixes):
    d.require(type(row) is list and len(row)==len(FIELDS),"exact HHA field width")
    x=dict(zip(FIELDS,row));prior=candidate.prior;common=prior.common
    d.require(type(x["source_ordinal"]) is int and 2<=x["source_ordinal"]<=134771,"source ordinal")
    st=x["state_code"]
    d.require(st in common.STATES and candidate.assoc.state_ref.STATE_LABELS.get((x["reported_state"] or "").casefold())==st,"qualified state")
    authority=x["survey_authority"]
    d.require(common.literal(authority,common.AUTHORITY)==(authority,"qualified") and prior.survey_day(x["survey_date"])==(x["survey_date"],"qualified"),"source authority/date")
    sa=authority.casefold() in common.STATE_AUTHORITY
    d.require(x["disclosure_review_state"]==("posted_sa_factual_review_candidate" if sa else "posted_ao_hha_factual_review_candidate"),"HHA authority screen")
    if not sa:d.require(x["reported_certification"] is None and x["reported_visit"] is None,"AO visit/certification held")
    ident=x["qualified_ccn_literal"];context=x["source_context"];ds=x["directory_association_state"];rs=x["registry_association_state"]
    d.require(context in CONTEXTS and ds in DIRECTORY and rs in REGISTRY,"exact association states")
    d.require(x["reported_ccn_status"] in prior.VALUE_STATES,"bounded CCN status")
    if ident is not None:
        d.require(x["reported_ccn_status"]=="qualified" and isinstance(ident,str)
                  and re.fullmatch(r"[0-9A-E][0-9][0-9]{4}",ident) is not None
                  and prefixes.get(ident[:2])==st and context=="same_state","exact same-state identity")
    else:d.require(context!="same_state","held source identity")
    if context!="same_state":d.require(ds==rs==context and ident is None,"held identity disposition")
    d.require(type(x["directory_candidate"]) is bool and x["directory_candidate"]==(ds=="hha_directory_candidate")
              and (not x["directory_candidate"] or ident is not None),"directory association parity")
    reg=x["registry_candidate_ordinal"]
    d.require((reg is not None)==(rs=="iqies_hha_registry_candidate")
              and (reg is None or (ident is not None and type(reg) is int and reg>0)),"registry association parity")
    checks={"survey_type":lambda v:common.literal(v,prior.source.SURVEY_TYPES),"survey_event":prior.event,
            "deficiency_tag":prior.tag,"reported_tag_level":lambda v:common.literal(v,candidate.enrich.LEVEL),
            "reported_ij":lambda v:common.literal(v,common.YES_NO),
            "reported_certification":lambda v:common.literal(v,common.CERTIFICATION),
            "reported_cfr":candidate.enrich.bounded.cfr,"reported_visit":common.visit}
    for k,fn in checks.items():
        v,s=x[k],x[k+"_status"]
        d.require(s in {"qualified","bounded_reported_reference","blank","unqualified_literal","unresolved_header","authority_scope_held"},"closed value state")
        d.require((v is None and s not in {"qualified","bounded_reported_reference"}) or (v is not None and fn(v)==(v,s)),"bounded factual literal")
    d.require(x["enriched_row_kind"] in KINDS and candidate.enrich.kind(x["deficiency_tag"],x["deficiency_tag_status"],x["reported_tag_level"],x["reported_tag_level_status"])==x["enriched_row_kind"],"exact finding classification")
    return x["disclosure_review_state"],x["enriched_row_kind"]

def qualify_restored(root,index,pin):
    expected=validate_index(index,pin)
    # Preserve the already accepted hospice pack's exact independent admission too.
    hp=hospice.validate_pin()
    prior_index={**index,"packs":{k:v for k,v in index["packs"].items() if k!=d.HHA_FACTUAL_NAME},
                 "source_observations":hp["source_observations"],"shards":hp["shards"]}
    d.require(d.digest(d.a.encode(prior_index))==hp["release"],"all prior 24 index records unchanged")
    hospice.qualify_restored(root/"web"/d.HOSPICE_NAME,prior_index,hp)
    pack=root/"web"/d.HHA_FACTUAL_NAME
    actual=private.qualify_pack(pack)
    d.require(actual==expected,"entire restored HHA qualification")
    m=d.decode((pack/"manifest.json").read_bytes())
    d.require(m["source"]["publication_status"]=="CANDIDATE_NOT_APPROVED" and m["source"]["fields"]==list(FIELDS),"original immutable metadata preserved")
    prefixes=candidate.assoc.state_ref.codes();uses=Counter();kinds=Counter();n=0
    for state,p in sorted(m["shards"].items()):
        d.require(p["bytes"]<32*1024*1024,"HHA browser shard bound")
        part=d.decode((pack/"shards"/(state+".json")).read_bytes())
        for row in part["rows"]:
            use,kind=review_row(row,prefixes);uses[use]+=1;kinds[kind]+=1;n+=1
    d.require(n==134770 and dict(uses)==USES and dict(kinds)==KINDS,"full factual population review")
    return {"eligible_observations":n,"shards":55,"manifest_sha256":MANIFEST,"release":RELEASE,"public_promotion":False}
