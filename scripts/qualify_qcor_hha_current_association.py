"""Read-only HHA exact source/registry association. No public or Azure writes."""
import argparse, json, os, re, tempfile
from collections import Counter, defaultdict
from pathlib import Path
import azure_national_archive as a
from build_combined import require
from scripts import archive_qcor_hha_current as hha
from scripts import archive_qcor_hospice as common
from scripts import enrich_qcor_hospice as state_ref
from scripts import qualify_qcor_opo_linkage as prior
from scripts import regulatory_blob_delivery as delivery
from scripts import build_cms_certification_regulatory as cert
from scripts.qualify_cms_public_notice_linkage import RegistryLookup, CERT_PIN

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_hha_current_archive_log_checkpoint_20261203.json"
FAMILY="home-health"
DIRECTORY=("2026-10-21",12409,"3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d")
SCOPE="Exact same-state HHA PDC and iQIES historical candidates only; no confirmed site, compliance, disclosure approval or event equivalence."

def type_code():
    d=prior.read_pinned_json(prior.DICTIONARY,prior.DICT_BLOB)
    c=prior.read_pinned_json(prior.CROSSWALK,prior.CROSSWALK_BLOB)
    m=[x for x in d["mapping_sheets"]["M1"]["entries"] if x["label"]=="Home Health Agency"]
    f=[x for x in c["fields"] if x["field"]=="prvdr_type_id"]
    require(d["source"]["sha256"]=="bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
            and c["source_dictionary_blob"]==prior.DICT_BLOB and c["source_release"]=="2026 Q3"
            and len(m)==len(f)==1 and m[0]["code"]=="3" and f[0]["mapping_reference"]=="M1"
            and cert.SCOPES[FAMILY]==("iqies","3") and cert.DIRECTORIES[FAMILY]==DIRECTORY,"HHA type lineage")
    return "3"

def source_context(d,prefixes):
    ident=d["reported_ccn"]
    if d["reported_ccn_status"]!="qualified" or not isinstance(ident,str):
        return None,None,"unqualified_reported_ccn"
    st=state_ref.STATE_LABELS.get((d["reported_state"] or "").casefold())
    if d["reported_state_status"]!="qualified" or st is None:
        return ident,None,"unqualified_reported_state"
    if not re.fullmatch(r"[0-9A-E][0-9][0-9]{4}",ident) or ident[:2] not in prefixes:
        return ident,st,"unqualified_ccn_shape_or_prefix"
    # General CMS state prefix; never use the hospice-specific suffix range.
    return ident,st,"same_state" if prefixes[ident[:2]]==st else "reported_state_prefix_conflict"

def classify(ident,st,status,contexts,lookup,code):
    if status!="same_state":return status,None,status,None
    if len(contexts[ident])!=1:return "conflicting_source_state",None,"conflicting_source_state",None
    s=lookup.directory.get((FAMILY,ident))
    if s is None:ds,dp="no_hha_directory_candidate",None
    elif s!=st:ds,dp="directory_state_mismatch",None
    else:ds,dp="hha_directory_candidate",(FAMILY,st,ident)
    if lookup.get("qies",ident) is not None:return ds,dp,"qies_namespace_collision",None
    item=lookup.get("iqies",ident)
    if item is None:return ds,dp,"no_iqies_candidate",None
    rec=item["record"]
    if rec[1]!=st:return ds,dp,"registry_state_mismatch",None
    if not isinstance(rec[2],str) or not rec[2].isdigit() or str(int(rec[2]))!=code:
        return ds,dp,"registry_type_mismatch",None
    require(type(rec[0]) is int and rec[0]>0,"registry ordinal")
    matches=[p for p in item["directory_candidates"] if p[0]==FAMILY and p[1]==st and p[2]=="same_state"]
    require(len(matches)==(1 if dp else 0),"registry directory parity")
    return ds,dp,"iqies_hha_registry_candidate",("iqies",rec[0])

def analyze(rows,lookup,prefixes,expected,code):
    require(len(rows)==expected,"full source population")
    contexts=defaultdict(set);decoded=[]
    for o,row in enumerate(rows,2):
        require(len(row)==len(hha.COLS) and row[0]==o,"source ordinal/schema")
        ident,st,status=source_context(dict(zip(hha.COLS,row)),prefixes)
        if ident is not None:contexts[ident].add(st)
        decoded.append((o,ident,st,status))
    dc=Counter();rc=Counter();joint=Counter();sc=Counter();pairs=[];cache={}
    for o,ident,st,status in decoded:
        key=(ident,st,status)
        if key not in cache:cache[key]=classify(ident,st,status,contexts,lookup,code)
        ds,dp,rs,rp=cache[key]
        dc[ds]+=1;rc[rs]+=1;sc[status]+=1
        joint[("directory" if dp else "no_directory")+("_registry" if rp else "_no_registry")]+=1
        pairs.append((o,ds,dp,rs,rp))
    require(len(pairs)==sum(dc.values())==sum(rc.values())==sum(joint.values())==sum(sc.values())==expected,"population parity")
    require(joint["directory_registry"]+joint["directory_no_registry"]==dc["hha_directory_candidate"]
            and joint["directory_registry"]+joint["no_directory_registry"]==rc["iqies_hha_registry_candidate"],"positive candidate parity")
    return pairs,{"source_observations":expected,"source_context_counts":dict(sorted(sc.items())),
        "directory_association_states":dict(sorted(dc.items())),"registry_association_states":dict(sorted(rc.items())),
        "joint_candidate_states":dict(sorted(joint.items())),
        "distinct_directory_candidates":len({x[2] for x in pairs if x[2]}),
        "distinct_registry_candidate_ordinals":len({x[4] for x in pairs if x[4]}),
        "multi_context_source_identifiers":sum(len(v)>1 for v in contexts.values()),
        "confirmed_facility_associations":0,"confirmed_property_links":0,"retained_public_rows":0,
        "publisher_downloads":0,"azure_writes":0,"public_promotion":False,"disclosure_review":"pending","scope":SCOPE}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"isolated receipt")
        pin=json.loads(PIN.read_text())
        require(pin["workflow_run"]==47207327486 and pin["source_sha256"]==hha.DIGEST and pin["source_observations"]==hha.N
                and pin["projected_rows_sha256"]=="ed2c34ae542940349de387fcf97e5fd16aa467271743b71f18e761775e6d5a28"
                and pin["archive_readback_log_receipt_equal"] is True and pin["public_promotion"] is False,"archive log pin")
        original=hha.proof();code=type_code();prefixes=state_ref.codes();dp=prior.pinned_delivery()
        a.run_key(os.environ);os.umask(0o077);store=hha.storage.SourceAzure(os.environ)
        try:
            national=hha.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hha-association-") as td:
                root=Path(td);stage="archive_restore"
                rec,inventory=hha.independent(store,national,root,original)
                require(rec["files"]==pin["files"] and rec["source_sha256"]==pin["source_sha256"]
                        and rec["summary"]["projected_rows_sha256"]==pin["projected_rows_sha256"]
                        and rec["public_promotion"] is False and rec["reuse_review"]=="pending","exact archive proof")
                require(len(inventory)==30 and inventory[16]["header_label"]=="Condition, Standard, or Memo Tag"
                        and inventory[16]["role"] is None,"known held tag role")
                mapping={x["role"]:x["ordinal"]-1 for x in inventory if x["role"] is not None}
                rows,summary=hha.read(root/"restored.sqlite3",mapping)
                require(summary==rec["summary"] and summary["row_kinds"]=={"unresolved_tag_kind":hha.N},"archived field parity")
                stage="registry_restore";ds=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    require(delivery.restore(ds,dp["release"],restored)==dp["independent_restore"],"exact registry delivery")
                finally:ds.close()
                lookup=RegistryLookup(pack=restored/"web/cms-certification")
                stage="association";pairs,result=analyze(rows,lookup,prefixes,hha.N,code)
                result.update(status="HHA_LINKAGE_CANDIDATE_QUALIFIED",source_sha256=hha.DIGEST,
                    source_projection_sha256=pin["projected_rows_sha256"],registry_type=code,
                    certification_manifest_sha256=CERT_PIN,certification_period=cert.PERIOD,
                    hha_directory_release=DIRECTORY[0],hha_directory_sha256=DIRECTORY[2],
                    prior_delivery_release=dp["release"],prior_delivery_receipt_sha256=dp["receipt_sha256"],
                    candidate_rows_sha256=common.rows_digest(pairs))
                hha.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("FACILITYSIGNAL_HHA_CURRENT_ASSOCIATION",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"HHA association stopped at "+stage+"; no source values emitted.\n")
if __name__=="__main__":main()
