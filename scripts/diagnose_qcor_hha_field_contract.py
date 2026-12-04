"""Read-only HHA header/domain diagnostic after a confirmed field-contract rejection.

One exact already qualified publisher link retrieval, no new field admission.
No raw row values, names, identifiers, narratives, or source workbook emitted.
"""
import argparse,hashlib,json,os,re,tempfile
from collections import Counter
from pathlib import Path
import openpyxl
from build_combined import require
from scripts import qualify_qcor_hha_fields as f

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_hha_field_contract_diagnostic_trigger_20261203.json"
KNOWN_HEADERS=set(f.HEADER)|{"CMS Certification Number","CMS Certification Number (CCN)","Provider Number",
    "Address","State","Date of CMS Survey","Date of Survey","Surveyed By","Survey Authority","Survey Organization",
    "Survey Event Identifier","Event ID","Tag","Tag Code","Tag Type","Deficiencies","Immediate Jeopardy","Immediate Jeopardy (IJ)",
    "Statement of Deficiencies Report"}
REASONS={"provider_key_shape","event_key_shape","survey_date_shape","tag_key_shape","missing_tag_with_type"}
def header_role(v):
    if isinstance(v,str) and v in KNOWN_HEADERS:return v
    return "blank" if v is None or v=="" else "unqualified_header_literal"

def event_shape(v):
    if v is None or v=="":return "blank"
    s=str(v).strip().upper()
    if len(s)<=32 and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*",s):return "prior_qualified"
    if len(s)<=64 and re.fullmatch(r"[A-Z0-9]+(?:[-_][A-Z0-9]+)*",s):return "bounded_hyphen_underscore"
    return "other_unqualified"

def profile(path):
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(book.worksheets)==1,"sheet count")
        sheet=book.worksheets[0];sheet.reset_dimensions();rows=iter(sheet.iter_rows(values_only=True))
        header=tuple(next(rows,()))
        require(0<len(header)<=80,"bounded header")
        roles=[header_role(v) for v in header]
        # Only known static header labels leave the runner; unknown roles get a state.
        try:m=f.q.map_header(header)
        except (ValueError,TypeError):m={}
        mapped=set(m)==set(f.q.ALIASES)
        total=blank=passed=0;reasons=Counter();events=Counter();presence=[Counter() for _ in header]
        for ordinal,row in enumerate(rows,2):
            require(ordinal<=f.MAX_ROWS+1 and len(row)<=80,"bounded row")
            if not any(v is not None and v!="" for v in row):blank+=1;continue
            total+=1
            padded=tuple(row)+(None,)*max(0,len(header)-len(row))
            for i in range(len(header)):
                v=padded[i];presence[i]["blank" if v is None or v=="" else "nonblank"]+=1
            if len(row)>len(header):
                reasons["row_wider_than_header"]+=1;continue
            if not mapped:
                reasons["unresolved_core_role_mapping"]+=1;continue
            events[event_shape(padded[m["event"]])]+=1
            try:f.q.classify(padded,m,"hha")
            except ValueError as exc:reasons[str(exc) if str(exc) in REASONS else "other_guard_rejection"]+=1
            else:passed+=1
        require(total==passed+sum(reasons.values()),"row population parity")
        return {"status":"HEADER_DOMAIN_DIAGNOSTIC","header_exact_prior":header==f.HEADER,
            "original_columns":len(header),"header_roles":[{"ordinal":i+1,"role":v} for i,v in enumerate(roles)],
            "header_sha256":hashlib.sha256(f.encoded(list(map(str,header)))).hexdigest(),
            "core_role_mapping":{k:i+1 for k,i in m.items()},"core_mapping_complete":mapped,
            "source_observations":total,"blank_rows":blank,"prior_core_guard_passed":passed,
            "prior_core_guard_rejected":dict(sorted(reasons.items())),"event_shape_counts":dict(sorted(events.items())),
            "column_presence":[dict(c) for c in presence],
            "retained_row_level_records":0,"azure_writes":0,"public_promotion":False,"reuse_review":"pending"}
    finally:book.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--audit",type=Path,required=True);args=p.parse_args()
    require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT),"fresh isolated audit")
    pin=json.loads(PIN.read_text());require(pin["prior_failure_run"]==47199390355 and pin["prior_failure_artifact_sha256"]=="b6527debd159c01302b62cacb6a76ae07a0707147bc0376a9b72e31ba281c216" and pin["prior_failed_stage"]=="field_qualification" and pin["prior_http_status"]==200 and pin["current_url"]==f.CURRENT_URL,"exact prior failure")
    progress={"stage":"prior_source_pin","report_requests":0,"workbook_requests":0}
    try:
        f.validate_prior()
        with tempfile.TemporaryDirectory(prefix="hha-field-contract-diagnostic-") as td:
            path=Path(td)/"source.xlsx";meta=f.acquire(path,progress);progress["stage"]="header_domain_diagnostic";result=profile(path)
        result.update(source=meta,publisher_report_requests=progress["report_requests"],publisher_workbook_requests=progress["workbook_requests"],historical_source_sha256=f.OLD_SHA)
    except Exception as exc:
        from urllib.error import HTTPError
        result={"status":"FAILED_CLOSED","failed_stage":progress["stage"],"exception_type":type(exc).__name__,
            "http_status":exc.code if isinstance(exc,HTTPError) else progress.get("http_status"),
            "publisher_report_requests":progress["report_requests"],"publisher_workbook_requests":progress["workbook_requests"],
            "retained_row_level_records":0,"azure_writes":0,"public_promotion":False}
    with args.audit.open("x") as out:json.dump(result,out,sort_keys=True,indent=2);out.write("\n")
    print("FACILITYSIGNAL_HHA_HEADER_DOMAIN_DIAGNOSTIC",json.dumps(result,sort_keys=True),flush=True)
    if result["status"]=="FAILED_CLOSED":p.exit(1,"HHA diagnostic stopped; no source values emitted.\n")
if __name__=="__main__":main()
