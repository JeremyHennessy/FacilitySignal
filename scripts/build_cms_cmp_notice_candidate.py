"""Build an allowlisted CMP notice-index delivery candidate from exact private Blob.

No publisher retrieval, document URLs or bodies, inferred penalty amounts,
current status, confirmed facility identities, or Azure writes. The candidate
must be archived/restored by the existing regulatory delivery contract before
native application integration.
"""
import argparse
import hashlib
import json
import os
import re
import tempfile
from collections import Counter
from pathlib import Path
import azure_national_archive as a
from build_combined import require, sha
from scripts import qualify_cms_cmp_native_fields as qual
from scripts import archive_cms_cmp_notice_index as cmp
from scripts import qualify_cms_hpt_public_fields as hpt

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/"research/cms_cmp_native_qualification_20261201.json"
HPT_MANIFEST="75ca8a0f0a14998a4561424f10b9eb0c4cd24f2926bff39decf450ed9d545c2d"
SCOPE=qual.SCOPE.replace("Aggregate qualification only.","Qualified factual notice-index projection; no public document URLs or bodies.")
FIELDS=["source_ordinal","reported_hospital_label","effective_date","under_review_marker","action_references"]
REF_FIELDS=["action_date","reference_state","hpt_action_candidate_ordinals","indirect_directory_candidate"]
REF_STATES={"pdf_path_qualified","unresolved_non_pdf_suffix"}

def proof_pin():
    proof=json.loads(PROOF.read_text())
    x=proof["result"]
    require(proof["run"]==46768711793 and proof["job"]==143076472583 and
            x["status"]=="FIELD_AND_LINKAGE_CANDIDATE_QUALIFIED" and
            x["source_sha256"]==cmp.ACQUISITION_DIGEST and x["hpt_source_sha256"]==hpt.SOURCE and
            x["notice_index_rows"]==28 and x["action_date_mentions"]==29 and
            x["reference_states"]=={"pdf_path_qualified":27,"unresolved_non_pdf_suffix":2} and
            not x["name_field_domain_exceptions"] and x["confirmed_property_links"]==0 and
            x["retained_public_rows"]==x["azure_writes"]==x["publisher_downloads"]==0,
            "native field qualification receipt")
    return x

def source_meta(rec):
    p=rec["publisher"]
    return {"source_id":"FS-169","source_key":cmp.KEY,"source_sha256":rec["source_sha256"],
            "source_url":p["url"],"source_capture":p["retrieved_at"],"publisher_page_modified":p["publisher_page_modified"],
            "native_qualification_run":46768711793,"hpt_source_sha256":hpt.SOURCE,
            "hpt_manifest_sha256":HPT_MANIFEST,"fields":FIELDS,"reference_fields":REF_FIELDS,
            "source_use_scope":"Factual institutional labels, dates and source reference states only. No document content or URLs."}

def load_hpt():
    root=ROOT/"web/cms-hpt-enforcement";mp=root/"manifest.json"
    require(sha(mp)==HPT_MANIFEST,"exact HPT manifest")
    rec=hpt.pinned();directory,states=hpt.public_directories()
    hpt.verify_pack(root,hpt.source_meta(rec),rec["summary"],directory,states,hpt.hpt.EXPECTED)
    m=json.loads(mp.read_text());out=[]
    for state in sorted(m["shards"]):
        for row in json.loads((root/"shards"/(state+".json")).read_text())["rows"]:
            if row[9]=="CMP Notice":
                out.append((row[0],row[3],row[9],row[10],row[11],row[13]))
    out.sort(key=lambda r:r[0])
    require(len(out)==29 and len({r[0] for r in out})==29,"HPT CMP observations")
    return out

def action_candidates(label,day,actions):
    key=qual.label_key(label)
    hits=[r for r in actions if r[2]=="CMP Notice" and r[4] in {"both_same","mdy_only"} and
          r[3]==day and qual.label_key(r[1])==key]
    ids=sorted(r[0] for r in hits)
    candidate=hits[0][5][0] if len(hits)==1 and len(hits[0][5])==1 else None
    return ids,list(candidate) if candidate is not None else None

def project(rows,actions):
    return [[ordinal,label,effective,marker,[[day,state,*action_candidates(label,day,actions)] for day,_url,_digest,state in refs]]
            for ordinal,label,effective,marker,refs in rows]

def validate_records(rows,actions,expected):
    refs=Counter();match=Counter();directory=Counter();years=Counter();effective_years=Counter()
    mentions=0;markers=0;multi=0;pair_count=0;matched=set();ambiguous_name_only=0
    for i,row in enumerate(rows,1):
        require(type(row) is list and len(row)==5,"notice row width")
        ordinal,label,effective,marker,actions_list=row
        require(type(ordinal) is int and ordinal==i and isinstance(label,str) and len(label)<=300 and
                not hpt.unsafe_text(label) and qual.iso_day(effective) and type(marker) is int and
                marker in {0,1} and marker==int(bool(re.search(r"\bunder review\b",label,re.I))) and
                isinstance(actions_list,list) and 0<len(actions_list)<=2,"notice public fields")
        markers+=marker;multi+=int(len(actions_list)>1);effective_years[effective[:4]]+=1
        for ref in actions_list:
            require(type(ref) is list and len(ref)==4,"mention width")
            day,state,ids,candidate=ref
            require(qual.iso_day(day) and day>=effective and state in REF_STATES,"public reference fields")
            expected_ids,expected_candidate=action_candidates(label,day,actions)
            require(ids==expected_ids and candidate==expected_candidate,"exact candidate parity")
            mentions+=1;refs[state]+=1;years[day[:4]]+=1;pair_count+=len(ids);matched.update(ids)
            match["none" if not ids else "single" if len(ids)==1 else "multiple"]+=1
            if not ids and any(r[2]=="CMP Notice" and r[4]=="ambiguous" and qual.label_key(r[1])==qual.label_key(label) for r in actions):
                ambiguous_name_only+=1
            directory["single_action_single_directory_candidate" if candidate is not None else
                      "single_action_no_unique_directory_candidate" if len(ids)==1 else "no_unique_action"]+=1
    result={"notice_index_rows":len(rows),"action_date_mentions":mentions,
            "under_review_marker_rows":markers,"multi_action_date_rows":multi,
            "reference_states":dict(sorted(refs.items())),
            "action_date_mentions_by_year":dict(sorted(years.items())),"effective_date_rows_by_year":dict(sorted(effective_years.items())),
            "exact_hpt_action_candidate_mentions":{k:match[k] for k in ("none","single","multiple")},
            "exact_hpt_action_candidate_pairs":pair_count,"distinct_matched_hpt_action_ordinals":len(matched),
            "unmatched_mentions_with_ambiguous_date_name_only":ambiguous_name_only,
            "indirect_directory_candidate_states":dict(sorted(directory.items())),"confirmed_property_links":0,
            "pdfs_retrieved":0,"monetary_amounts_retained":0}
    require(all(expected[k]==v for k,v in result.items()),"independent qualified summary parity")
    return result

def write_pack(root,meta,records,summary):
    require(not root.exists(),"fresh pack")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    raw=a.encode({"format_version":1,"source_sha256":meta["source_sha256"],"rows":records})
    require(0<len(raw)<=1024*1024,"notice pack bound")
    (root/"shards/notices.json").write_bytes(raw)
    manifest={"format_version":1,"source":meta,"scope":SCOPE,"summary":summary,
              "shards":{"notices":{"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"rows":len(records)}}}
    (root/"manifest.json").write_bytes(a.encode(manifest))

def verify_pack(root,meta,actions,expected):
    mp=root/"manifest.json";sd=root/"shards";sp=sd/"notices.json"
    require(root.is_dir() and not root.is_symlink() and {x.name for x in root.iterdir()}=={"manifest.json","shards"} and
            sd.is_dir() and not sd.is_symlink() and {x.name for x in sd.iterdir()}=={"notices.json"} and
            all(x.is_file() and not x.is_symlink() and 0<x.stat().st_size<=1024*1024 for x in (mp,sp)),"notice pack scope")
    m=json.loads(mp.read_text());sh=json.loads(sp.read_text())
    require(set(m)=={"format_version","source","scope","summary","shards"} and m["format_version"]==1 and m["source"]==meta and
            m["scope"]==SCOPE and set(m["shards"])=={"notices"} and
            m["shards"]["notices"]=={"bytes":sp.stat().st_size,"sha256":sha(sp),"rows":len(sh["rows"])},"notice manifest parity")
    require(set(sh)=={"format_version","source_sha256","rows"} and sh["format_version"]==1 and sh["source_sha256"]==meta["source_sha256"],"notice shard contract")
    summary=validate_records(sh["rows"],actions,expected)
    require(summary==m["summary"],"notice manifest summary")
    return {"status":"PASS","manifest_sha256":sha(mp),"source_sha256":meta["source_sha256"],
            "source_rows":len(sh["rows"]),"shards":1,"summary":summary,"publisher_downloads":0,
            "azure_writes":0,"public_app_deployed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build",type=Path);mode.add_argument("--verify",type=Path)
    p.add_argument("--receipt",type=Path);args=p.parse_args()
    stage="preflight"
    try:
        rec=qual.pinned();expected=proof_pin();meta=source_meta(rec)
        stage="hpt_qualified_pack"
        actions=load_hpt()
        if args.verify:
            require(args.receipt is None,"verify only")
            out=verify_pack(args.verify,meta,actions,expected)
            print("CMP_NOTICE_CANDIDATE_RECHECK",json.dumps(out,sort_keys=True),flush=True);return
        require(args.receipt is not None and not args.receipt.exists() and not args.build.exists(),"fresh outputs")
        a.run_key(os.environ);os.umask(0o077)
        store=cmp.storage.SourceAzure(os.environ)
        try:
            national=cmp.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cmp-public-projection-") as td:
                root=Path(td);stage="private_index_readback"
                require(cmp.independent(store,national,root,cmp.ACQUISITION_DIGEST)==rec,"exact CMP archive")
                rows,summary=cmp.reconcile(root/"restored.sqlite3");require(summary==rec["summary"],"private source parity")
                stage="candidate_projection"
                records=project(rows,actions);result=validate_records(records,actions,expected)
                write_pack(args.build,meta,records,result)
                out=verify_pack(args.build,meta,actions,expected)
                cmp.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(out))
        print("CMP_NOTICE_CANDIDATE_BUILD",json.dumps(out,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"CMP notice candidate stopped at {stage}; no private source values emitted.\n")

if __name__=="__main__":main()
