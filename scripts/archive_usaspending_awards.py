"""FS-060: complete bounded monthly federal prime-contract award projections.

Scope is the publisher's new-awards-only search by awarding department, not
actual spending in the month, healthcare facility purchases or open bids.
No recipient names, UEIs, contacts, descriptions or personal data retained.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import urllib.request
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext

KEY="usaspending-federal-contract-awards"
API="https://api.usaspending.gov/api/v2"
AWARDS=API+"/search/spending_by_award/"
COUNT=API+"/search/spending_by_award_count/"
UPDATED=API+"/awards/last_updated/"
AGENCIES={"va":"Department of Veterans Affairs","hhs":"Department of Health and Human Services"}
MONTH_START="2026-10-01"
MONTH_END="2026-10-31"
LIMIT=100
MAX_ROWS=20000
MAX_PART=3000
MAX_BYTES=3000000
FIELDS=["Award ID","generated_internal_id","Awarding Agency","Awarding Sub Agency",
        "Base Obligation Date","Start Date","End Date","Award Amount","Contract Award Type",
        "Place of Performance State Code","Place of Performance Country Code","NAICS","PSC"]
COLUMNS=["generated_id","award_id","awarding_department","reported_subagency","base_obligation_date",
         "start_date_text","end_date_text","reported_award_amount_text","reported_contract_type",
         "performance_state_text","performance_country_text","reported_naics_code","reported_psc_code"]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("USAspending unexpected redirect")

def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()

def request(url,payload=None):
    require(url in (AWARDS,COUNT,UPDATED),"USAspending endpoint scope")
    raw=None if payload is None else canonical(payload)
    req=urllib.request.Request(url,data=raw,headers={"User-Agent":"FacilitySignal institutional research/1.0",
        "Accept":"application/json","Content-Type":"application/json","Accept-Encoding":"identity"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=60) as res:
        require(res.geturl()==url and res.status==200 and res.headers.get("Content-Encoding","identity").lower()=="identity","USAspending response scope")
        data=res.read(MAX_BYTES+1)
    require(0<len(data)<=MAX_BYTES,"USAspending byte bound")
    value=json.loads(data,parse_float=Decimal,parse_constant=lambda _:(_ for _ in ()).throw(ValueError("USAspending nonfinite number")))
    require(isinstance(value,dict),"USAspending response object")
    return value,hashlib.sha256(data).hexdigest()

def filters(agency,start,end):
    require(agency in AGENCIES and MONTH_START<=start<=end<=MONTH_END,"USAspending cohort scope")
    return {"award_type_codes":["A","B","C","D"],"agencies":[{"type":"awarding","tier":"toptier","name":AGENCIES[agency]}],
            "time_period":[{"start_date":start,"end_date":end,"date_type":"new_awards_only"}]}

def last_updated():
    d,h=request(UPDATED);v=d.get("last_updated")
    require(isinstance(v,str) and 0<len(v)<=40 and re.fullmatch(r"[0-9TtZz:/+ .-]+",v),"USAspending update marker")
    return v,h

def count(agency,start,end):
    d,h=request(COUNT,{"filters":filters(agency,start,end),"spending_level":"awards"})
    n=d.get("results",{}).get("contracts")
    require(type(n) is int and 0<=n<=MAX_ROWS,"USAspending count bound")
    return n,h

def literal(v,limit,required=False):
    require(v is None or isinstance(v,str) and len(v)<=limit and not any(ord(c)<32 for c in v),"USAspending literal type")
    if required:require(isinstance(v,str) and bool(v.strip()),"USAspending missing identity")
    return v

def date_ok(v):
    if not isinstance(v,str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",v):return False
    try:date.fromisoformat(v);return True
    except ValueError:return False

def code(v,pattern):
    if isinstance(v,dict):v=v.get("code")
    if isinstance(v,str) and re.fullmatch(pattern,v):return v
    return None

def project_row(row,agency,start,end):
    require(isinstance(row,dict) and set(FIELDS)<=set(row),"USAspending selected field drift")
    key=literal(row["generated_internal_id"],500,True)
    require(re.fullmatch(r"[A-Za-z0-9_./-]{1,500}",key) is not None,"USAspending generated identity")
    aid=literal(row["Award ID"],150,True)
    require(row["Awarding Agency"]==AGENCIES[agency],"USAspending department mismatch")
    base=row["Base Obligation Date"]
    require(date_ok(base) and start<=base<=end,"USAspending new award date mismatch")
    amount=row["Award Amount"]
    require(amount is None or type(amount) in (int,Decimal) and Decimal(amount).is_finite(),"USAspending amount type")
    amount_text=None if amount is None else str(amount)
    require(amount_text is None or len(amount_text)<=60,"USAspending amount bound")
    return (key,aid,AGENCIES[agency],literal(row["Awarding Sub Agency"],200),base,
            literal(row["Start Date"],40),literal(row["End Date"],40),amount_text,
            literal(row["Contract Award Type"],150),literal(row["Place of Performance State Code"],30),
            literal(row["Place of Performance Country Code"],30),code(row["NAICS"],r"[0-9]{6}"),
            code(row["PSC"],r"[A-Z0-9]{4}"))

def page(agency,start,end,num,n):
    d,h=request(AWARDS,{"filters":filters(agency,start,end),"fields":FIELDS,"limit":LIMIT,"page":num,
                       "sort":"Award ID","order":"asc","spending_level":"awards"})
    rows=d.get("results");meta=d.get("page_metadata",{})
    size=min(LIMIT,n-(num-1)*LIMIT)
    require(isinstance(rows,list) and size>0 and len(rows)==size and meta.get("page")==num and
            type(meta.get("hasNext")) is bool and meta["hasNext"]==(num*LIMIT<n),"USAspending page membership/count")
    return [project_row(row,agency,start,end) for row in rows],h

def partition(agency,start,end,n):
    if n<=MAX_PART:return [(start,end,n)]
    a=date.fromisoformat(start);b=date.fromisoformat(end)
    require(a<b,"USAspending single day exceeds partition cap")
    mid=a+(b-a)//2
    left=(start,mid.isoformat());right=((mid+timedelta(days=1)).isoformat(),end)
    nl,_=count(agency,*left);nr,_=count(agency,*right)
    require(nl+nr==n,"USAspending partition counts not disjoint")
    return partition(agency,*left,nl)+partition(agency,*right,nr)

def collect(agency):
    before,bh=last_updated();n,ch=count(agency,MONTH_START,MONTH_END)
    require(n>0,"USAspending cohort empty")
    parts=partition(agency,MONTH_START,MONTH_END,n)
    rows=[];receipts=[];seen=set()
    for start,end,total in parts:
        local=[];hashes=[]
        pages=(total+LIMIT-1)//LIMIT
        for num in range(1,pages+1):
            batch,h=page(agency,start,end,num,total)
            for row in batch:
                require(row[0] not in seen,"USAspending repeated generated identity")
                seen.add(row[0]);local.append(row)
            hashes.append(h)
        check,check_hash=count(agency,start,end)
        require(check==len(local)==total,"USAspending partition count drift")
        # Re-read only endpoint boundaries, not the whole source.
        if total:
            first,_=page(agency,start,end,1,total)
            last,_=page(agency,start,end,pages,total)
            require(first==local[:LIMIT] and last==local[(pages-1)*LIMIT:],"USAspending boundary page changed")
        rows.extend(local)
        receipts.append({"start":start,"end":end,"count":total,"page_sha256s":hashes,"rechecked_count_sha256":check_hash})
    final,fh=count(agency,MONTH_START,MONTH_END);after,ah=last_updated()
    require(before==after and final==n==len(rows)==len(seen),"USAspending full cohort changed")
    rows.sort(key=lambda r:r[0])
    identity={"agency":agency,"filter":filters(agency,MONTH_START,MONTH_END),"last_updated":before,
              "selected_fields":FIELDS,"projection_sha256":digest(rows),"projector_version":1}
    return rows,{"kind":"usaspending_new_contract_award_cohort","sha256":digest(identity),"identity":identity,
                 "independent_award_count":n,"count_response_sha256s":[ch,fh],"update_response_sha256s":[bh,ah],
                 "partitions":receipts,"retrieved_at":datetime.now(timezone.utc).isoformat(),
                 "documentation":"https://api.usaspending.gov/docs/endpoints/"}

def summarize(rows,agency):
    require(0<len(rows)<=MAX_ROWS and len({r[0] for r in rows})==len(rows),"USAspending retained uniqueness")
    amounts=Counter();base_dates=Counter();states=Counter();codes=Counter()
    for r in rows:
        require(len(r)==len(COLUMNS) and r[2]==AGENCIES[agency] and date_ok(r[4]) and MONTH_START<=r[4]<=MONTH_END,"USAspending retained domain")
        v=r[7]
        require(v is None or isinstance(v,str) and Decimal(v).is_finite(),"USAspending retained amount")
        amounts["missing" if v is None else "zero" if Decimal(v)==0 else "positive" if Decimal(v)>0 else "negative"]+=1
        base_dates[r[4]]+=1
        states["reported" if r[9] else "missing"]+=1
        codes["naics_present"]+=r[11] is not None;codes["psc_present"]+=r[12] is not None
        require(r[11] is None or re.fullmatch(r"[0-9]{6}",r[11]),"USAspending retained NAICS")
        require(r[12] is None or re.fullmatch(r"[A-Z0-9]{4}",r[12]),"USAspending retained PSC")
    return {"stored_rows":len(rows),"agency":AGENCIES[agency],"amount_states":dict(amounts),"base_date_counts":dict(base_dates),
            "performance_state_presence":dict(states),"classification_code_presence":dict(codes),
            "selected_projection_sha256":digest(sorted(rows,key=lambda r:r[0])),
            "confirmed_facility_relationships":0,"confirmed_active_opportunities":0,"recipient_identifiers_retained":0,
            "public_promotion":False,"scope":"Complete count-reconciled publisher new-prime-contract-award search for one awarding department and October 2026. Award amounts as reported at retrieval, not transaction totals, monthly spend, ceilings, purchasing intent or facility-level procurement."}

def project(rows,agency,out):
    require(not out.exists(),"USAspending projection exists")
    summary=summarize(rows,agency)
    with closing(sqlite3.connect(out)) as db:
        db.execute("CREATE TABLE awards ("+",".join(k+" TEXT"+(" PRIMARY KEY" if i==0 else "") for i,k in enumerate(COLUMNS))+")")
        db.executemany("INSERT INTO awards VALUES ("+",".join("?" for _ in COLUMNS)+")",rows)
        db.execute("CREATE INDEX awards_psc ON awards(reported_psc_code)")
        db.commit();check_integrity(db)
    return summary

def verify(path,agency,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require([r[1] for r in db.execute("PRAGMA table_info(awards)")]==COLUMNS,"USAspending restored schema")
        rows=db.execute("SELECT * FROM awards ORDER BY generated_id").fetchall()
        require(summarize(rows,agency)==summary,"USAspending restored summary")
    return len(rows)

def run(store,national,root,agency):
    rows,source=collect(agency);out=root/"projection.sqlite3";summary=project(rows,agency,out)
    require(summary["stored_rows"]==source["independent_award_count"] and summary["selected_projection_sha256"]==source["identity"]["projection_sha256"],"USAspending projected count/digest")
    rec=storage.existing(store,KEY,source["sha256"])
    if rec:require(rec["summary"]==summary and rec["publisher"]["identity"]==source["identity"],"USAspending existing receipt mismatch")
    else:
        audit={"publisher":source,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,
               "reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and
            audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"USAspending restored receipt")
    n=verify(restored/"projection.sqlite3",agency,summary);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_awards":n,
            "checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--agency",choices=AGENCIES,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"USAspending receipt exists");archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="usaspending-cohort-") as d:result=run(store,national,Path(d),a.agency)
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_USASPENDING_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_USASPENDING_FAILED",json.dumps({"agency":a.agency,"type":type(e).__name__,
               "http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("USAspending ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
