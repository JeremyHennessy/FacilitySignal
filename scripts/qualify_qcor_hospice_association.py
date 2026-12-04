"""Read-only exact hospice CCN/state and historical source-association qualification.

Restore already verified private archive, not the publisher workbook. Preserve
all source observations and separately classify directory and iQIES candidates.
No physical facility identity, current compliance, event equivalence, narrative,
row-level output, Azure writes or public promotion.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require
from scripts import enrich_qcor_hospice as enriched
from scripts import archive_qcor_hospice as original
from scripts import regulatory_blob_delivery as delivery
from scripts import qualify_qcor_opo_linkage as prior_delivery
from scripts import build_cms_certification_regulatory as cert
from scripts.qualify_cms_public_notice_linkage import RegistryLookup,CERT_PIN

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_hospice_enriched_archive_receipt_20261203.json"
SCOPE=("Exact source-scoped hospice CCN, documented prefix, reported state and separate historical "
       "hospice PDC / iQIES type 12 registry candidates only. Hold inconsistent source contexts, "
       "unmatched and unqualified rows. No current certification, property or confirmed facility identity; "
       "event keys and source-use holds remain unchanged.")

def pinned():
    p=json.loads(PIN.read_text())
    require(p["status"]=="PASS" and p["workflow_run"]==47183659419
            and p["source_sha256"]==enriched.DIGEST and p["source_observations"]==89041
            and p["projected_columns"]==31 and p["publisher_downloads_readback"]==0
            and p["receipt_sha256"]=="a1de29a10a0fb9240f48a256dd75ee8f77ea3949b152873f03bb8d283f70c96c"
            and p["projected_rows_sha256"]=="e423b243e8f064ee764170c6052b534c2ce966b6344290db1dc92590f3136b00"
            and all(p[k] is True for k in ("independent_artifact_byte_rehash","independent_receipt_parity",
                "independent_nested_receipt_hash","independent_sqlite_reconciliation"))
            and p["public_promotion"] is False and p["reuse_review"]=="pending","exact enriched archive proof")
    return p

def type_code():
    d=prior_delivery.read_pinned_json(prior_delivery.DICTIONARY,prior_delivery.DICT_BLOB)
    c=prior_delivery.read_pinned_json(prior_delivery.CROSSWALK,prior_delivery.CROSSWALK_BLOB)
    require(d["source"]["sha256"]=="bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
            and c["source_dictionary_blob"]==prior_delivery.DICT_BLOB and c["source_release"]=="2026 Q3",
            "dictionary lineage")
    m=[x for x in d["mapping_sheets"]["M1"]["entries"] if x["label"]=="Hospice"]
    f=[x for x in c["fields"] if x["field"]=="prvdr_type_id"]
    require(len(m)==1 and m[0]["code"]=="12" and len(f)==1 and f[0]["mapping_reference"]=="M1"
            and cert.SCOPES["hospice"]==("iqies","12"),"exact hospice registry type mapping")
    return "12"

def reported_state(d):
    return enriched.STATE_LABELS.get((d["reported_state"] or "").casefold())

def classify(d,contexts,lookup,code):
    ident=d["qualified_ccn_literal"];kind=d["ccn_qualification"];st=d["ccn_prefix_state"]
    if kind!="documented_same_state":
        return ("source_"+kind,None,"source_"+kind,None)
    require(ident is not None and st is not None and reported_state(d)==st,"qualified source identity")
    if len(contexts[ident])!=1:
        return ("conflicting_source_state",None,"conflicting_source_state",None)
    directory_state=lookup.directory.get(("hospice",ident))
    if directory_state is None:ds,dp="no_hospice_directory_candidate",None
    elif directory_state!=st:ds,dp="directory_state_mismatch",None
    else:ds,dp="hospice_directory_candidate",("hospice",st,ident)
    if lookup.get("qies",ident) is not None:
        return ds,dp,"qies_namespace_collision",None
    item=lookup.get("iqies",ident)
    if item is None:return ds,dp,"no_iqies_candidate",None
    rec=item["record"]
    if rec[1]!=st:return ds,dp,"registry_state_mismatch",None
    if not isinstance(rec[2],str) or not rec[2].isdigit() or str(int(rec[2]))!=code:
        return ds,dp,"registry_type_mismatch",None
    require(type(rec[0]) is int and rec[0]>0,"registry ordinal")
    matches=[p for p in item["directory_candidates"] if p[0]=="hospice" and p[1]==st and p[2]=="same_state"]
    require(len(matches)==(1 if dp else 0),"registry directory candidate parity")
    return ds,dp,"iqies_hospice_registry_candidate",("iqies",rec[0])

def disclosure_eligibility(d):
    """Source-use screening only; not row/field publication approval."""
    authority=d.get("survey_authority");day=d.get("survey_end_date")
    if d.get("survey_authority_status")!="qualified" or d.get("survey_end_date_status")!="qualified":
        return "held_unqualified_authority_or_date"
    if not isinstance(authority,str) or authority.casefold() not in original.AUTHORITY or not isinstance(day,str):
        return "held_unqualified_authority_or_date"
    try:
        parsed=date.fromisoformat(day)
        if parsed.isoformat()!=day or not date(2021,10,1)<=parsed<=date(2026,9,30):
            return "held_unqualified_authority_or_date"
    except ValueError:
        return "held_unqualified_authority_or_date"
    if authority.casefold() in original.STATE_AUTHORITY:
        return "posted_state_agency_factual_review_candidate"
    if parsed<date(2022,10,1):
        return "held_ao_before_2022_10_01"
    return "posted_ao_factual_review_candidate"

def analyze(rows,lookup,expected,code):
    require(len(rows)==expected,"source population")
    contexts=defaultdict(set);decoded=[]
    for ordinal,row in enumerate(rows,2):
        require(len(row)==len(enriched.COLS) and row[0]==ordinal,"source schema/ordinal")
        d=dict(zip(enriched.COLS,row));decoded.append(d)
        if d["qualified_ccn_literal"] is not None:
            contexts[d["qualified_ccn_literal"]].add(reported_state(d))
    dc=Counter();rc=Counter();joint=Counter();ccn_counts=Counter();dkeys=set();rkeys=set();pairs=[];cache={}
    disclosure=Counter();disclosure_by_kind=defaultdict(Counter);dispositions=[]
    for d in decoded:
        key=(d["qualified_ccn_literal"],d["ccn_prefix_state"],d["ccn_qualification"],reported_state(d))
        if key not in cache:cache[key]=classify(d,contexts,lookup,code)
        ds,dp,rs,rp=cache[key]
        ccn_counts[d["ccn_qualification"]]+=1;dc[ds]+=1;rc[rs]+=1
        use=disclosure_eligibility(d)
        disclosure[use]+=1;disclosure_by_kind[use][d.get("row_kind") or "unknown"]+=1
        dispositions.append((d["source_ordinal"],use))
        joint[("directory" if dp else "no_directory")+("_registry" if rp else "_no_registry")]+=1
        if dp:dkeys.add(dp)
        if rp:rkeys.add(rp)
        pairs.append((d["source_ordinal"],ds,dp,rs,rp))
    require(len(pairs)==sum(dc.values())==sum(rc.values())==sum(joint.values())==sum(ccn_counts.values())==sum(disclosure.values())==expected,
            "all observations accounted")
    require(sum(n for k,n in joint.items() if k.startswith("directory_"))==dc["hospice_directory_candidate"]
            and sum(joint[k] for k in ("directory_registry","no_directory_registry"))==rc["iqies_hospice_registry_candidate"],
            "association totals")
    return pairs,{"source_observations":expected,"ccn_qualification_counts":dict(sorted(ccn_counts.items())),
        "directory_association_states":dict(sorted(dc.items())),"registry_association_states":dict(sorted(rc.items())),
        "joint_candidate_states":dict(sorted(joint.items())),"distinct_directory_candidates":len(dkeys),
        "distinct_registry_candidate_ordinals":len(rkeys),"distinct_documented_source_identifiers":len(contexts),
        "multi_context_source_identifiers":sum(len(v)>1 for v in contexts.values()),
        "disclosure_eligibility_counts":dict(sorted(disclosure.items())),
        "disclosure_eligibility_by_row_kind":{k:dict(sorted(v.items())) for k,v in sorted(disclosure_by_kind.items())},
        "disclosure_dispositions_sha256":original.rows_digest(dispositions),
        "disclosure_policy":{"authority":"CMS QSO-25-19-All / 42 CFR 488.7(c)","ao_eligible_on_or_after":"2022-10-01",
            "source_is_posted_deficiency_workbook":True,"structured_factual_review_only":True,
            "public_approval":False,"narrative_hold":True,"generic_description_hold":True},
        "confirmed_facility_associations":0,"confirmed_property_links":0,"retained_public_rows":0,
        "publisher_downloads":0,"azure_writes":0,"public_promotion":False,"scope":SCOPE}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"isolated fresh receipt")
        proof=pinned();old=enriched.proof();prefixes=enriched.codes();code=type_code();dp=prior_delivery.pinned_delivery()
        a.run_key(os.environ);os.umask(0o077);store=enriched.storage.SourceAzure(os.environ)
        try:
            national=enriched.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hospice-association-") as td:
                root=Path(td);stage="enriched_archive_restore"
                rec=enriched.restore(store,national,root,old,prefixes)
                require(hashlib.sha256(a.encode(rec)).hexdigest()==proof["receipt_sha256"]
                        and rec["files"]==proof["files"] and rec["source_sha256"]==proof["source_sha256"],
                        "exact independently verified enriched receipt")
                rows,summary=enriched.read(root/"restored-enriched.sqlite3",old,prefixes)
                require(summary==rec["summary"] and summary["ccn_qualification_counts"]==proof["ccn_qualification_counts"]
                        and original.rows_digest(rows)==proof["projected_rows_sha256"],"enriched row parity")
                stage="historical_registry_restore"
                ds=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    require(delivery.restore(ds,dp["release"],restored)==dp["independent_restore"],"exact prior registry release")
                finally:ds.close()
                lookup=RegistryLookup(pack=restored/"web/cms-certification")
                require(cert.DIRECTORIES["hospice"]==("2026-11-20",6470,"3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4"),
                        "exact hospice PDC directory")
                stage="association"
                pairs,result=analyze(rows,lookup,89041,code)
                require(result["ccn_qualification_counts"]==summary["ccn_qualification_counts"],"qualified source population")
                result.update(status="LINKAGE_CANDIDATE_QUALIFIED",source_sha256=proof["source_sha256"],
                    source_projection_sha256=proof["projected_rows_sha256"],enriched_receipt_sha256=proof["receipt_sha256"],
                    certification_manifest_sha256=CERT_PIN,certification_period=cert.PERIOD,
                    hospice_directory_release=cert.DIRECTORIES["hospice"][0],
                    hospice_directory_sha256=cert.DIRECTORIES["hospice"][2],registry_type=code,
                    prior_delivery_release=dp["release"],prior_delivery_receipt_sha256=dp["receipt_sha256"],
                    candidate_rows_sha256=original.rows_digest(pairs))
                enriched.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("FACILITYSIGNAL_QCOR_HOSPICE_ASSOCIATION",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"Hospice association stopped at "+stage+"; no source values emitted.\n")

if __name__=="__main__":main()
