"""FS-052: private IRS filing-index observations linked to a pinned EO BMF cohort.

Only public source-native EIN and return locator fields, no taxpayer names,
contacts, DLN or XML return bodies. Index years are not tax years. An index
match does not establish a Schedule H, property or legal owner.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import urllib.request
import urllib.error
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import audit_azure_archive_inventory as inventory
from scripts.restore_pinned_archive_samples import restore_projection

ROOT=Path(__file__).resolve().parents[1]
KEY="irs-990-healthcare-filing-index"
YEARS=(2025,2026)
URLS={y:f"https://apps.irs.gov/pub/epostcard/990/xml/{y}/index_{y}.csv" for y in YEARS}
HEADER="RETURN_ID FILING_TYPE EIN TAX_PERIOD SUB_DATE TAXPAYER_NAME RETURN_TYPE DLN OBJECT_ID XML_BATCH_ID".split()
RETAIN="EIN RETURN_ID FILING_TYPE TAX_PERIOD SUB_DATE RETURN_TYPE OBJECT_ID XML_BATCH_ID".split()
FORMS={"990","990EZ","990PF","990T"}
MAX_BYTES=250_000_000
MAX_ROWS=2_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("unexpected IRS index redirect")

def response(url,method="GET"):
    require(url in URLS.values(),"IRS index URL scope")
    req=urllib.request.Request(url,method=method,headers={"User-Agent":"FacilitySignal-public-data-research/1.0","Accept":"text/csv","Accept-Encoding":"identity"})
    return urllib.request.build_opener(NoRedirect()).open(req,timeout=60)

def headers(res):
    length=res.headers.get("Content-Length")
    return {"etag":res.headers.get("ETag"),"last_modified":res.headers.get("Last-Modified"),
            "content_length":int(length) if length else None}

def validate_download_headers(head_before,get_headers,head_after,received):
    # A chunked GET may omit Content-Length even when HEAD provides it.
    # Require stable HEAD metadata, exact version validators across methods,
    # and every available length to equal the actual downloaded byte count.
    require(head_before==head_after,"IRS index changed during acquisition")
    require(bool(head_before["etag"] or head_before["last_modified"]),"IRS index version headers missing")
    require(all(head_before[k]==get_headers[k] for k in ("etag","last_modified")),
            "IRS index changed during acquisition")
    lengths=[x["content_length"] for x in (head_before,get_headers,head_after)
             if x["content_length"] is not None]
    require(0<received<=MAX_BYTES and lengths and all(n==received for n in lengths),
            "IRS index download length")

def head_metadata(url):
    with response(url,"HEAD") as r:
        require(r.geturl()==url and r.headers.get("Content-Encoding","identity").lower()=="identity",
                "IRS index response scope")
        result=headers(r)
        require(bool(result["etag"] or result["last_modified"]),"IRS index version headers missing")
        if result["content_length"] is not None:
            require(0<result["content_length"]<=MAX_BYTES,"IRS index byte cap")
        return result

def download(year,path):
    url=URLS[year];h=hashlib.sha256();n=0
    head_before=head_metadata(url)
    with response(url) as r,path.open("xb") as out:
        require(r.geturl()==url and r.headers.get("Content-Encoding","identity").lower()=="identity","IRS index response scope")
        require(r.headers.get_content_type() in {"text/csv","application/csv","text/plain","application/octet-stream","application/vnd.ms-excel"},"IRS index media type")
        before=headers(r)
        require(bool(before["etag"] or before["last_modified"]),"IRS index version headers missing")
        if before["content_length"] is not None:require(0<before["content_length"]<=MAX_BYTES,"IRS index byte cap")
        while chunk:=r.read(1024*1024):
            n+=len(chunk);require(n<=MAX_BYTES,"IRS index byte cap");h.update(chunk);out.write(chunk)
    require(n>0 and (before["content_length"] is None or before["content_length"]==n),"IRS index download length")
    head_after=head_metadata(url)
    validate_download_headers(head_before,before,head_after,n)
    return {"url":url,"index_year":year,"bytes":n,"sha256":h.hexdigest(),**before,
            "head_content_length":head_before["content_length"],
            "retrieved_at":datetime.now(timezone.utc).isoformat()}

def cohort(store,national,root):
    pinned=json.loads((ROOT/"research/irs_eo_bmf_archive_20261130.json").read_text())["receipt"]
    ledger=json.loads(inventory.LEDGER.read_text())
    matches=[p for p in ledger["receipts"] if p["key"]==pinned["key"] and p["source_sha256"]==pinned["source_sha256"]]
    require(len(matches)==1,"IRS BMF parent pin missing")
    pin=matches[0];inventory.source_matches(pinned,pin,national)
    count=pinned["summary"]["organization_observations"]
    proof=restore_projection(store,national,pin,root,{"organizations":count})
    with closing(readonly(root/"projection.sqlite3")) as db:
        eins={r[0] for r in db.execute("SELECT EIN FROM organizations")}
        require(len(eins)==count and all(isinstance(e,str) and re.fullmatch(r"[0-9]{9}",e) for e in eins),"IRS BMF parent key scope")
    return eins,{"key":pin["key"],"source_sha256":pin["source_sha256"],"database_sha256":proof["database_sha256"],"organization_observations":count}

def period_ok(v):
    return bool(re.fullmatch(r"[0-9]{6}",v)) and 1900<=int(v[:4])<=2100 and 1<=int(v[4:])<=12

def disposition(r,eins,year):
    if not re.fullmatch(r"[0-9]{9}",r["EIN"]):return "unrecognized_ein"
    if r["EIN"] not in eins:return "outside_pinned_bmf_cohort"
    if r["RETURN_TYPE"] not in FORMS:return "unrecognized_return_type"
    if r["FILING_TYPE"]!="EFILE" or not re.fullmatch(r"[0-9]{1,20}",r["RETURN_ID"]):return "unrecognized_filing_locator"
    if not period_ok(r["TAX_PERIOD"]):return "unrecognized_tax_period"
    if not re.fullmatch(r"[0-9]{18}",r["OBJECT_ID"]):return "unrecognized_object_id"
    if not re.fullmatch(str(year)+r"_TEOS_XML_(0[1-9]|1[0-2])[A-Z]",r["XML_BATCH_ID"]):return "unrecognized_batch_id"
    if not re.fullmatch(r"[0-9TtZz:/+ .-]{1,40}",r["SUB_DATE"]):return "unrecognized_submission_literal"
    return "retained"

def project(path,output,eins,year):
    require(year in YEARS and not output.exists(),"IRS filing projection scope")
    counts=Counter();forms=Counter();periods=Counter();batches=Counter();matched=set();n=0
    with closing(sqlite3.connect(output)) as db:
        db.execute("CREATE TABLE filings(source_ordinal INTEGER PRIMARY KEY,"+",".join(f+" TEXT NOT NULL" for f in RETAIN)+")")
        # Only unretained taxpayer-name text may contain non-UTF8 characters.
        # Every retained value is structurally constrained and source-native.
        with path.open(encoding="utf-8-sig",errors="surrogateescape",newline="") as f:
            reader=csv.reader(f,strict=True)
            require(next(reader,None)==HEADER,"IRS filing index exact header drift")
            pending=[]
            for n,values in enumerate(reader,1):
                require(n<=MAX_ROWS and len(values)==len(HEADER),"IRS filing index row width or bound")
                row=dict(zip(HEADER,values,strict=True));state=disposition(row,eins,year);counts[state]+=1
                if state!="retained":continue
                pending.append((n,*(row[k] for k in RETAIN)))
                matched.add(row["EIN"]);forms[row["RETURN_TYPE"]]+=1;periods[row["TAX_PERIOD"]]+=1;batches[row["XML_BATCH_ID"]]+=1
                if len(pending)>=2000:
                    db.executemany("INSERT INTO filings VALUES("+",".join("?" for _ in pending[0])+")",pending);pending.clear()
            if pending:db.executemany("INSERT INTO filings VALUES("+",".join("?" for _ in pending[0])+")",pending)
        count=counts["retained"]
        require(n>0 and n==sum(counts.values()) and count>0 and count==sum(forms.values())==sum(periods.values())==sum(batches.values())==db.execute("SELECT count(*) FROM filings").fetchone()[0],"IRS filing reconciliation")
        require(not db.execute("SELECT OBJECT_ID FROM filings GROUP BY OBJECT_ID HAVING count(DISTINCT EIN)>1 OR count(DISTINCT TAX_PERIOD)>1 OR count(DISTINCT RETURN_TYPE)>1 LIMIT 1").fetchone(),"conflicting retained IRS object identity")
        distinct_objects=db.execute("SELECT count(DISTINCT OBJECT_ID) FROM filings").fetchone()[0]
        require(db.execute("SELECT count(DISTINCT EIN) FROM filings").fetchone()[0]==len(matched)<=len(eins),"IRS matched cohort reconciliation")
        db.execute("CREATE INDEX filings_ein_period ON filings(EIN,TAX_PERIOD)")
        db.execute("CREATE INDEX filings_batch_object ON filings(XML_BATCH_ID,OBJECT_ID)")
        db.commit();check_integrity(db)
    return {"index_year":year,"input_rows":n,"stored_rows":count,"row_dispositions":dict(counts),
            "distinct_matched_bmf_eins":len(matched),"distinct_retained_object_ids":distinct_objects,
            "repeated_object_observations":count-distinct_objects,"return_type_counts":dict(forms),
            "tax_period_counts":dict(periods),"batch_counts":dict(batches),
            "retained_columns":["source_ordinal",*RETAIN],"taxpayer_names_retained":0,
            "dln_retained":0,"xml_returns_acquired":0,"schedule_h_confirmed":0,
            "canonical_property_links":0,"public_promotion":False,
            "scope":"Exact source-native EIN match to the independently restored 2026 BMF healthcare-related cohort. Index-year observations, not distinct organizations or tax-year counts. No return financial values or Schedule H presence inferred."}

def restore(store,national,rec,root,eins):
    root.mkdir(mode=0o700)
    for p in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+p["path"],p,root/p["path"])
    audit=json.loads((root/"audit.json").read_text())
    require(audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"] and audit["projection_sha256"]==sha(root/"projection.sqlite3"),"IRS filing restored audit")
    with closing(readonly(root/"projection.sqlite3")) as db:
        check_integrity(db)
        require([r[1] for r in db.execute("PRAGMA table_info(filings)")]==rec["summary"]["retained_columns"],"IRS filing restored schema")
        n=db.execute("SELECT count(*) FROM filings").fetchone()[0]
        restored_eins={r[0] for r in db.execute("SELECT DISTINCT EIN FROM filings")}
        require(n==rec["summary"]["stored_rows"] and restored_eins<=eins and len(restored_eins)==rec["summary"]["distinct_matched_bmf_eins"],"IRS filing restored cohort")
        require(dict(db.execute("SELECT RETURN_TYPE,count(*) FROM filings GROUP BY RETURN_TYPE"))==rec["summary"]["return_type_counts"],"IRS filing restored form counts")
    ext.unchanged(store,national)
    return {"status":"PASS","restored_rows":n,"checksum_files":2,"sqlite_integrity":"passed","exact_bmf_membership":True,"public_promotion":False}

def run_one(store,national,root,eins,parent,year):
    root.mkdir(mode=0o700);path=root/"index.csv";source=download(year,path)
    identity={"index_year":year,"raw_index_sha256":source["sha256"],"bmf_source_sha256":parent["source_sha256"],"bmf_database_sha256":parent["database_sha256"],"projector_version":1}
    meta={"kind":"irs_990_annual_index_cohort","identity":identity,"sha256":hashlib.sha256(archive.encode(identity)).hexdigest(),
          "index":source,"parent":parent,"catalog":"https://www.irs.gov/charities-non-profits/form-990-series-downloads"}
    out=root/"projection.sqlite3";summary=project(path,out,eins,year)
    require(sha(path)==source["sha256"] and path.stat().st_size==source["bytes"],"IRS index source mutation")
    path.unlink()
    rec=storage.existing(store,KEY,meta["sha256"])
    if rec:require(rec["summary"]==summary and rec["publisher"]["identity"]==identity,"IRS filing existing receipt drift")
    else:
        audit={"publisher":meta,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,
               "reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,meta,out,audit,root,national)
    return {"receipt":rec,"independent_restore":restore(store,national,rec,root/"restore",eins)}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);p.add_argument("--year",type=int,choices=YEARS);a=p.parse_args()
    requested=(a.year,) if a.year is not None else YEARS
    require(not a.receipt.exists(),"receipt exists");archive.run_key(os.environ)
    store=storage.SourceAzure(os.environ);results={};failures={}
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="irs-990-index-") as d:
            root=Path(d);eins,parent=cohort(store,national,root/"bmf")
            for year in requested:
                try:
                    result=run_one(store,national,root/str(year),eins,parent,year)
                    results[str(year)]=result
                    print("FACILITYSIGNAL_IRS_990_INDEX_VERIFIED",year,json.dumps(result,sort_keys=True),flush=True)
                except Exception as e:
                    safe={"IRS filing index exact header drift","IRS index changed during acquisition","IRS index version headers missing","IRS filing index row width or bound","conflicting retained IRS object identity","IRS filing reconciliation","IRS index media type","IRS index download length"}
                    failures[str(year)]={"type":type(e).__name__,"http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e) in safe else None}
                    print("FACILITYSIGNAL_IRS_990_INDEX_FAILED",year,json.dumps(failures[str(year)]),flush=True)
                    if getattr(e,"code",None) in {401,403,429}:break
        with a.receipt.open("xb") as f:f.write(archive.encode({"results":results,"failed":failures,"public_promotion":False}))
        require(not failures and len(results)==len(requested),"IRS index batch incomplete")
    finally:store.close()

if __name__=="__main__":main()
