"""Qualify an allowlisted, state-sharded hospice native delivery candidate.

Replays exact private archive, historical associations and factual review. Writes
only temporary local candidate files; never uploads records or modifies Blob
release pointers. Output receipt contains aggregate counts and pack hashes only.
"""
import argparse, hashlib, json, os, tempfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from build_combined import require, sha
from scripts import qualify_qcor_hospice_factual_review as review

assoc=review.assoc
ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_hospice_factual_review_receipt_20261203.json"
FIELDS=("source_ordinal","state_code","reported_state","reported_ccn_status","qualified_ccn_literal",
        "ccn_qualification","survey_authority","survey_type","survey_type_status","survey_end_date",
        "survey_event","survey_event_status","additional_event_disposition","survey_visit","survey_visit_status",
        "certification_status","certification_status_status","deficiency_tag","deficiency_tag_status",
        "tag_level","tag_level_status","immediate_jeopardy","immediate_jeopardy_status","row_kind",
        "cfr_literal","cfr_literal_status","disclosure_eligibility","directory_association_state",
        "directory_candidate","registry_association_state","registry_candidate_ordinal")
SCOPE=("Posted historical CMS hospice deficiency-report observations, October 2021–September 2026; "
       "state agency and AO on or after October 1 2022 eligible for factual qualification only. "
       "Pre-cutoff AO remains private. No claim of all inspections, current compliance, property identity, "
       "correction or approved plan. No names, addresses, personal details, generic descriptions, "
       "narrative text, opaque additional event literals or unqualified CCN literals. "
       "Candidate is not public delivery approval.")
MAX_SHARD=24*1024*1024
MAX_TOTAL=128*1024*1024

def proof():
    p=json.loads(PIN.read_text());v=p["result"]
    require(p["source_commit"]=="573310df93a18ae53900420d6e2c016dc026b931"
            and p["workflow_run"]==47207165345 and p["job_id"]==144614648045
            and p["artifact"]=={"id":15775151708,"sha256":"c569b3bfd703337b49cee61020bb00f3933e1d4a9f50f7f39c19c28ca90085cb","independently_rehashed":True}
            and v["status"]=="FACTUAL_REVIEW_CANDIDATE_QUALIFIED"
            and v["source_sha256"]==assoc.enriched.DIGEST
            and v["source_observations"]==89041 and v["eligible_review_observations"]==78509
            and v["held_dispositions"]=={"held_ao_before_2022_10_01":10532}
            and v["candidate_rows_sha256"]=="f9891ea4eb58db53c4951b108e371dc3a3a922ff4965220f778d2d633d7c4569"
            and v["projected_fields"]==list(review.FIELDS)
            and v["public_promotion"] is False and v["retained_public_rows"]==0 and v["reuse_review"]=="pending",
            "exact independently verified factual review")
    return v

def project(selected):
    out=[];last=1;prefixes=assoc.enriched.codes()
    for row in selected:
        require(len(row)==len(review.FIELDS),"exact review schema")
        d=dict(zip(review.FIELDS,row));ordinal=d["source_ordinal"]
        require(type(ordinal) is int and ordinal>last,"unique increasing source ordinal")
        last=ordinal
        use=d["disclosure_eligibility"];authority=d["survey_authority"]
        require(use in review.ELIGIBLE and authority.casefold() in assoc.original.AUTHORITY,"eligible authority")
        day=date.fromisoformat(d["survey_end_date"])
        require(day.isoformat()==d["survey_end_date"] and date(2021,10,1)<=day<=date(2026,9,30),"exact survey day")
        sa=authority.casefold() in assoc.original.STATE_AUTHORITY
        require((sa and use=="posted_state_agency_factual_review_candidate") or
                (not sa and use=="posted_ao_factual_review_candidate" and day>=date(2022,10,1)),"disclosure cutoff")
        state=assoc.reported_state(d)
        require(state in assoc.original.STATES and d["reported_state_status"]=="qualified"
                and d["survey_authority_status"]==d["survey_end_date_status"]=="qualified","exact reported context")
        ident=d["qualified_ccn_literal"];dp=d["directory_candidate"];rp=d["registry_candidate"]
        if ident is not None:
            require(d["ccn_qualification"]=="documented_same_state" and d["ccn_prefix_state"]==state
                    and assoc.enriched.provider(ident,d["reported_state"],prefixes)==(ident,state,"documented_same_state"),
                    "exact source identity")
        if dp is not None:
            require(ident is not None and tuple(dp)==("hospice",state,ident) and d["directory_association_state"]=="hospice_directory_candidate","exact directory association")
        else:require(d["directory_association_state"]!="hospice_directory_candidate","directory missing")
        if rp is not None:
            require(ident is not None and len(rp)==2 and rp[0]=="iqies" and type(rp[1]) is int and rp[1]>0
                    and d["registry_association_state"]=="iqies_hospice_registry_candidate","exact registry association")
        else:require(d["registry_association_state"]!="iqies_hospice_registry_candidate","registry missing")
        if not sa:require(d["certification_status"] is None and d["survey_visit"] is None,"state-agency-only values")
        o=assoc.original
        checkers={"survey_type":lambda x:o.literal(x,o.SURVEY_TYPES),"survey_event":o.event_id,
                  "survey_visit":o.visit,"certification_status":lambda x:o.literal(x,o.CERTIFICATION),
                  "deficiency_tag":o.tag,"tag_level":lambda x:o.literal(x,o.LEVEL),
                  "immediate_jeopardy":lambda x:o.literal(x,o.YES_NO),"cfr_literal":assoc.enriched.cfr}
        for k,fn in checkers.items():
            v=d[k];status=d[k+"_status"]
            allowed={"blank","unqualified_literal","qualified","authority_scope_held","bounded_reported_reference"}
            require(status in allowed,"closed field state")
            if v is None:require(status not in {"qualified","bounded_reported_reference"},"missing value state")
            else:require(fn(v)==(v,status),"bounded literal exact parity")
        extra=d["event_literal_status"]
        require(extra in {"prior_qualified","blank","unqualified_literal","opaque_padded_numeric","opaque_compound"},"event disposition")
        if extra=="prior_qualified":require(d["event_literal"]==d["survey_event"] and d["survey_event_status"]=="qualified","original event parity")
        # Additional opaque values remain private, even if their lexical form qualified.
        disposition={"opaque_padded_numeric":"held_opaque_padded_numeric","opaque_compound":"held_opaque_compound"}.get(extra,extra)
        require(d["row_kind"] in {"memo","no_tag_reported","nonmemo_tag"},"reviewed row classes")
        d.update(state_code=state,additional_event_disposition=disposition,directory_candidate=dp is not None,
                 registry_candidate_ordinal=rp[1] if rp is not None else None)
        out.append([d[k] for k in FIELDS])
    return out

def summarize(rows,expected):
    require(len(rows)==expected,"eligible population")
    fields={k:Counter() for k in FIELDS};states=Counter();kinds=Counter();use=Counter();extra=Counter()
    for r in rows:
        require(len(r)==len(FIELDS),"exact row width");d=dict(zip(FIELDS,r))
        states[d["state_code"]]+=1;kinds[d["row_kind"]]+=1;use[d["disclosure_eligibility"]]+=1
        extra[d["additional_event_disposition"]]+=1
        for k,v in d.items():fields[k]["null" if v is None else "retained"]+=1
    require(sum(states.values())==sum(kinds.values())==sum(use.values())==sum(extra.values())==expected
            and all(sum(c.values())==expected for c in fields.values()),"full field population")
    return {"source_observations":expected,"state_observations":dict(sorted(states.items())),
            "row_kinds":dict(sorted(kinds.items())),"disclosure_eligibility":dict(sorted(use.items())),
            "additional_event_dispositions":dict(sorted(extra.items())),
            "field_presence":{k:dict(sorted(v.items())) for k,v in fields.items()},
            "projected_rows_sha256":assoc.original.rows_digest(rows)}

def metadata(v):
    return {"source_id":"FS-021","source_sha256":v["source_sha256"],"report_url":"https://qcor.cms.gov/hosp_surveys/Hospice_Survey_Reports",
            "report_period":"2021-10-01/2026-09-30","fields":list(FIELDS),"source_observations":89041,
            "eligible_observations":78509,"held_observations":10532,"held_dispositions":v["held_dispositions"],
            "factual_review_run":47207165345,"factual_review_sha256":v["candidate_rows_sha256"],
            "certification_period":assoc.cert.PERIOD,"certification_manifest_sha256":assoc.CERT_PIN,
            "publication_status":"CANDIDATE_NOT_APPROVED","scope":SCOPE}

def write_pack(root,meta,rows,summary):
    require(not root.exists() and not root.is_symlink(),"fresh pack")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    groups=defaultdict(list)
    for row in rows:groups[row[1]].append(row)
    manifest={"format_version":1,"source":meta,"summary":summary,"shards":{}};total=0
    for state,recs in sorted(groups.items()):
        require(state in assoc.original.STATES,"state domain")
        raw=assoc.a.encode({"format_version":1,"source_sha256":meta["source_sha256"],"state":state,"rows":recs})
        require(0<len(raw)<=MAX_SHARD,"shard bound");total+=len(raw)
        (root/"shards"/(state+".json")).write_bytes(raw)
        manifest["shards"][state]={"rows":len(recs),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    require(total<=MAX_TOTAL,"pack bound")
    (root/"manifest.json").write_bytes(assoc.a.encode(manifest))

def verify_pack(root,meta,expected_rows):
    require(root.is_dir() and not root.is_symlink() and {x.name for x in root.iterdir()}=={"manifest.json","shards"},"pack inventory")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"pack scope")
    m=assoc.delivery.decode(mp.read_bytes());summary=summarize(expected_rows,len(expected_rows))
    require(set(m)=={"format_version","source","summary","shards"} and m["format_version"]==1 and m["source"]==meta
            and m["summary"]==summary and set(m["shards"])==set(summary["state_observations"])
            and {p.name for p in sd.iterdir()}=={s+".json" for s in m["shards"]},"manifest parity")
    rows=[];total=0
    for state,pin in sorted(m["shards"].items()):
        require(state in assoc.original.STATES,"state key")
        f=sd/(state+".json")
        require(f.is_file() and not f.is_symlink() and 0<f.stat().st_size<=MAX_SHARD
                and set(pin)=={"rows","bytes","sha256"} and f.stat().st_size==pin["bytes"] and sha(f)==pin["sha256"]
                and pin["rows"]==summary["state_observations"][state],"exact shard pin")
        part=assoc.delivery.decode(f.read_bytes())
        require(set(part)=={"format_version","source_sha256","state","rows"} and part["format_version"]==1
                and part["source_sha256"]==meta["source_sha256"] and part["state"]==state and len(part["rows"])==pin["rows"]
                and all(isinstance(r,list) and len(r)==len(FIELDS) and r[1]==state for r in part["rows"]),"shard population")
        rows.extend(part["rows"]);total+=pin["bytes"]
    rows.sort(key=lambda r:r[0])
    require(total<=MAX_TOTAL and rows==expected_rows and summarize(rows,len(rows))==summary,"all source fields exact roundtrip")
    return {"status":"NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED","manifest_sha256":sha(mp),"shards":len(m["shards"]),
            "shard_bytes":total,"summary":summary,"source_observations":meta["source_observations"],
            "eligible_observations":len(rows),"held_observations":meta["held_observations"],
            "source_sha256":meta["source_sha256"],"projected_fields":list(FIELDS),
            "publisher_downloads":0,"azure_writes":0,"retained_public_rows":0,"public_promotion":False,
            "row_artifacts_uploaded":False,"scope":SCOPE}

def build(root):
    expected=proof();trusted=review.proof();old=assoc.enriched.proof();archive=assoc.pinned();prefixes=assoc.enriched.codes()
    code=assoc.type_code();dp=assoc.prior_delivery.pinned_delivery()
    assoc.a.run_key(os.environ);os.umask(0o077);store=assoc.enriched.storage.SourceAzure(os.environ)
    try:
        national=assoc.enriched.storage.national_manifest(store)
        rec=assoc.enriched.restore(store,national,root,old,prefixes)
        require(hashlib.sha256(assoc.a.encode(rec)).hexdigest()==archive["receipt_sha256"] and rec["files"]==archive["files"]
                and rec["source_sha256"]==archive["source_sha256"],"exact archived receipt")
        rows,summary=assoc.enriched.read(root/"restored-enriched.sqlite3",old,prefixes)
        require(summary==rec["summary"] and assoc.original.rows_digest(rows)==trusted["source_projection_sha256"],"exact source")
        ds=assoc.delivery.RegulatoryAzure(os.environ)
        try:
            restored=root/"delivery"
            require(assoc.delivery.restore(ds,dp["release"],restored)==dp["independent_restore"],"exact registry delivery")
        finally:ds.close()
        lookup=assoc.RegistryLookup(pack=restored/"web/cms-certification")
        pairs,actual=assoc.analyze(rows,lookup,89041,code)
        keys=("source_observations","ccn_qualification_counts","directory_association_states","registry_association_states",
              "joint_candidate_states","distinct_directory_candidates","distinct_registry_candidate_ordinals",
              "distinct_documented_source_identifiers","multi_context_source_identifiers","disclosure_eligibility_counts",
              "disclosure_eligibility_by_row_kind","disclosure_dispositions_sha256")
        require(all(actual[k]==trusted[k] for k in keys) and assoc.original.rows_digest(pairs)==trusted["candidate_rows_sha256"],"exact association replay")
        selected,result=review.project(rows,pairs)
        result.update(source_sha256=trusted["source_sha256"],source_projection_sha256=trusted["source_projection_sha256"],
                      association_rows_sha256=trusted["candidate_rows_sha256"],disclosure_dispositions_sha256=trusted["disclosure_dispositions_sha256"])
        require(result==expected and len(selected)==78509,"independent factual review parity")
        projected=project(selected);s=summarize(projected,78509)
        require(s["row_kinds"]==expected["row_kinds"] and s["disclosure_eligibility"]==expected["eligible_dispositions"],"retained scope")
        meta=metadata(expected);pack=root/"native-candidate"
        write_pack(pack,meta,projected,s);out=verify_pack(pack,meta,projected)
        assoc.enriched.ext.unchanged(store,national)
        return pack,out
    finally:store.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        with tempfile.TemporaryDirectory(prefix="hospice-native-factual-") as td:
            _,result=build(Path(td))
        with args.receipt.open("xb") as f:f.write(assoc.a.encode(result))
        print("FACILITYSIGNAL_HOSPICE_NATIVE_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"Hospice native candidate failed closed; no row values emitted.\n")
if __name__=="__main__":main()
