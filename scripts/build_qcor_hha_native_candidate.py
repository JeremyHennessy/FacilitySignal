"""Full-population private HHA native factual pack qualification.

Restore the verified enriched archive and historical association, hold unresolved
identifier literals, preserve source ordinal and explicit field states. Temporary
state shards only; upload aggregate receipt, never rows or public delivery.
"""
import argparse,hashlib,json,os,tempfile
from collections import Counter,defaultdict
from pathlib import Path
from build_combined import require,sha
from scripts import enrich_qcor_hha_current as enrich
from scripts import qualify_qcor_hha_current_association as assoc

prior=enrich.prior
ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_hha_enriched_archive_receipt_20261204.json"
FIELDS=("source_ordinal","state_code","reported_state","reported_ccn_status","qualified_ccn_literal","source_context",
        "survey_authority","survey_type","survey_type_status","survey_date","survey_event","survey_event_status",
        "deficiency_tag","deficiency_tag_status","reported_tag_level","reported_tag_level_status",
        "reported_ij","reported_ij_status","reported_certification","reported_certification_status",
        "reported_cfr","reported_cfr_status","reported_visit","reported_visit_status","enriched_row_kind",
        "disclosure_review_state","directory_association_state","directory_candidate","registry_association_state",
        "registry_candidate_ordinal")
ELIGIBLE={"posted_sa_factual_review_candidate","posted_ao_hha_factual_review_candidate"}
SCOPE=("Posted HHA October 2021–September 2026 source observations; historical structured review only. "
       "Preserve every observation including unmatched and unresolved findings. HHA AO eligibility is not a "
       "blanket redistribution approval. No patient/provider names, addresses, narratives, generic descriptions, "
       "unqualified identifier literals, inferred correction, present compliance or physical property links. "
       "State-agency-only visit and certification values retained within source scope.")
MAX_SHARD=32*1024*1024
MAX_TOTAL=160*1024*1024

def proof():
    p=json.loads(PIN.read_text());rec=p["receipt"];s=rec["summary"]
    require(p["status"]=="PASS" and p["source_commit"]=="d7ff594dd5e849d1474b6bcadc8b2d9dd7fc8439"
            and p["workflow_run"]==47229762840 and p["archive_job"]==144693605186 and p["readback_job"]==144694142056
            and p["archive_artifact"]["sha256"]=="690d6aa35a9c908d6d3e7c222a78b6f000f16c8351e43d5616b07da9de36f6b8"
            and p["readback_artifact"]["sha256"]=="d1a1a6cdaf3be666069d7e28469ef8a5e569b157c0c35483d5a5e7da263c6fef"
            and all(p[k] is True for k in ("independent_artifact_byte_rehash","independent_receipt_parity","independent_nested_receipt_hash"))
            and p["receipt_sha256"]=="7f18b93c0b902c6414723e84dc90394804a3a3c06fd04487c72565079ba49001"
            and hashlib.sha256(prior.a.encode(rec)).hexdigest()==p["receipt_sha256"]
            and p["source_sha256"]==prior.DIGEST and p["source_observations"]==prior.N
            and s["projected_rows_sha256"]=="d36f0dd6718e7d4d46a322d1860d2aeeb5743d01879a30813d2712b3b0cbdb50"
            and s["projected_columns"]==list(enrich.COLS) and s["stored_rows"]==prior.N
            and s["row_kinds"]=={"memo":21740,"no_tag_reported":7880,"nonmemo_tag":86386,"unresolved_tag_kind":18764}
            and s["disclosure_review_states"]=={"posted_ao_hha_factual_review_candidate":74969,"posted_sa_factual_review_candidate":59801}
            and p["publisher_downloads_readback"]==0 and p["public_promotion"] is False and rec["reuse_review"]=="pending",
            "exact independently reconciled enriched HHA archive")
    return p

def project(rows,pairs,prefixes):
    require(len(rows)==len(pairs),"full association population")
    out=[]
    for ordinal,(row,pair) in enumerate(zip(rows,pairs),2):
        require(len(row)==len(enrich.COLS) and len(pair)==5 and row[0]==pair[0]==ordinal,"source ordinal parity")
        d=dict(zip(enrich.COLS,row));_,ds,dp,rs,rp=pair
        use=enrich.disclosure(d)
        require(use in ELIGIBLE and use==d["disclosure_review_state"],"exact HHA source-use screen")
        state=assoc.state_ref.STATE_LABELS.get((d["reported_state"] or "").casefold())
        require(state in prior.common.STATES and d["reported_state_status"]=="qualified","qualified reported state")
        ident,st,context=assoc.source_context(d,prefixes)
        if context!="same_state" or ds=="conflicting_source_state" or rs=="conflicting_source_state":
            require(dp is None and rp is None,"held context cannot have association")
            ident=None
        else:require(st==state and ident is not None,"same-state context")
        if dp is not None:
            require(ident is not None and ds=="hha_directory_candidate" and tuple(dp)==("home-health",state,ident),"exact directory candidate")
        else:require(ds!="hha_directory_candidate","missing directory association")
        if rp is not None:
            require(ident is not None and rs=="iqies_hha_registry_candidate" and rp[0]=="iqies" and type(rp[1]) is int and rp[1]>0,"exact registry candidate")
        else:require(rs!="iqies_hha_registry_candidate","missing registry association")
        if use!="posted_sa_factual_review_candidate":
            require(d["reported_certification"] is None and d["reported_visit"] is None,"non-SA values held")
        require(prior.survey_day(d["survey_date"])==(d["survey_date"],"qualified"),"exact survey date")
        require(prior.common.literal(d["survey_authority"],prior.common.AUTHORITY)==(d["survey_authority"],"qualified"),"authority")
        checkers={"survey_type":lambda x:prior.common.literal(x,prior.source.SURVEY_TYPES),
                  "survey_event":prior.event,"deficiency_tag":prior.tag,
                  "reported_tag_level":lambda x:prior.common.literal(x,enrich.LEVEL),
                  "reported_ij":lambda x:prior.common.literal(x,prior.common.YES_NO),
                  "reported_certification":lambda x:prior.common.literal(x,prior.common.CERTIFICATION),
                  "reported_cfr":enrich.bounded.cfr,"reported_visit":prior.common.visit}
        for k,fn in checkers.items():
            v,s=d[k],d[k+"_status"]
            require(s in {"qualified","bounded_reported_reference","blank","unqualified_literal","unresolved_header","authority_scope_held"},"closed literal state")
            if v is None:require(s not in {"qualified","bounded_reported_reference"},"missing value state")
            else:require(fn(v)==(v,s),"exact retained field domain")
        require(enrich.kind(d["deficiency_tag"],d["deficiency_tag_status"],d["reported_tag_level"],d["reported_tag_level_status"])==d["enriched_row_kind"],"finding kind parity")
        d.update(state_code=state,qualified_ccn_literal=ident,source_context=context,
                 directory_association_state=ds,directory_candidate=dp is not None,
                 registry_association_state=rs,registry_candidate_ordinal=rp[1] if rp is not None else None)
        out.append([d[k] for k in FIELDS])
    return out

def summarize(rows,expected):
    require(len(rows)==expected,"source population")
    fields={k:Counter() for k in FIELDS};states=Counter();kinds=Counter();use=Counter();ds=Counter();rs=Counter()
    for ordinal,row in enumerate(rows,2):
        require(len(row)==len(FIELDS) and row[0]==ordinal,"all original ordinals")
        d=dict(zip(FIELDS,row));states[d["state_code"]]+=1;kinds[d["enriched_row_kind"]]+=1
        use[d["disclosure_review_state"]]+=1;ds[d["directory_association_state"]]+=1;rs[d["registry_association_state"]]+=1
        for k,v in d.items():fields[k]["null" if v is None else "retained"]+=1
    require(all(sum(c.values())==expected for c in [states,kinds,use,ds,rs,*fields.values()]),"field parity")
    return {"source_observations":expected,"state_observations":dict(sorted(states.items())),
            "row_kinds":dict(sorted(kinds.items())),"disclosure_review_states":dict(sorted(use.items())),
            "directory_association_states":dict(sorted(ds.items())),"registry_association_states":dict(sorted(rs.items())),
            "field_presence":{k:dict(sorted(v.items())) for k,v in fields.items()},
            "projected_rows_sha256":prior.common.rows_digest(rows)}

def write_pack(root,meta,rows,summary):
    require(not root.exists() and not root.is_symlink(),"fresh pack")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700);groups=defaultdict(list)
    for row in rows:groups[row[1]].append(row)
    manifest={"format_version":1,"source":meta,"summary":summary,"shards":{}};total=0
    for state,records in sorted(groups.items()):
        require(state in prior.common.STATES,"state domain")
        raw=prior.a.encode({"format_version":1,"source_sha256":meta["source_sha256"],"state":state,"rows":records})
        require(0<len(raw)<=MAX_SHARD,"shard bound");total+=len(raw)
        (root/"shards"/(state+".json")).write_bytes(raw)
        manifest["shards"][state]={"rows":len(records),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    require(total<=MAX_TOTAL,"pack bound")
    (root/"manifest.json").write_bytes(prior.a.encode(manifest))

def verify_pack(root,meta,expected):
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}=={"manifest.json","shards"},"pack inventory")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"pack paths")
    m=assoc.delivery.decode(mp.read_bytes());summary=summarize(expected,len(expected))
    require(set(m)=={"format_version","source","summary","shards"} and m["format_version"]==1 and m["source"]==meta
            and m["summary"]==summary and set(m["shards"])==set(summary["state_observations"])
            and {p.name for p in sd.iterdir()}=={s+".json" for s in m["shards"]},"exact manifest")
    rows=[];total=0
    for state,p in sorted(m["shards"].items()):
        require(state in prior.common.STATES,"state key")
        f=sd/(state+".json")
        require(f.is_file() and not f.is_symlink() and 0<f.stat().st_size<=MAX_SHARD
                and set(p)=={"rows","bytes","sha256"} and f.stat().st_size==p["bytes"] and sha(f)==p["sha256"]
                and p["rows"]==summary["state_observations"][state],"exact shard pin")
        part=assoc.delivery.decode(f.read_bytes())
        require(set(part)=={"format_version","source_sha256","state","rows"} and part["format_version"]==1
                and part["source_sha256"]==meta["source_sha256"] and part["state"]==state and len(part["rows"])==p["rows"]
                and all(isinstance(r,list) and len(r)==len(FIELDS) and r[1]==state for r in part["rows"]),"shard population")
        rows.extend(part["rows"]);total+=p["bytes"]
    rows.sort(key=lambda r:r[0])
    require(total<=MAX_TOTAL and rows==expected and summarize(rows,len(rows))==summary,"full field and ordinal roundtrip")
    return {"status":"HHA_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED","manifest_sha256":sha(mp),"shards":len(m["shards"]),
            "shard_bytes":total,"summary":summary,"source_sha256":meta["source_sha256"],"source_observations":len(rows),
            "projected_fields":list(FIELDS),"publisher_downloads":0,"azure_writes":0,"retained_public_rows":0,
            "row_artifacts_uploaded":False,"public_promotion":False,"scope":SCOPE}

def build(root):
    pin=proof();previous=enrich.proof();source=prior.proof();prefixes=assoc.state_ref.codes();code=assoc.type_code();dp=assoc.prior.pinned_delivery()
    prior.a.run_key(os.environ);os.umask(0o077);store=prior.storage.SourceAzure(os.environ)
    try:
        national=prior.storage.national_manifest(store)
        old,inv=prior.independent(store,national,root,source)
        require(hashlib.sha256(prior.a.encode(old)).hexdigest()==previous["archive_receipt_sha256"],"exact old receipt")
        old_map={x["role"]:x["ordinal"]-1 for x in inv if x["role"] is not None}
        old_rows,s=prior.read(root/"restored.sqlite3",old_map)
        require(s==old["summary"],"original rows")
        rec=enrich.restore(store,national,root,old,old_map,previous)
        require(rec==pin["receipt"],"exact enriched receipt")
        audit=json.loads((root/"enriched-restored-audit.json").read_text())
        rows,summary=enrich.read(root/"enriched-restored.sqlite3",old["summary"],old_map,audit["role_mapping"])
        require(summary==rec["summary"] and all(r[:len(prior.COLS)]==o for r,o in zip(rows,old_rows)),"old row and enriched parity")
        ds=assoc.delivery.RegulatoryAzure(os.environ)
        try:
            restored=root/"delivery"
            require(assoc.delivery.restore(ds,dp["release"],restored)==dp["independent_restore"],"exact historical registry delivery")
        finally:ds.close()
        lookup=assoc.RegistryLookup(pack=restored/"web/cms-certification")
        pairs,actual=assoc.analyze(old_rows,lookup,prefixes,prior.N,code)
        expected=previous["association"]
        require(all(actual[k]==expected[k] for k in actual) and prior.common.rows_digest(pairs)==expected["candidate_rows_sha256"],"trusted association replay")
        projected=project(rows,pairs,prefixes);s=summarize(projected,prior.N)
        require(s["row_kinds"]==summary["row_kinds"] and s["disclosure_review_states"]==summary["disclosure_review_states"]
                and s["directory_association_states"]==actual["directory_association_states"]
                and s["registry_association_states"]==actual["registry_association_states"],"all source/association populations")
        meta={"source_id":"FS-032","source_sha256":prior.DIGEST,"report_url":"https://qcor.cms.gov/HHA_2567_Reports",
              "report_period":"2021-10-01/2026-09-30","fields":list(FIELDS),"source_observations":prior.N,
              "enriched_projection_sha256":summary["projected_rows_sha256"],"association_run":47211673976,
              "association_sha256":expected["candidate_rows_sha256"],"certification_period":assoc.cert.PERIOD,
              "certification_manifest_sha256":assoc.CERT_PIN,"publication_status":"CANDIDATE_NOT_APPROVED","scope":SCOPE}
        pack=root/"native-candidate";write_pack(pack,meta,projected,s);result=verify_pack(pack,meta,projected)
        prior.ext.unchanged(store,national);return pack,result
    finally:store.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        with tempfile.TemporaryDirectory(prefix="hha-native-factual-") as td:_,result=build(Path(td))
        with args.receipt.open("xb") as f:f.write(prior.a.encode(result))
        print("FACILITYSIGNAL_HHA_NATIVE_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"HHA native candidate stopped closed; no row values emitted.\n")
if __name__=="__main__":main()
