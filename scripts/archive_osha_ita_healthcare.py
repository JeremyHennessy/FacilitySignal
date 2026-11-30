"""FS-071: OSHA Form 300A CY2025 healthcare establishment summary aggregate.

Federal and state-plan submissions from the published 2026-08-31 cutoff.
No establishment-level outcomes, identifiers, names, addresses, worker records,
narratives, case details, clinical or compliance judgments retained.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import tempfile
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
from decimal import Decimal
from urllib.request import Request,HTTPRedirectHandler,build_opener

from build_combined import require,sha,readonly,check_integrity
from scripts import archive_epa_frs_institutional as frs

URL="https://www.osha.gov/sites/default/largefiles/ITA_300A_Summary_Data_2025_through_08-31-2026.csv"
DOC="https://www.osha.gov/itadata"
DICTIONARY="https://www.osha.gov/sites/default/files/summary_data_dictionary.pdf"
KEY="osha-ita-2025-healthcare-aggregate"
YEAR="2025"
SECTORS={"621","622","623"}
FIELDS=("id","establishment_id","state","naics_code","naics_year","year_filing_for",
        "total_hours_worked","total_dafw_cases","total_djtr_cases","total_other_cases","no_injuries_illnesses")
MAX_BYTES=250_000_000
MAX_ROWS=1_500_000
MIN_PAIRED_ROWS=20

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def request(method):
    return build_opener(NoRedirect()).open(Request(URL,method=method,headers={
        "User-Agent":"FacilitySignal public data qualification","Accept":"text/csv,application/octet-stream",
        "Accept-Encoding":"identity"}),timeout=90)

def transport(res):
    require(res.status==200 and res.geturl()==URL and res.headers.get("Content-Encoding","identity").lower()=="identity","ITA response identity")
    require(res.headers.get_content_type() in ("text/csv","application/csv","application/octet-stream","text/plain"),
            "ITA response media type")
    length=res.headers.get("Content-Length")
    meta={"etag":res.headers.get("ETag"),"last_modified":res.headers.get("Last-Modified"),
          "bytes":int(length) if length is not None else None}
    require(meta["etag"] or meta["last_modified"],"ITA version validator missing")
    require(meta["bytes"] is None or 0<meta["bytes"]<=MAX_BYTES,"ITA response size")
    return meta

def download(path):
    with request("HEAD") as res:before=transport(res)
    h=hashlib.sha256();n=0
    with request("GET") as res,path.open("xb") as out:
        actual=transport(res)
        require(all(before[k]==actual[k] for k in ("etag","last_modified")),"ITA source changed before transfer")
        while chunk:=res.read(1024*1024):
            n+=len(chunk);require(n<=MAX_BYTES,"ITA byte bound")
            h.update(chunk);out.write(chunk)
    with request("HEAD") as res:after=transport(res)
    require(before==after and n>0 and all(x["bytes"] in (None,n) for x in (before,actual))
            and sha(path)==h.hexdigest(),"ITA incomplete or changed edition")
    require(before["bytes"] is not None or actual["bytes"] is not None,"ITA transfer length not independently declared")
    return {"url":URL,"sha256":h.hexdigest(),"bytes":n,"etag":before["etag"],"last_modified":before["last_modified"],
            "reporting_year":2025,"submission_cutoff":"2026-08-31","documentation":DOC,"dictionary":DICTIONARY,
            "kind":"osha_ita_2025_summary_aggregate","retrieved_at":datetime.now(timezone.utc).isoformat()}

def numeric(value,whole):
    s=value.strip()
    if not s:return None,"missing"
    if not re.fullmatch(r"\d{1,14}(?:\.\d{1,4})?",s):return None,"unresolved_format"
    n=Decimal(s)
    if n>10**12 or (whole and n!=n.to_integral_value()):return None,"out_of_domain"
    return n,"valid"

def token(value):
    return value.strip() if re.fullmatch(r"[0-9]{1,24}",value.strip()) else None

def metrics(row):
    out={};states={}
    for k in FIELDS[6:10]:
        value,state=numeric(row[k],k!="total_hours_worked")
        states[k]=state
        if state=="valid":out[k]=value
    if len(out)!=4:return None,"missing_or_invalid_metric",states
    hours=out["total_hours_worked"]
    cases=sum(out[k] for k in FIELDS[7:10])
    reported=row["no_injuries_illnesses"].strip()
    if hours<=0:return None,"nonpositive_hours",states
    if reported not in {"1","2"}:return None,"unresolved_injury_flag",states
    if reported=="2" and cases>0:return None,"flag_case_conflict",states
    # A flag=1 with zero nonfatal cases is not automatically a conflict:
    # the source may have reported deaths (not retained by this aggregate).
    return (hours,cases,out["total_dafw_cases"]+out["total_djtr_cases"]),"eligible",states

def cohort_summary(rows):
    n=len(rows);counts=Counter(x[0] for x in rows)
    qualified=[x[1] for x in rows if x[0]=="eligible"]
    result={"healthcare_submission_rows":n,"paired_metric_dispositions":dict(counts),
            "eligible_paired_rows":len(qualified)}
    require(sum(counts.values())==n and len(qualified)==counts.get("eligible",0),"ITA group count reconciliation")
    if len(qualified)>=MIN_PAIRED_ROWS:
        h,c,d=(sum(x[i] for x in qualified) for i in range(3))
        require(h>0 and c>=d>=0,"ITA paired totals domain")
        result["paired_totals"]={"reported_employee_hours":format(h,"f"),"reported_nonfatal_case_counts":int(c),
                                  "reported_days_away_restriction_transfer_cases":int(d)}
    else:result["paired_totals"]=None
    return result

def screen(stream):
    reader=csv.reader(stream,strict=True);raw=next(reader,None)
    require(isinstance(raw,list) and 0<len(raw)<=150,"ITA header width")
    header=[h.strip().casefold() for h in raw]
    require(len(header)==len(set(header)) and set(FIELDS)<=set(header),"ITA required field contract")
    seen=set();establishments=Counter();selected=[];naics=Counter();field_states={k:Counter() for k in FIELDS[6:10]}
    n=0
    for n,values in enumerate(reader,1):
        require(n<=MAX_ROWS and len(values)==len(header),"ITA row width/bound")
        row=dict(zip(header,values))
        record=token(row["id"])
        require(record is not None and record not in seen,"ITA source record identifier domain")
        seen.add(record)
        require(row["year_filing_for"].strip()==YEAR,"ITA reporting year drift")
        code=row["naics_code"].strip()
        if not re.fullmatch(r"\d{6}",code):
            naics["missing_or_noncanonical"]+=1;continue
        sector=code[:3]
        if sector not in SECTORS:
            naics["outside_healthcare_621_623"]+=1;continue
        naics[sector]+=1
        est=token(row["establishment_id"])
        if est is not None:establishments[est]+=1
        st=row["state"].strip().upper()
        state=st if st in frs.STATES else "missing_or_unrecognized"
        ver=row["naics_year"].strip()
        v,disposition,states=metrics(row)
        for k,value in states.items():field_states[k][value]+=1
        if ver not in {"2012","2017","2022"}:v=None;disposition="unresolved_naics_version"
        if est is None:v=None;disposition="unresolved_establishment_key"
        selected.append((sector,state,est,disposition,v))
    require(n==len(seen)==sum(naics.values()) and n>0 and len(selected)==sum(naics[k] for k in SECTORS)>0,
            "ITA source count reconciliation")
    require(all(sum(x.values())==len(selected) for x in field_states.values()),"ITA field state reconciliation")
    national=defaultdict(list);states=defaultdict(list);dup=0
    for sector,st,est,disposition,v in selected:
        # Duplicate establishments are not counted twice in matched sums.
        if est is not None and establishments[est]>1:
            disposition="repeated_establishment_key";v=None;dup+=1
        item=(disposition,v)
        national[sector].append(item);states[(sector,st)].append(item)
    by_sector={k:cohort_summary(national[k]) for k in sorted(national)}
    by_state=[{"sector":sector,"state":st,**cohort_summary(v)} for (sector,st),v in sorted(states.items())]
    require(sum(x["healthcare_submission_rows"] for x in by_sector.values())==sum(x["healthcare_submission_rows"] for x in by_state)==len(selected),
            "ITA healthcare grouping parity")
    return {"aggregate_rows":1,"source_rows_screened":n,"healthcare_submission_rows":len(selected),
            "sector_dispositions":dict(naics),"field_state_counts":{k:dict(x) for k,x in field_states.items()},
            "healthcare_rows_with_repeated_establishment_key":dup,
            "by_healthcare_subsector":by_sector,"by_subsector_and_state":by_state,
            "minimum_paired_rows_for_totals":MIN_PAIRED_ROWS,
            "schema_sha256":hashlib.sha256(json.dumps(header,separators=(",",":")).encode()).hexdigest(),
            "source_column_count":len(header),"source_row_identifiers_retained":0,"raw_establishment_records_retained":0,
            "worker_or_case_detail_rows_retained":0,"public_promotion":False,
            "scope":"2025 Form 300A submission observations from selected reporting establishments. NAICS 621-623 only; sector 624 social assistance excluded. Employee hours and nonfatal H+I+J/DART H+I counts use only paired valid rows, with repeated selected establishment keys excluded. Counts and sums are not incidence rates, a representative national estimate, current compliance, fault, or site-level evidence. No individual or establishment outcomes retained."}

def recover(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        rows=db.execute("SELECT id,summary_json FROM aggregate_evidence").fetchall()
        require(len(rows)==1 and rows[0][0]==1 and json.loads(rows[0][1])==summary,"ITA recovered summary")

def run(store,national,root):
    from scripts import azure_source_archive as storage,azure_verified_extension as ext
    from scripts.archive_environment_state import write_aggregate
    raw=root/"ita.csv";meta=download(raw)
    with raw.open(encoding="utf-8-sig",newline="") as f:summary=screen(f)
    require(sha(raw)==meta["sha256"],"ITA source changed");raw.unlink()
    out=root/"projection.sqlite3";write_aggregate(out,summary)
    rec=storage.existing(store,KEY,meta["sha256"])
    if rec:
        require(rec["summary"]==summary and all(rec["publisher"][k]==meta[k] for k in meta if k!="retrieved_at"),"ITA prior receipt drift")
    else:
        audit={"publisher":meta,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,meta,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,restored/f["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"ITA recovery receipt")
    recover(restored/"projection.sqlite3",summary);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","checksum_files":2,"sqlite_integrity":"passed",
            "public_promotion":False,"restored_aggregate_rows":1,"source_rows_screened":summary["source_rows_screened"]}}

def main():
    import azure_national_archive as a
    from scripts import azure_source_archive as storage,azure_verified_extension as ext
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    require(not args.receipt.exists(),"ITA receipt exists")
    a.run_key(os.environ);os.umask(0o077);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="facilitysignal-ita-") as d:result=run(store,national,Path(d))
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        # Aggregate receipt is an artifact; do not echo its potentially large subgroup table.
        print("FACILITYSIGNAL_ITA_VERIFIED",json.dumps({"status":"PASS","source_sha256":result["receipt"]["source_sha256"],
              "files":result["receipt"]["files"],"source_rows_screened":result["receipt"]["summary"]["source_rows_screened"],
              "healthcare_submission_rows":result["receipt"]["summary"]["healthcare_submission_rows"],
              "by_healthcare_subsector":result["receipt"]["summary"]["by_healthcare_subsector"],
              "independent_restore":result["independent_restore"]},sort_keys=True),flush=True)
    except Exception as exc:
        print("FACILITYSIGNAL_ITA_FAILED",json.dumps({"type":type(exc).__name__,"http_status":getattr(exc,"code",None),
              "detail":str(exc) if type(exc) is ValueError and str(exc).startswith("ITA ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
