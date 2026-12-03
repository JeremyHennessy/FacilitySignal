"""Private in-memory factual field review of the exact hospice association result.

Restore the verified archive and registry release, replay all association/disclosure
dispositions, then qualify only eligible structured observations. Aggregate proof
only; no public row artifact, new archive write, source download, or release.
"""
import argparse,hashlib,json,os,tempfile
from collections import Counter,defaultdict
from pathlib import Path
from build_combined import require
from scripts import qualify_qcor_hospice_association as assoc

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_hospice_association_receipt_20261203.json"
ELIGIBLE={"posted_state_agency_factual_review_candidate","posted_ao_factual_review_candidate"}
FIELDS=(
    "source_ordinal","reported_ccn_status","qualified_ccn_literal","ccn_prefix_state","ccn_qualification",
    "reported_state","reported_state_status","certification_status","certification_status_status",
    "survey_authority","survey_authority_status","survey_type","survey_type_status",
    "survey_end_date","survey_end_date_status","survey_event","survey_event_status",
    "survey_visit","survey_visit_status","deficiency_tag","deficiency_tag_status","tag_level","tag_level_status",
    "immediate_jeopardy","immediate_jeopardy_status","row_kind","event_literal","event_literal_status",
    "cfr_literal","cfr_literal_status","disclosure_eligibility","directory_association_state","directory_candidate",
    "registry_association_state","registry_candidate"
)
SCOPE=("Private factual review candidate, no public approval: exact eligible posted SA/AO hospice observations only; "
       "pre-cutoff AO and unresolved rows remain private. Preserve source ordinal, original/opaque event "
       "semantics, exact reported fields and value states, qualified historical candidate associations. "
       "No names, addresses, generic descriptions, narratives, inferred correction or current compliance.")

def proof():
    p=json.loads(PIN.read_text())
    require(p["status"]=="LINKAGE_CANDIDATE_QUALIFIED" and p["workflow_run"]==47198339528
            and p["source_commit"]=="361f86e4509caf4851d68c7e4d8ae6f193d07e55"
            and p["independent_artifact_byte_rehash"] is True and p["source_observations"]==89041
            and p["candidate_rows_sha256"]=="fea10038bfff58b993782600377fc82df1a446c3367d413220ca223ebcaac7dd"
            and p["disclosure_dispositions_sha256"]=="44d6ad628144272fee464aa2df6d588ff5fef600658a27af478ae5739ccebb74"
            and p["disclosure_eligibility_counts"]=={"held_ao_before_2022_10_01":10532,
                "posted_ao_factual_review_candidate":45953,"posted_state_agency_factual_review_candidate":32556}
            and p["public_promotion"] is False and p["disclosure_policy"]["public_approval"] is False
            and p["disclosure_policy"]["narrative_hold"] is True and p["disclosure_policy"]["generic_description_hold"] is True,
            "exact trusted association evidence")
    return p

def project(rows,pairs):
    require(len(rows)==len(pairs),"full source association population")
    output=[];held=Counter();eligible=Counter();kinds=Counter();field_presence=defaultdict(Counter)
    directory=Counter();registry=Counter();held_identity=0
    for ordinal,(row,pair) in enumerate(zip(rows,pairs),2):
        require(len(row)==len(assoc.enriched.COLS) and len(pair)==5 and row[0]==pair[0]==ordinal,"source ordinal parity")
        d=dict(zip(assoc.enriched.COLS,row));use=assoc.disclosure_eligibility(d)
        if use not in ELIGIBLE:held[use]+=1;continue
        _,ds,dp,rs,rp=pair
        eligible[use]+=1
        st=assoc.reported_state(d)
        require(st is not None and d["reported_state_status"]=="qualified","qualified reported state")
        ident=d["qualified_ccn_literal"]
        if d["ccn_qualification"]!="documented_same_state" or ds=="conflicting_source_state" or rs=="conflicting_source_state":
            require(dp is None and rp is None,"held identity cannot carry associations")
            if ident is not None:held_identity+=1
            ident=None
        if dp is not None:
            require(ds=="hospice_directory_candidate" and dp==("hospice",st,ident),"exact directory candidate")
        else:require(ds!="hospice_directory_candidate","missing directory candidate")
        if rp is not None:
            require(rs=="iqies_hospice_registry_candidate" and rp[0]=="iqies" and type(rp[1]) is int and rp[1]>0 and ident is not None,"exact registry candidate")
        else:require(rs!="iqies_hospice_registry_candidate","missing registry candidate")
        if use=="posted_ao_factual_review_candidate":
            require(d["certification_status"] is None and d["survey_visit"] is None,"SA-only value leaked into AO")
        d.update(qualified_ccn_literal=ident,disclosure_eligibility=use,
                 directory_association_state=ds,directory_candidate=dp,
                 registry_association_state=rs,registry_candidate=rp)
        selected=tuple(d[k] for k in FIELDS);output.append(selected)
        for k,v in zip(FIELDS,selected):field_presence[k]["null" if v is None else "retained"]+=1
        kinds[d["row_kind"]]+=1;directory[ds]+=1;registry[rs]+=1
    n=len(output)
    require(n+sum(held.values())==len(rows) and n==sum(eligible.values())==sum(kinds.values())==sum(directory.values())==sum(registry.values()),"source disposition parity")
    return output,{"status":"FACTUAL_REVIEW_CANDIDATE_QUALIFIED","source_observations":len(rows),
        "eligible_review_observations":n,"held_observations":sum(held.values()),"held_dispositions":dict(sorted(held.items())),
        "eligible_dispositions":dict(sorted(eligible.items())),"row_kinds":dict(sorted(kinds.items())),
        "directory_association_states":dict(sorted(directory.items())),"registry_association_states":dict(sorted(registry.items())),
        "eligible_conflicting_or_unqualified_identity_literals_held":held_identity,"projected_fields":list(FIELDS),
        "field_presence":{k:dict(sorted(c.items())) for k,c in field_presence.items()},
        "candidate_rows_sha256":assoc.original.rows_digest(output),"retained_public_rows":0,"publisher_downloads":0,
        "azure_writes":0,"confirmed_facility_associations":0,"confirmed_property_links":0,"public_promotion":False,
        "reuse_review":"pending","scope":SCOPE}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        trusted=proof();old=assoc.enriched.proof();archive=assoc.pinned();prefixes=assoc.enriched.codes();code=assoc.type_code();dp=assoc.prior_delivery.pinned_delivery()
        assoc.a.run_key(os.environ);os.umask(0o077);store=assoc.enriched.storage.SourceAzure(os.environ)
        try:
            national=assoc.enriched.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hospice-factual-review-") as td:
                root=Path(td);stage="enriched_archive_restore"
                rec=assoc.enriched.restore(store,national,root,old,prefixes)
                require(hashlib.sha256(assoc.a.encode(rec)).hexdigest()==archive["receipt_sha256"] and rec["files"]==archive["files"] and rec["source_sha256"]==archive["source_sha256"],"exact archived receipt")
                rows,summary=assoc.enriched.read(root/"restored-enriched.sqlite3",old,prefixes)
                require(summary==rec["summary"] and assoc.original.rows_digest(rows)==trusted["source_projection_sha256"],"exact source projection")
                stage="registry_restore";ds=assoc.delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    require(assoc.delivery.restore(ds,dp["release"],restored)==dp["independent_restore"],"exact prior registry release")
                finally:ds.close()
                lookup=assoc.RegistryLookup(pack=restored/"web/cms-certification")
                stage="replay_association";pairs,actual=assoc.analyze(rows,lookup,89041,code)
                keys=("source_observations","ccn_qualification_counts","directory_association_states","registry_association_states",
                      "joint_candidate_states","distinct_directory_candidates","distinct_registry_candidate_ordinals",
                      "distinct_documented_source_identifiers","multi_context_source_identifiers","disclosure_eligibility_counts",
                      "disclosure_eligibility_by_row_kind","disclosure_dispositions_sha256")
                require(all(actual[k]==trusted[k] for k in keys) and assoc.original.rows_digest(pairs)==trusted["candidate_rows_sha256"],"exact trusted association replay")
                stage="factual_review";selected,result=project(rows,pairs)
                require(len(selected)==78509 and result["held_observations"]==10532 and result["held_dispositions"]=={"held_ao_before_2022_10_01":10532},"exact eligibility disposition")
                result.update(source_sha256=trusted["source_sha256"],source_projection_sha256=trusted["source_projection_sha256"],
                    association_rows_sha256=trusted["candidate_rows_sha256"],disclosure_dispositions_sha256=trusted["disclosure_dispositions_sha256"])
                assoc.enriched.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as out:out.write(assoc.a.encode(result))
        print("FACILITYSIGNAL_HOSPICE_FACTUAL_REVIEW",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"Hospice factual review stopped at "+stage+"; no source values emitted.\n")
if __name__=="__main__":main()
