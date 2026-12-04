"""FS-025: bounded recovery qualification for omitted ASC regulatory fields.

One official public workbook edition; no retained rows, raw file, names, addresses,
narratives or private writes. Unknown structured category literals remain digest-only.
Never substitute the current edition for the earlier reduced archive.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import tempfile
import zipfile
import openpyxl
from build_combined import require
from scripts import qualify_qcor_provider as q
from scripts.qualify_qcor_expansion import Links
from urllib.parse import urljoin
from urllib.request import build_opener, HTTPRedirectHandler, Request
from scripts.qualify_cms_public_notices import STATES

ROOT=Path(__file__).resolve().parents[1]
URL="https://qcor.cms.gov/downloadASC2567"
REPORT="https://qcor.cms.gov/ASC_2567_Reports"
OLD_SHA="87be909585e91ce0c2bf97586944e79eb640fc338dab5b7d54b9bc8c93be9bbb"
HEADER=("CCN","Facility Name","Street Address","City","State/Territory","ZIP","CMS Region","Survey Event ID","Survey Date","Survey Type","Deficiency Tag","Deficiency Description","Deficiency Tag Type","Statement of Deficiency Text (Part 1)","Statement of Deficiency Text (Part 2)","Statement of Deficiency Text (Part 3)","Statement of Deficiency Text (Part 4)")
MAX_BYTES=100_000_000
MAX_EXPANDED=1_000_000_000
MAX_ROWS=250_000
# Recognized literal markers only. Unknown values are counted, not emitted.
SURVEY_TYPES={"standard","complaint","initial","recertification","follow-up","follow up","validation","federal monitoring","life safety code","n/a"}
TAG_TYPES={"memo","standard","condition","requirement","element","n/a"}
FIELDS=("source_ordinal","reported_ccn","survey_event","survey_date","reported_state","state_status","survey_type","survey_type_status","deficiency_tag","tag_type","tag_type_status","row_kind","enriched_row_kind")

def encoded(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()

def category(v,allowed):
    if v is None or v=="":return None,"missing"
    if isinstance(v,str) and v.strip().casefold() in allowed:return v,"recognized_literal"
    return None,"unqualified_literal"

def state(v):
    if v is None or v=="":return None,"missing"
    if isinstance(v,str) and v.strip() in STATES:return v.strip(),"qualified_postal_code"
    return None,"unqualified_literal"

def qualify(path,consume=None):
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(book.worksheets)==1,"sheet count")
        sheet=book.worksheets[0];sheet.reset_dimensions()
        rows=iter(sheet.iter_rows(values_only=True));header=tuple(next(rows,()))
        require(header==HEADER,"exact historical header contract")
        mapping=q.map_header(header)
        kinds=Counter();enriched_kinds=Counter();states=Counter();state_status=Counter();survey=Counter();survey_status=Counter();tags=Counter();tag_status=Counter();desc=Counter()
        providers=set();events=set();tagged=set();contexts=set();desc_hashes=set();unknown=Counter();dates=[]
        projected=hashlib.sha256();reduced=hashlib.sha256();n=blank=0
        for ordinal,row in enumerate(rows,2):
            require(ordinal<=MAX_ROWS+1 and len(row)<=len(HEADER),"row or column bound")
            if not any(v is not None and v!="" for v in row):
                blank+=1;continue
            row=tuple(row)+(None,)*(len(HEADER)-len(row))
            ccn,event,day,kind=q.classify(row,mapping,"asc")
            st,ss=state(row[4]);typ,ts=category(row[9],SURVEY_TYPES);tt,tts=category(row[12],TAG_TYPES)
            tag=None if row[10] is None or row[10]=="" else str(row[10]).strip().upper()
            require(tag is None or re.fullmatch(r"[A-Z][0-9]{4}",tag),"ASC tag domain")
            # The description remains unqualified for retention. Count only shape
            # and digest cardinality, never emit raw labels or descriptions.
            v=row[11]
            if v is None or v=="":desc["missing"]+=1
            elif isinstance(v,str) and 0<len(v.strip())<=120 and not any(ord(x)<32 for x in v.strip()):
                desc["bounded_text"]+=1;desc_hashes.add(hashlib.sha256(v.strip().encode()).hexdigest())
            else:desc["unqualified_literal"]+=1
            require(len(desc_hashes)<=5000,"description vocabulary bound")
            for name,val,status in (("survey_type",row[9],ts),("tag_type",row[12],tts),("reported_state",row[4],ss)):
                if status=="unqualified_literal":unknown[name]+=1
            kinds[kind]+=1
            # Legacy grain is retained; unknown or conflicting types
            # are not confirmed deficiency findings.
            enriched_kind=("unresolved_tag_kind" if tts=="unqualified_literal" or (tag and tts=="missing")
                           else "memo" if tt is not None and tt.casefold()=="memo" and tag is not None and tag.endswith("0000")
                           else "unresolved_tag_kind" if tag and (tag.endswith("0000") or (tt is not None and tt.casefold()=="memo"))
                           else "nonmemo_tag" if tag and tt is not None and tt.casefold() in {"standard","condition","requirement","element"}
                           else "no_tag_reported" if tag is None and tts=="missing" else "unresolved_tag_kind")
            enriched_kinds[enriched_kind]+=1
            state_status[ss]+=1;survey_status[ts]+=1;tag_status[tts]+=1
            if st is not None:states[st]+=1;contexts.add((ccn,st))
            if typ is not None:survey[typ]+=1
            if tt is not None:tags[tt]+=1
            providers.add(ccn);key=(ccn,event,day);events.add(key);dates.append(day)
            if kind=="nonmemo_tag":tagged.add(key)
            factual=[ordinal,ccn,event,day,st,ss,typ,ts,tag,tt,tts,kind,enriched_kind]
            projected.update(encoded(factual)+b"\n")
            if consume is not None:consume(tuple(factual))
            reduced.update(encoded([ordinal,ccn,event,day,kind])+b"\n")
            n+=1
        require(n>0 and sum(kinds.values())==sum(enriched_kinds.values())==sum(state_status.values())==sum(survey_status.values())==sum(tag_status.values())==sum(desc.values())==n,"population reconciliation")
        return {"status":"FIELD_RECOVERY_QUALIFIED","source_id":"FS-025","historical_archive_sha256":OLD_SHA,"header":list(HEADER),"source_observations":n,"blank_rows":blank,"distinct_provider_keys":len(providers),"distinct_reported_ccn_state_contexts":len(contexts),"source_scoped_event_keys":len(events),"event_keys_with_nonmemo_tags":len(tagged),"event_keys_without_nonmemo_tags":len(events-tagged),"survey_date_min":min(dates),"survey_date_max":max(dates),"row_kinds":dict(kinds),"enriched_row_kinds":dict(enriched_kinds),"reported_state_counts":dict(states),"state_status":dict(state_status),"recognized_survey_types":dict(survey),"survey_type_status":dict(survey_status),"recognized_tag_types":dict(tags),"tag_type_status":dict(tag_status),"unqualified_literal_counts":dict(unknown),"description_shape_counts":dict(desc),"bounded_description_digest_cardinality":len(desc_hashes),"projected_fields":list(FIELDS),"projected_rows_sha256":projected.hexdigest(),"reduced_rows_sha256":reduced.hexdigest(),"correction_fields_present":False,"names_addresses_narratives_retained":0,"retained_row_level_records":0,"confirmed_provider_links":0,"confirmed_property_links":0,"azure_writes":0,"public_promotion":False,"scope":"Current retrieved structured ASC edition only; source event and tag rows not distinct inspections or current compliance. Unknown category values suppressed. Generic descriptions profiled, not qualified for retention. No correction dates or plans in exact header."}
    finally:book.close()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def request(url,accept):
    require(url in {REPORT,URL},"unapproved URL")
    return build_opener(NoRedirect()).open(Request(url,headers={"Accept":accept,"User-Agent":"FacilitySignal source qualification"}),timeout=180)

def resolve_download(html):
    parser=Links();parser.feed(html)
    matches={urljoin(REPORT,href) for href,caption in parser.links
             if caption.casefold()=="download full asc 2567 dataset (excel/xlsx)"}
    require(matches=={URL},"missing, changed or ambiguous ASC workbook link")
    return URL

def validate_prior(root=ROOT):
    lock=json.loads((root/"research/expanded_source_lock_20261126.json").read_text())
    rec=json.loads((root/"research/azure_extension_recovery_pin_20261126.json").read_text())
    rows=[x for x in lock["expanded_sources"] if x["source_id"]=="FS-025"]
    v=rec["source_log_results"]["FS-025"]
    require(len(rows)==1 and rows[0]["sha256"]==OLD_SHA and rows[0]["url"]==URL
            and rows[0]["qualified_rows"]==61443 and v["source_sha256"]==OLD_SHA
            and v["rows"]==61443 and v["source_event_keys"]==13755,"prior reduced ASC edition identity")

def acquire(path):
    with request(REPORT,"text/html") as r:
        require(r.geturl()==REPORT and r.status==200,"report response")
        html=r.read(5_000_001);require(0<len(html)<=5_000_000,"report bound")
    require(resolve_download(html.decode("utf-8",errors="strict"))==URL,"workbook URL drift")
    size=0;h=hashlib.sha256()
    with request(URL,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") as r,path.open("xb") as f:
        require(r.geturl()==URL and r.status==200,"source URL drift")
        while chunk:=r.read(1024*1024):
            size+=len(chunk);require(size<=MAX_BYTES,"download bound");h.update(chunk);f.write(chunk)
        meta={"url":URL,"report_url":REPORT,"bytes":size,"sha256":h.hexdigest(),"retrieved_at":datetime.now(timezone.utc).isoformat(),"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified")}
    with zipfile.ZipFile(path) as z:
        items=z.infolist();names=[x.filename for x in items]
        require(len(items)<=2000 and len(names)==len(set(names)) and sum(x.file_size for x in items)<=MAX_EXPANDED and "xl/workbook.xml" in names,"workbook inventory bound")
        require(all(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n for n in names) and all(not x.flag_bits&1 for x in items),"unsafe ZIP members")
        require(not any("vbaproject" in n.lower() or n.lower().startswith("xl/externallinks/") for n in names),"active or external content")
    return meta

def main():
    p=argparse.ArgumentParser();p.add_argument("--audit",type=Path,required=True);args=p.parse_args()
    require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT),"external fresh audit required")
    stage="prior_edition_validation"
    try:
        validate_prior();stage="publisher_transport"
        with tempfile.TemporaryDirectory(prefix="qcor-asc-fields-") as td:
            path=Path(td)/"source.xlsx";meta=acquire(path);stage="field_qualification";result=qualify(path)
        result.update(source=meta,same_historical_workbook=meta["sha256"]==OLD_SHA,publisher_downloads=1,reuse_review="pending")
        with args.audit.open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
        print("FACILITYSIGNAL_ASC_FIELD_RECOVERY",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"ASC field recovery stopped at {stage}; no source values emitted.\n")
if __name__=="__main__":main()
