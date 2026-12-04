"""FS-032: bounded recovery qualification for omitted HHA regulatory fields.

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
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin,urlsplit,unquote,quote
import urllib.request
import zipfile
import openpyxl
from build_combined import require
from scripts import qualify_qcor_expansion as q
from scripts.qualify_cms_public_notices import STATES

ROOT=Path(__file__).resolve().parents[1]
URL="https://qcor.cms.gov/downloadHHA2567"  # Immutable historical acquisition URL.
CURRENT_PATH="/documents/HHA Survey Reports - Oct 2021 through Sep 2026.xlsx"
CURRENT_URL="https://qcor.cms.gov"+quote(CURRENT_PATH,safe="/")
LINK_PIN=ROOT/"research/qcor_hha_report_link_receipt_20261203.json"
REPORT="https://qcor.cms.gov/HHA_2567_Reports"
OLD_SHA="a494dbdc6b25d3e96eceb3267494b950a3093ae6cc2d3fa37e700d37c1513ef9"
HEADER=("CCN","Facility Name","Street Address","City","State/Territory","ZIP","CMS Region","Survey Event ID","Survey Date","Survey Type","Deficiency Tag","Deficiency Description","Deficiency Tag Type","Statement of Deficiency Text (Part 1)","Statement of Deficiency Text (Part 2)","Statement of Deficiency Text (Part 3)","Statement of Deficiency Text (Part 4)")
MAX_BYTES=100_000_000
MAX_EXPANDED=1_400_000_000
MAX_ROWS=150_000
# Recognized literal markers only. Unknown values are counted, not emitted.
SURVEY_TYPES={"standard","complaint","initial","recertification","follow-up","follow up","validation","federal monitoring","life safety code","n/a","initial certification","reaccreditation","full accreditation","focused infection control","sample validation","other-fed"}
TAG_TYPES={"memo","standard","condition","requirement","element","n/a"}
FIELDS=("source_ordinal","reported_ccn","survey_event","survey_date","reported_state","state_status","survey_type","survey_type_status","deficiency_tag","tag_type","tag_type_status","row_kind")

def validate_prior(root=ROOT):
    lock=json.loads((root/"research/expanded_source_lock_20261126.json").read_text())
    rec=json.loads((root/"research/azure_extension_recovery_pin_20261126.json").read_text())
    cov=json.loads((root/"research/coverage_status.json").read_text())
    p=[v for v in lock["expanded_sources"] if v["source_id"]=="FS-032"]
    v=rec["source_log_results"]["FS-032"]
    a=cov["qcor_expansion_qualified_baselines"]["hha"]["audit"]
    require(len(p)==1 and p[0]["key"]=="qcor-hha" and p[0]["url"]==URL and p[0]["sha256"]==OLD_SHA
            and p[0]["bytes"]==66138272 and p[0]["qualified_rows"]==95789
            and v["source_sha256"]==OLD_SHA and v["rows"]==95789 and v["source_event_keys"]==21637
            and a["source"]["sha256"]==OLD_SHA and tuple(a["header"])==HEADER and a["stored_rows"]==95789,
            "exact previous reduced HHA edition evidence")
    return {"source_sha256":OLD_SHA,"rows":95789,"distinct_provider_keys":8593,"source_scoped_event_keys":21637}

def encoded(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()

def category(v,allowed):
    if v is None or v=="":return None,"missing"
    if isinstance(v,str) and v==v.strip() and v.casefold() in allowed:return v,"recognized_literal"
    return None,"unqualified_literal"

def state(v):
    if v is None or v=="":return None,"missing"
    if isinstance(v,str) and v in STATES:return v,"qualified_postal_code"
    return None,"unqualified_literal"

def qualify(path,consume=None):
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(book.worksheets)==1,"sheet count")
        sheet=book.worksheets[0];sheet.reset_dimensions()
        rows=iter(sheet.iter_rows(values_only=True));header=tuple(next(rows,()))
        require(header==HEADER,"exact historical header contract")
        mapping=q.map_header(header)
        kinds=Counter();states=Counter();state_status=Counter();survey=Counter();survey_status=Counter();tags=Counter();tag_status=Counter();desc=Counter()
        providers=set();events=set();tagged=set();contexts=set();desc_hashes=set();unknown=Counter();dates=[]
        projected=hashlib.sha256();reduced=hashlib.sha256();n=blank=0
        for ordinal,row in enumerate(rows,2):
            require(ordinal<=MAX_ROWS+1 and len(row)<=len(HEADER),"row or column bound")
            if not any(v is not None and v!="" for v in row):
                blank+=1;continue
            row=tuple(row)+(None,)*(len(HEADER)-len(row))
            ccn,event,day,kind=q.classify(row,mapping,"hha")
            st,ss=state(row[4]);typ,ts=category(row[9],SURVEY_TYPES);tt,tts=category(row[12],TAG_TYPES)
            tag=None if row[10] is None or row[10]=="" else str(row[10]).strip().upper()
            require(tag is None or re.fullmatch(r"[A-Z][0-9]{4}",tag),"HHA tag domain")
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
            kinds[kind]+=1;state_status[ss]+=1;survey_status[ts]+=1;tag_status[tts]+=1
            if st is not None:states[st]+=1;contexts.add((ccn,st))
            if typ is not None:survey[typ]+=1
            if tt is not None:tags[tt]+=1
            providers.add(ccn);key=(ccn,event,day);events.add(key);dates.append(day)
            if kind=="nonmemo_tag":tagged.add(key)
            factual=[ordinal,ccn,event,day,st,ss,typ,ts,tag,tt,tts,kind]
            projected.update(encoded(factual)+b"\n")
            if consume is not None:consume(tuple(factual))
            reduced.update(encoded([ordinal,ccn,event,day,kind])+b"\n")
            n+=1
        require(n>0 and sum(kinds.values())==sum(state_status.values())==sum(survey_status.values())==sum(tag_status.values())==sum(desc.values())==n,"population reconciliation")
        return {"status":"FIELD_RECOVERY_QUALIFIED","source_id":"FS-032","historical_archive_sha256":OLD_SHA,"header":list(HEADER),"source_observations":n,"blank_rows":blank,"distinct_provider_keys":len(providers),"distinct_reported_ccn_state_contexts":len(contexts),"source_scoped_event_keys":len(events),"event_keys_with_nonmemo_tags":len(tagged),"event_keys_without_nonmemo_tags":len(events-tagged),"survey_date_min":min(dates),"survey_date_max":max(dates),"row_kinds":dict(kinds),"reported_state_counts":dict(states),"state_status":dict(state_status),"recognized_survey_types":dict(survey),"survey_type_status":dict(survey_status),"recognized_tag_types":dict(tags),"tag_type_status":dict(tag_status),"unqualified_literal_counts":dict(unknown),"description_shape_counts":dict(desc),"bounded_description_digest_cardinality":len(desc_hashes),"projected_fields":list(FIELDS),"projected_rows_sha256":projected.hexdigest(),"reduced_rows_sha256":reduced.hexdigest(),"correction_fields_present":False,"survey_authority_field_present":False,"immediate_jeopardy_field_present":False,"names_addresses_narratives_retained":0,"retained_row_level_records":0,"confirmed_provider_links":0,"confirmed_property_links":0,"azure_writes":0,"public_promotion":False,"scope":"Current retrieved structured HHA edition only; source event and tag rows not distinct inspections or current compliance. Unknown category values suppressed. Generic descriptions profiled, not qualified for retention. No survey-authority, immediate-jeopardy, correction dates or plan fields in exact header. Do not infer State Agency versus AO from survey type; separate release qualification required."}
    finally:book.close()

def current_download(html):
    """Admit only the exact independently reviewed current same-origin static path."""
    candidates=link_metadata(html)
    matches=[c for c in candidates if c["caption_exact_contract"]]
    require(len(matches)==1,"unique official HHA link")
    c=matches[0]
    require(c["static_xlsx_path"] and c["same_https_origin"] and not c["has_query"] and not c["has_fragment"]
            and c["bounded_path"] is not None and unquote(c["bounded_path"],errors="strict")==CURRENT_PATH,
            "current official workbook path mismatch")
    return CURRENT_URL

def validate_current_link_pin():
    p=json.loads(LINK_PIN.read_text())
    require(p["status"]=="PASS_LINK_METADATA_ONLY" and p["current_path"]==CURRENT_PATH and p["current_url"]==CURRENT_URL
            and p["report_url"]==REPORT and p["report_sha256"]=="df04d7f288e1c4756930b283382129e22661d434ed1fd83e95071fd7e1e33979"
            and p["metadata_workflow_run"]==47198686734 and p["workbook_requests"]==0
            and p["independent_artifact_byte_rehash"] is True and p["public_promotion"] is False,"exact link evidence")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        raise HTTPError(req.full_url,code,"Workbook redirect not authorized",headers,None)

def acquire(path,progress):
    validate_current_link_pin()
    progress["stage"]="report_request"
    progress["report_requests"]+=1
    with q.request(REPORT,"text/html") as r:
        require(r.geturl()==REPORT,"report URL drift")
        html=r.read(q.MAX_PAGE+1);require(0<len(html)<=q.MAX_PAGE,"report bound")
    progress["stage"]="official_link_contract"
    require(current_download(html.decode("utf-8",errors="strict"))==CURRENT_URL,"workbook URL drift")
    progress["stage"]="workbook_request";progress["workbook_requests"]+=1
    size=0;h=hashlib.sha256()
    req=urllib.request.Request(CURRENT_URL,headers={"User-Agent":"FacilitySignal-development/0.1","Accept":"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=180) as r,path.open("xb") as f:
        require(r.geturl()==CURRENT_URL,"source URL drift")
        progress["stage"]="workbook_body";progress["http_status"]=r.status
        while chunk:=r.read(1024*1024):
            size+=len(chunk);require(size<=MAX_BYTES,"download bound");h.update(chunk);f.write(chunk)
        meta={"url":CURRENT_URL,"report_url":REPORT,"bytes":size,"sha256":h.hexdigest(),"retrieved_at":datetime.now(timezone.utc).isoformat(),"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified")}
    progress["stage"]="workbook_zip_contract"
    with zipfile.ZipFile(path) as z:
        items=z.infolist();names=[x.filename for x in items]
        require(len(items)<=2000 and len(names)==len(set(names)) and sum(x.file_size for x in items)<=MAX_EXPANDED and "xl/workbook.xml" in names,"workbook inventory bound")
        require(all(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n for n in names) and all(not x.flag_bits&1 for x in items),"unsafe ZIP members")
        require(not any("vbaProject" in n or n.startswith("xl/externalLinks/") for n in names),"active or external content")
    return meta

def link_metadata(html):
    """Bounded non-row link facts only, no queries or arbitrary URL text."""
    parser=q.Links();parser.feed(html)
    candidates=[]
    for href,caption in parser.links:
        if not ("download" in caption.casefold() and ("hha" in caption.casefold() or "2567" in caption.casefold())):
            continue
        require(len(candidates)<20,"bounded link candidate count")
        parts=urlsplit(urljoin(REPORT,href))
        raw_path=unquote(urlsplit(href).path,errors="strict")
        raw_path_safe=all(segment not in (".","..") for segment in raw_path.split("/"))
        decoded=unquote(parts.path,errors="strict")
        safe_path=parts.path if re.fullmatch(r"/[A-Za-z0-9_-]{1,100}/?",parts.path) else None
        # Only publish the exact bounded path for a static official XLSX link;
        # never include arbitrary URL queries, external origins or record keys.
        static_xlsx=raw_path_safe and parts.scheme=="https" and parts.netloc=="qcor.cms.gov" and not parts.query and not parts.fragment and len(parts.path)<=300 and bool(re.fullmatch(r"/(?:[A-Za-z0-9 _().-]+/)*[A-Za-z0-9 _().-]+\.xlsx",decoded,re.I)) and all(segment not in (".","..") for segment in decoded.split("/"))
        if static_xlsx:safe_path=parts.path
        candidates.append({"caption_exact_contract":bool(re.fullmatch(r"Download full HHA 2567 dataset\s*\(Excel/XLSX\)",caption,re.I)),
            "caption_has_hha":"hha" in caption.casefold(),"caption_has_2567":"2567" in caption,
            "caption_length":len(caption),"same_https_origin":parts.scheme=="https" and parts.netloc=="qcor.cms.gov",
            "bounded_path":safe_path if parts.netloc=="qcor.cms.gov" else None,
            "has_query":bool(parts.query),"has_fragment":bool(parts.fragment),"static_xlsx_path":bool(static_xlsx),
            "path_segments":len([x for x in parts.path.split("/") if x]),"path_length":len(parts.path),"path_sha256":hashlib.sha256(parts.path.encode()).hexdigest(),
            "exact_expected_url":urljoin(REPORT,href)==URL})
    return candidates

def report_diagnostic():
    """One publisher report-page request only. Never open the workbook link."""
    out={"format_version":1,"source_id":"FS-032","scope":"Report metadata only, no workbook requests or row retention",
         "report_url":REPORT,"expected_workbook_url":URL,"publisher_report_requests":1,
         "publisher_workbook_requests":0,"azure_writes":0,"public_promotion":False}
    stage="report_request"
    try:
        with q.request(REPORT,"text/html") as response:
            out["http_status"]=response.status
            out["exact_report_url"]=response.geturl()==REPORT
            require(out["exact_report_url"],"report URL drift")
            stage="report_body"
            raw=response.read(q.MAX_PAGE+1)
            out["report_bytes_read"]=len(raw)
            out["report_content_type"]=response.headers.get_content_type()
            require(0<len(raw)<=q.MAX_PAGE,"report bound")
        stage="official_link_contract"
        out["report_sha256"]=hashlib.sha256(raw).hexdigest()
        html=raw.decode("utf-8",errors="strict")
        out["download_link_candidates"]=link_metadata(html)
        link=q.resolve_download(html,"hha")
        out["exact_workbook_link"]=link==URL
        require(out["exact_workbook_link"],"workbook URL drift")
        out["status"]="REPORT_LINK_VERIFIED"
    except HTTPError as exc:
        out.update(status="REPORT_HTTP_FAILURE",failed_stage=stage,http_status=exc.code,
                   retry_permitted=False if exc.code in (401,403,429) else None)
    except URLError:
        out.update(status="REPORT_NETWORK_FAILURE",failed_stage=stage)
    except (TimeoutError,OSError):
        out.update(status="REPORT_TRANSPORT_FAILURE",failed_stage=stage)
    except (ValueError,UnicodeError):
        out.update(status="REPORT_CONTRACT_FAILURE",failed_stage=stage)
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument("--audit",type=Path,required=True);p.add_argument("--report-only",action="store_true");args=p.parse_args()
    require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT),"external fresh audit required")
    progress={"stage":"prior_source_pin","report_requests":0,"workbook_requests":0}
    try:
        validate_prior()
        if args.report_only:
            result=report_diagnostic()
            with args.audit.open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
            print("FACILITYSIGNAL_HHA_REPORT_DIAGNOSTIC",json.dumps(result,sort_keys=True),flush=True)
            return
        with tempfile.TemporaryDirectory(prefix="qcor-hha-fields-") as td:
            path=Path(td)/"source.xlsx";meta=acquire(path,progress);progress["stage"]="field_qualification";result=qualify(path)
        result.update(source=meta,same_historical_workbook=meta["sha256"]==OLD_SHA,publisher_downloads=1,reuse_review="pending",previous_reduced=validate_prior())
        if result["same_historical_workbook"]:
            require(result["source_observations"]==95789 and result["distinct_provider_keys"]==8593 and result["source_scoped_event_keys"]==21637
                    and result["row_kinds"]=={"memo":32460,"nonmemo_tag":63329},"exact historical aggregate parity")
        with args.audit.open("x") as f:json.dump(result,f,sort_keys=True,indent=2);f.write("\n")
        print("FACILITYSIGNAL_HHA_FIELD_RECOVERY",json.dumps(result,sort_keys=True),flush=True)
    except Exception as exc:
        failure={"status":"FAILED_CLOSED","failed_stage":progress["stage"],"exception_type":type(exc).__name__,
                 "publisher_report_requests":progress["report_requests"],"publisher_workbook_requests":progress["workbook_requests"],
                 "http_status":exc.code if isinstance(exc,HTTPError) else progress.get("http_status"),
                 "azure_writes":0,"retained_row_level_records":0,"public_promotion":False}
        if not args.audit.exists():
            with args.audit.open("x") as f:json.dump(failure,f,sort_keys=True,indent=2);f.write("\n")
        print("FACILITYSIGNAL_HHA_QUALIFICATION_FAILURE",json.dumps(failure,sort_keys=True),flush=True)
        p.exit(1,"HHA field recovery failed closed; no source values emitted.\n")
if __name__=="__main__":main()
