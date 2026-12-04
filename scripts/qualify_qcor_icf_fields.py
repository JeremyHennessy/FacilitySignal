"""One bounded ICF-IID omitted-field qualification; aggregate evidence only.

Preserve the qualified historical reduced edition and exact two-letter tag
selector. No source rows, descriptions, names, addresses, narratives, raw
workbook, new archive, publication, or registry association claims.
"""
import argparse,hashlib,json,re,tempfile,zipfile
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler
import openpyxl
from build_combined import require
from scripts import qualify_qcor_expansion as q
from scripts import probe_qcor_icf_tag_domain as selector
from scripts.qualify_cms_public_notices import STATES

ROOT=Path(__file__).resolve().parents[1]
REPORT="https://qcor.cms.gov/ICF-IID_2567_Reports"
URL="https://qcor.cms.gov/downloadICFIID2567"
OLD_SHA="4522aff6cf8242a7315814d1629c58729c2a17971038b51a3e717780ca8e4dda"
DOMAIN_SHA="e6c5b63e6f7696ee6b0b82e7c757e7544bdcd4edc6675550342af06de4cd2aa2"
DOMAIN_COUNTS={"E":25,"K":118,"KA":31,"KL":46,"KS":47,"W":372}
HEADER=("CCN","Facility Name","Street Address","City","State/Territory","ZIP","CMS Region","Survey Event ID",
        "Survey Date","Survey Type","Deficiency Tag","Deficiency Description","Deficiency Tag Type",
        "Statement of Deficiency Text (Part 1)","Statement of Deficiency Text (Part 2)",
        "Statement of Deficiency Text (Part 3)","Statement of Deficiency Text (Part 4)")
FIELDS=("source_ordinal","reported_ccn","survey_event","survey_date","reported_state","state_status",
        "survey_type","survey_type_status","deficiency_tag","tag_type","tag_type_status","row_kind","enriched_row_kind")
SURVEY_TYPES={"standard","complaint","initial","recertification","follow-up","follow up","validation",
              "federal monitoring","life safety code","n/a","initial certification","reaccreditation",
              "full accreditation","focused infection control","sample validation","other-fed"}
TAG_TYPES={"memo","standard","condition","requirement","element","n/a"}
MAX_BYTES=350_000_000
MAX_EXPANDED=2_000_000_000
MAX_ROWS=650_000

def encoded(v):
    return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()

def validate_prior(root=ROOT):
    lock=json.loads((root/"research/expanded_source_lock_20261126.json").read_text())
    c=json.loads((root/"research/coverage_status.json").read_text())["qcor_expansion_qualified_baselines"]["icf"]
    r=json.loads((root/"research/azure_extension_recovery_pin_20261126.json").read_text())["source_log_results"]["FS-031"]
    p=[x for x in lock["expanded_sources"] if x["source_id"]=="FS-031"];a=c["audit"]
    require(len(p)==1 and p[0]["sha256"]==r["source_sha256"]==a["source"]["sha256"]==OLD_SHA
            and p[0]["qualified_rows"]==r["rows"]==a["stored_rows"]==385312
            and r["source_event_keys"]==a["distinct_survey_event_keys"]==113034
            and p[0]["url"]==a["source"]["url"]==URL and a["header"]==list(HEADER)
            and c["run"]==45829896464 and a["publisher_code_domain_size"]==639
            and a["publisher_code_domain_sha256"]==DOMAIN_SHA,"exact prior reduced and tag-domain evidence")

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):return None

def request(url,accept):
    require(url in {REPORT,URL},"unapproved source URL")
    return build_opener(NoRedirect()).open(Request(url,headers={"Accept":accept,"User-Agent":"FacilitySignal source qualification"}),timeout=180)

def report_contract(raw):
    require(0<len(raw)<=5_000_000,"report bound")
    html=raw.decode("utf-8",errors="strict")
    require(q.resolve_download(html,"icf")==URL,"official workbook URL drift")
    domains,meta=selector.analyze(html)
    require(len(domains)==1,"unambiguous ICF tag selector")
    domain=domains[0];families=dict(Counter(re.match(r"[A-Z]+",x).group() for x in domain))
    digest=hashlib.sha256("\n".join(sorted(domain)).encode()).hexdigest()
    require(len(domain)==639 and families==DOMAIN_COUNTS and digest==DOMAIN_SHA,
            "exact previously qualified selector; changed domain needs separate review")
    return domain,{"html_sha256":hashlib.sha256(raw).hexdigest(),"html_bytes":len(raw),
                   "publisher_code_domain_sha256":digest,"publisher_code_domain_size":len(domain),
                   "code_family_counts":families,"selector_metadata":meta}

def acquire(path):
    with request(REPORT,"text/html") as r:
        require(r.status==200 and r.geturl()==REPORT,"report response")
        domain,contract=report_contract(r.read(5_000_001))
    size=0;h=hashlib.sha256()
    with request(URL,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") as r,path.open("xb") as f:
        require(r.status==200 and r.geturl()==URL,"workbook response")
        while chunk:=r.read(1024*1024):
            size+=len(chunk);require(size<=MAX_BYTES,"workbook byte bound");h.update(chunk);f.write(chunk)
        meta={"url":URL,"report_url":REPORT,"bytes":size,"sha256":h.hexdigest(),
              "retrieved_at":datetime.now(timezone.utc).isoformat(),"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified")}
    with zipfile.ZipFile(path) as z:
        items=z.infolist();names=[i.filename for i in items]
        require(len(items)<=2000 and len(names)==len(set(names)) and sum(i.file_size for i in items)<=MAX_EXPANDED
                and "xl/workbook.xml" in names,"workbook inventory")
        require(all(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n for n in names)
                and all(not i.flag_bits&1 for i in items),"safe archive members")
        require(not any("vbaproject" in n.lower() or n.lower().startswith("xl/externallinks/") for n in names),"active/external workbook content")
    return meta,domain,contract

def category(v,allowed):
    if v is None or v=="":return None,"missing"
    if isinstance(v,str) and v.strip().casefold() in allowed:return v,"recognized_literal"
    return None,"unqualified_literal"

def state(v):
    if v is None or v=="":return None,"missing"
    if isinstance(v,str) and v.strip() in STATES:return v.strip(),"qualified_postal_code"
    return None,"unqualified_literal"

def finding_kind(tag,typ,status,legacy):
    if tag is None and status=="missing":return "no_tag_reported"
    if typ is not None and typ.strip().casefold()=="memo" and tag:return "memo"
    if tag and typ is not None and typ.strip().casefold() in {"standard","condition","requirement","element"} and legacy=="nonmemo_tag":return "nonmemo_tag"
    return "unresolved_tag_kind"

def qualify(path,domain,consume=None):
    w=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(w.worksheets)==1,"one worksheet")
        ws=w.worksheets[0];ws.reset_dimensions();it=iter(ws.iter_rows(values_only=True))
        require(tuple(next(it,()))==HEADER,"exact historical header contract")
        m=q.map_header(HEADER)
        counts={k:Counter() for k in ("row_kinds","enriched_row_kinds","reported_state_counts","state_status",
            "recognized_survey_types","survey_type_status","recognized_tag_types","tag_type_status",
            "unqualified_literal_counts","tag_code_families","tag_selector_membership","description_shape_counts")}
        providers=set();contexts=set();events=set();tagged=set();desc_digests=set();dates=[]
        projected=hashlib.sha256();reduced=hashlib.sha256();n=blank=0
        for ordinal,raw in enumerate(it,2):
            require(ordinal<=MAX_ROWS+1 and len(raw)<=len(HEADER),"row/header bound")
            if not any(v is not None and v!="" for v in raw):blank+=1;continue
            r=tuple(raw)+(None,)*(len(HEADER)-len(raw))
            ident,event,day,legacy=q.classify(r,m,"icf",domain)
            st,ss=state(r[4]);typ,ts=category(r[9],SURVEY_TYPES);tt,tts=category(r[12],TAG_TYPES)
            tag=None if r[10] is None or r[10]=="" else str(r[10]).strip().upper()
            if tag:
                require(re.fullmatch(r"[A-Z][0-9]{4}",tag) or (re.fullmatch(r"(?:KA|KL|KS)[0-9]{3}",tag) and tag in domain),"ICF tag domain")
                counts["tag_code_families"][re.match(r"[A-Z]+",tag).group()]+=1
                counts["tag_selector_membership"]["selector_member" if tag in domain else "single_letter_shape_only"]+=1
            else:counts["tag_selector_membership"]["no_tag"]+=1
            kind=finding_kind(tag,tt,tts,legacy)
            counts["row_kinds"][legacy]+=1;counts["enriched_row_kinds"][kind]+=1
            counts["state_status"][ss]+=1;counts["survey_type_status"][ts]+=1;counts["tag_type_status"][tts]+=1
            if st is not None:counts["reported_state_counts"][st]+=1;contexts.add((ident,st))
            if typ is not None:counts["recognized_survey_types"][typ]+=1
            if tt is not None:counts["recognized_tag_types"][tt]+=1
            for name,status in (("reported_state",ss),("survey_type",ts),("tag_type",tts)):
                if status=="unqualified_literal":counts["unqualified_literal_counts"][name]+=1
            v=r[11]
            if v is None or v=="":counts["description_shape_counts"]["missing"]+=1
            elif isinstance(v,str) and 0<len(v.strip())<=150 and not any(ord(c)<32 for c in v.strip()):
                counts["description_shape_counts"]["bounded_text"]+=1;desc_digests.add(hashlib.sha256(v.strip().encode()).hexdigest())
            else:counts["description_shape_counts"]["unqualified_literal"]+=1
            require(len(desc_digests)<=10000,"bounded description vocabulary")
            key=(ident,event,day);providers.add(ident);events.add(key);dates.append(day)
            if legacy=="nonmemo_tag":tagged.add(key)
            record=(ordinal,ident,event,day,st,ss,typ,ts,tag,tt,tts,legacy,kind)
            projected.update(encoded(list(record))+b"\n");reduced.update(encoded([ordinal,ident,event,day,legacy])+b"\n")
            if consume is not None:consume(record)
            n+=1
        require(n>0 and all(sum(counts[k].values())==n for k in ("row_kinds","enriched_row_kinds","state_status",
                "survey_type_status","tag_type_status","tag_selector_membership","description_shape_counts")),"full source population")
        return {"status":"FIELD_RECOVERY_QUALIFIED","source_id":"FS-031","historical_archive_sha256":OLD_SHA,
                "header":list(HEADER),"projected_fields":list(FIELDS),"source_observations":n,"blank_rows":blank,
                "distinct_provider_keys":len(providers),"distinct_reported_ccn_state_contexts":len(contexts),
                "source_scoped_event_keys":len(events),"event_keys_with_nonmemo_tags":len(tagged),
                "event_keys_without_nonmemo_tags":len(events-tagged),"survey_date_min":min(dates),"survey_date_max":max(dates),
                **{k:dict(sorted(v.items())) for k,v in counts.items()},"bounded_description_digest_cardinality":len(desc_digests),
                "projected_rows_sha256":projected.hexdigest(),"reduced_rows_sha256":reduced.hexdigest(),
                "retained_row_level_records":0,"names_addresses_narratives_retained":0,"confirmed_provider_links":0,
                "confirmed_property_links":0,"correction_fields_present":False,"azure_writes":0,"public_promotion":False,
                "scope":"Distinct current source edition, preserve earlier reduced archive. Explicit unknown categories, exact qualified two-letter tag membership, generic descriptions profiled only. No unique inspection, correction, current compliance or site inference."}
    finally:w.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--audit",type=Path,required=True);args=p.parse_args();stage="prior_validation"
    try:
        require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT),"isolated fresh audit")
        validate_prior()
        with tempfile.TemporaryDirectory(prefix="icf-field-recovery-") as td:
            path=Path(td)/"source.xlsx";stage="official_report_and_workbook"
            meta,domain,contract=acquire(path);stage="field_qualification";result=qualify(path,domain)
        same=meta["sha256"]==OLD_SHA
        if same:require(result["source_observations"]==385312 and result["source_scoped_event_keys"]==113034
                        and result["row_kinds"]=={"memo":143667,"nonmemo_tag":241645},"exact historical parity")
        result.update(source=meta,source_selector_contract=contract,same_historical_workbook=same,publisher_downloads=1,reuse_review="pending")
        with args.audit.open("xb") as f:f.write((json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
        print("FACILITYSIGNAL_ICF_FIELD_RECOVERY",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(e.__traceback__)[-6:]]
        p.exit(1,"ICF field recovery stopped; "+json.dumps({"stage":stage,"type":type(e).__name__,"locations":locations})+"; no source values emitted.\n")
if __name__=="__main__":main()
