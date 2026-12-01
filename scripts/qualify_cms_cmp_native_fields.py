"""Read-only CMP index field and candidate-link qualification from private Blob.

The official CMS table lists historical institutional labels, action dates and
effective dates. Only aggregate diagnostics leave this run. No notice document
body, URL, individual name/contact field, amount or private record is published.
"""
import argparse
import json
import os
import re
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from pathlib import Path
import azure_national_archive as a
from build_combined import require, readonly
from scripts import archive_cms_cmp_notice_index as cmp
from scripts import archive_cms_hpt_enforcement as hpt
from scripts import qualify_cms_hpt_public_fields as public

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/cms_hpt_cmp_notice_index_receipt_20261201.json"
SCOPE=("Historical notice-index observations and document-reference mentions. "
       "Exact case/whitespace-normalized publisher label and unambiguous action date, "
       "CMP Notice category only, are corroboration candidates; not same-case or "
       "property identity, outstanding liability, current compliance, or appeal status. "
       "No PDF contents or monetary amounts. Under-review label remains literal; no "
       "removal of suffixes or name-only facility matching. Aggregate qualification only.")

def pinned():
    proof=json.loads(PIN.read_text())
    p,q=proof["archive"],proof["independent_readback"]
    rec=p["receipt"]
    require(p["status"]==q["status"]=="PASS" and rec==q["receipt"] and
            rec["key"]==cmp.KEY and rec["source_sha256"]==cmp.ACQUISITION_DIGEST and
            rec["summary"]["stored_rows"]==28 and rec["summary"]["action_date_mentions"]==29 and
            rec["summary"]["unresolved_document_references"]==2 and
            q["publisher_downloads"]==0 and q["independent_sqlite_reconciliation"] is True and
            rec["publisher"]["url"]==cmp.structural.URL and rec["public_promotion"] is False,
            "exact CMP source receipt")
    return rec

def label_key(label):
    return " ".join(label.split()).casefold()

def iso_day(value):
    return isinstance(value,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",value) is not None and date.fromisoformat(value).isoformat()==value

def analyze(rows, hpt_rows, expected_rows, expected_mentions):
    # HPT row tuples contain ordinal, label, action category, normalized date,
    # date state and independently verified directory candidates.
    hpt_rows=list(hpt_rows)
    groups=defaultdict(list);ambiguous_names=set();ordinal_set=set()
    for ordinal,label,category,day,state,candidates in hpt_rows:
        require(type(ordinal) is int and ordinal>0 and ordinal not in ordinal_set,"action identity")
        ordinal_set.add(ordinal)
        require(isinstance(label,str) and isinstance(candidates,list),"action shape")
        if category!="CMP Notice":continue
        if state=="ambiguous":
            require(day is None,"ambiguous date must remain missing")
            ambiguous_names.add(label_key(label));continue
        require(state in {"both_same","mdy_only"} and iso_day(day),"qualified action date")
        groups[(label_key(label),day)].append((ordinal,candidates))
    field_errors=Counter();reference_states=Counter();matches=Counter();indirect=Counter()
    observations=0;mentions=0;candidate_pairs=0;candidate_action_ordinals=set();ambiguous_name_only=0
    dates=Counter();effective_years=Counter();markers=0;multiple=0
    for ordinal,label,effective,marker,refs in rows:
        observations+=1
        require(ordinal==observations and type(marker) is int and marker in {0,1} and bool(refs),"notice identity")
        require(iso_day(effective),"effective date")
        reasons=public.unsafe_text_reasons(label)
        if reasons:field_errors.update(reasons)
        require(marker==int(bool(re.search(r"\bunder review\b",label,re.I))),"review marker")
        markers+=marker;multiple+=int(len(refs)>1);effective_years[effective[:4]]+=1
        for day,url,digest,refstate in refs:
            require(iso_day(day) and day>=effective and re.fullmatch(r"[a-f0-9]{64}",digest),"mention identity")
            require((refstate=="pdf_path_qualified" and url is not None and cmp.valid_url(url)==url)
                    or (refstate=="unresolved_non_pdf_suffix" and url is None),"reference status")
            mentions+=1;dates[day[:4]]+=1;reference_states[refstate]+=1
            key=label_key(label)
            candidates=groups.get((key,day),[])
            # Independent direct-scan oracle; ambiguous dates cannot participate.
            independent=[(i,links) for i,name,cat,d,st,links in hpt_rows
                         if cat=="CMP Notice" and st in {"both_same","mdy_only"}
                         and d==day and label_key(name)==key]
            require(candidates==independent,"independent exact candidate parity")
            match="none" if not candidates else "single" if len(candidates)==1 else "multiple"
            matches[match]+=1;candidate_pairs+=len(candidates);candidate_action_ordinals.update(i for i,_ in candidates)
            if not candidates and key in ambiguous_names:ambiguous_name_only+=1
            if len(candidates)==1 and len(candidates[0][1])==1:indirect["single_action_single_directory_candidate"]+=1
            elif len(candidates)==1:indirect["single_action_no_unique_directory_candidate"]+=1
            else:indirect["no_unique_action"]+=1
    require(observations==expected_rows and mentions==expected_mentions==sum(matches.values())==sum(reference_states.values())==sum(indirect.values()),"source population")
    return {"notice_index_rows":observations,"action_date_mentions":mentions,"under_review_marker_rows":markers,
            "multi_action_date_rows":multiple,"reference_states":dict(sorted(reference_states.items())),
            "action_date_mentions_by_year":dict(sorted(dates.items())),"effective_date_rows_by_year":dict(sorted(effective_years.items())),
            "name_field_domain_exceptions":dict(sorted(field_errors.items())),
            "exact_hpt_action_candidate_mentions":{k:matches[k] for k in ("none","single","multiple")},
            "exact_hpt_action_candidate_pairs":candidate_pairs,"distinct_matched_hpt_action_ordinals":len(candidate_action_ordinals),
            "unmatched_mentions_with_ambiguous_date_name_only":ambiguous_name_only,
            "indirect_directory_candidate_states":dict(sorted(indirect.items())),
            "confirmed_property_links":0,"pdfs_retrieved":0,"monetary_amounts_retained":0,"public_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh output")
        pin=pinned();hpin=public.pinned()
        a.run_key(os.environ);os.umask(0o077)
        store=cmp.storage.SourceAzure(os.environ)
        try:
            national=cmp.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cmp-native-qualification-") as td:
                root=Path(td);croot=root/"cmp";hroot=root/"hpt";croot.mkdir();hroot.mkdir()
                stage="cmp_readback"
                require(cmp.independent(store,national,croot,cmp.ACQUISITION_DIGEST)==pin,"CMP receipt parity")
                rows,summary=cmp.reconcile(croot/"restored.sqlite3")
                require(summary==pin["summary"],"CMP restored grain")
                stage="hpt_readback"
                directory=hpt.restore_directories(store,national,hroot)
                require(hpt.independent(store,national,hroot,public.SOURCE,directory)==hpin,"HPT receipt parity")
                with closing(readonly(hroot/"restored.sqlite3")) as db:
                    links=defaultdict(list)
                    for o,source,state,ccn in db.execute("SELECT ordinal,source,state,ccn FROM directory_candidates ORDER BY ordinal,source,state,ccn"):
                        links[o].append((source,state,ccn))
                    actions=[(o,n,c,d,s,links[o]) for o,n,c,d,s in db.execute(
                        "SELECT ordinal,hospital_name,action_category,action_date_iso,action_date_state FROM observations ORDER BY ordinal")]
                require(len(actions)==13355 and sum(x[2]=="CMP Notice" for x in actions)==29,"HPT source scope")
                stage="field_and_linkage_qualification"
                result=analyze(rows,actions,28,29)
                for k in ("notice_index_rows","action_date_mentions","under_review_marker_rows","multi_action_date_rows","action_date_mentions_by_year","effective_date_rows_by_year"):
                    require(result[k]==summary[k],"private summary parity")
                require(result["reference_states"]=={"pdf_path_qualified":27,"unresolved_non_pdf_suffix":2},"reference partition")
                result.update({"status":"BLOCKED_PUBLIC_FIELD_DOMAIN" if result["name_field_domain_exceptions"] else "FIELD_AND_LINKAGE_CANDIDATE_QUALIFIED",
                               "source_sha256":cmp.ACQUISITION_DIGEST,"hpt_source_sha256":public.SOURCE,
                               "publisher_downloads":0,"azure_writes":0,"retained_public_rows":0,
                               "scope":SCOPE,"source_use_review":"factual institutional fields only; public projection and delivery qualification separate"})
                cmp.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("FACILITYSIGNAL_CMP_NATIVE_QUALIFICATION",json.dumps(result,sort_keys=True),flush=True)
        require(result["status"]=="FIELD_AND_LINKAGE_CANDIDATE_QUALIFIED","field domain qualification")
    except Exception:
        p.exit(1,f"CMP native qualification stopped at {stage}; no private values emitted.\n")

if __name__=="__main__":main()
