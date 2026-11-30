"""FS-053: bounded private IRS EO BMF healthcare organization projection.

Four official region CSVs, one posting, globally reconciled publisher record
count and unique EINs. Exclude names, contacts, street/city/ZIP and raw files.
The retained filing state is not a service location or evidence of ownership.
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
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import azure_national_archive as archive
from build_combined import require, sha, check_integrity, readonly
from scripts import azure_source_archive as storage, azure_verified_extension as ext

KEY = "irs-eo-bmf-healthcare-organizations"
PAGE = "https://www.irs.gov/charities-non-profits/exempt-organizations-business-master-file-extract-eo-bmf"
DICT = "https://www.irs.gov/pub/foia/ig/tege/eo-info.pdf"
URLS = tuple("https://www.irs.gov/pub/irs-soi/eo%d.csv" % i for i in range(1,5))
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC PR AS GU MP VI".split())
HEADER = "EIN NAME ICO STREET CITY STATE ZIP GROUP SUBSECTION AFFILIATION CLASSIFICATION RULING DEDUCTIBILITY FOUNDATION ACTIVITY ORGANIZATION STATUS TAX_PERIOD ASSET_CD INCOME_CD FILING_REQ_CD PF_FILING_REQ_CD ACCT_PD ASSET_AMT INCOME_AMT REVENUE_AMT NTEE_CD SORT_NAME".split()
FIELDS = "EIN STATE GROUP SUBSECTION AFFILIATION CLASSIFICATION RULING DEDUCTIBILITY FOUNDATION ACTIVITY ORGANIZATION STATUS TAX_PERIOD ASSET_CD INCOME_CD FILING_REQ_CD PF_FILING_REQ_CD ACCT_PD ASSET_AMT INCOME_AMT REVENUE_AMT NTEE_CD".split()
MENTAL = {"F20","F22","F30","F31","F32","F33"}
MAX_REGION = 250_000_000
MAX_TOTAL = 650_000_000
MAX_ROWS = 2_500_000
ROOT = Path(__file__).resolve().parents[1]

def allowed(url):
    p = urlsplit(url)
    require(p.scheme=="https" and p.hostname=="www.irs.gov" and p.port in (None,443)
            and not p.username and not p.password and not p.query and not p.fragment
            and url in (PAGE,*URLS), "unexpected IRS URL")
    return url

class Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def response(url, method="GET"):
    request = urllib.request.Request(allowed(url), method=method, headers={
        "User-Agent":"FacilitySignal-public-data-research/1.0",
        "Accept":"text/html" if url==PAGE else "text/csv",
        "Accept-Encoding":"identity"})
    return urllib.request.build_opener(Redirect()).open(request, timeout=60)

class Index(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.words=[]; self.links=set()
    def handle_data(self,data):
        self.words.append(data)
    def handle_starttag(self,tag,attrs):
        if tag=="a":
            href=dict(attrs).get("href")
            if href:self.links.add(urljoin(PAGE,href))

def parse_index(html):
    parser=Index(); parser.feed(html); parser.close()
    content=" ".join(" ".join(parser.words).split())
    dates=re.findall(r"Updated data posting date:\s*(\d{1,2}/\d{1,2}/\d{4})",content,re.I)
    counts=re.findall(r"Record Count:\s*([0-9,]+)",content,re.I)
    require(len(dates)==len(counts)==1 and set(URLS)<=parser.links,"IRS release metadata or region inventory")
    count=int(counts[0].replace(",",""))
    require(0<count<=MAX_ROWS,"IRS posting record bound")
    return {"posting_date":datetime.strptime(dates[0],"%m/%d/%Y").date().isoformat(),
            "record_count":count,"region_urls":list(URLS)}

def discover():
    with response(PAGE) as r:
        body=r.read(5_000_001)
    require(0<len(body)<=5_000_000,"IRS index byte bound")
    return parse_index(body.decode("utf-8",errors="strict"))

def download(url,path):
    h=hashlib.sha256();size=0
    with response(url) as r, path.open("xb") as f:
        require(r.headers.get("Content-Encoding","identity").lower()=="identity","unexpected CSV encoding")
        require(r.headers.get_content_type() in {"text/csv","text/plain","application/octet-stream","application/csv","application/vnd.ms-excel"},"unexpected IRS media type")
        expected=r.headers.get("Content-Length")
        if expected:require(0<int(expected)<=MAX_REGION,"IRS region length bound")
        while chunk:=r.read(1024*1024):
            size+=len(chunk);require(size<=MAX_REGION,"IRS region byte bound")
            h.update(chunk);f.write(chunk)
        require(size>0 and (not expected or size==int(expected)),"IRS download length")
        return {"url":url,"bytes":size,"sha256":h.hexdigest(),"etag":r.headers.get("ETag"),
                "last_modified":r.headers.get("Last-Modified")}

def selected(row):
    # Foundation 12 includes medical research organizations; it is not hospital proof.
    ntee=row["NTEE_CD"].strip().upper()
    return row["FOUNDATION"].strip()=="12" or ntee[:1] in {"E","H"} or ntee[:3] in MENTAL

def literal(field,value):
    # Unretained free-text names and addresses are never examined or exported.
    # Preserve blank and source-native zeros, leading zeros, negative amounts.
    if not value.strip():return ""
    if field=="NTEE_CD":
        require(re.fullmatch(r"[A-Z0-9]{1,4}",value.strip()) is not None,"NTEE literal shape")
    elif field=="STATE":
        require(value.strip() in STATES,"filing state")
    else:
        pattern=r"-?[0-9]{1,16}" if field in {"ASSET_AMT","INCOME_AMT","REVENUE_AMT"} else r"[0-9]{1,16}"
        require(re.fullmatch(pattern,value.strip()) is not None,"IRS coded/numeric literal shape")
    return value

def project(paths,db_path,release):
    require(not db_path.exists(),"projection exists")
    seen=set();summary=Counter();regions={};states=Counter();ntee=Counter();domain_counts={}
    with closing(sqlite3.connect(db_path)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("CREATE TABLE organizations ("+",".join('"'+f+'" TEXT NOT NULL'+(" PRIMARY KEY" if f=="EIN" else "") for f in FIELDS)+", region INTEGER NOT NULL, source_ordinal INTEGER NOT NULL, UNIQUE(region,source_ordinal)) WITHOUT ROWID")
        for region,path in enumerate(paths,1):
            counts=Counter(); batch=[]
            # Surrogate-escape permits framing unretained non-UTF8 free text; every
            # retained literal is validated against an ASCII allow-list.
            with path.open(encoding="utf-8-sig",errors="surrogateescape",newline="") as f:
                reader=csv.reader(f,strict=True)
                require(next(reader,None)==HEADER,"IRS CSV exact schema")
                for ordinal,values in enumerate(reader,1):
                    require(len(values)==len(HEADER),"IRS CSV row width")
                    row=dict(zip(HEADER,values))
                    counts["input_rows"]+=1;summary["input_rows"]+=1
                    require(summary["input_rows"]<=MAX_ROWS,"IRS row bound")
                    ein=row["EIN"]
                    require(re.fullmatch(r"[0-9]{9}",ein) is not None,"IRS EIN shape")
                    ident=int(ein);require(ident not in seen,"duplicate EIN across regions")
                    seen.add(ident)
                    if not selected(row):
                        counts["outside_healthcare_selection"]+=1;continue
                    if row["STATE"].strip() not in STATES:
                        counts["outside_domestic_filing_scope"]+=1;continue
                    if row["ORGANIZATION"].strip() not in {"1","2","3","4","5"}:
                        counts["unqualified_organization_type"]+=1;continue
                    vals=tuple(literal(field,row[field]) for field in FIELDS)
                    batch.append((*vals,region,ordinal))
                    counts["organization_observations"]+=1
                    states[row["STATE"].strip()]+=1;ntee[row["NTEE_CD"].strip()[:3] or "blank"]+=1
                    for k in FIELDS:
                        if k not in {"EIN","STATE","NTEE_CD"}:
                            d=domain_counts.setdefault(k,Counter())
                            v=row[k].strip()
                            if not v:d["blank"]+=1
                            elif re.fullmatch(r"-?0+",v):d["zero_literal"]+=1
                            else:d["reported"]+=1
                    if len(batch)>=2000:
                        db.executemany("INSERT INTO organizations VALUES("+",".join("?" for _ in batch[0])+")",batch);batch.clear()
                if batch:db.executemany("INSERT INTO organizations VALUES("+",".join("?" for _ in batch[0])+")",batch)
            require(counts["input_rows"]>0 and counts["input_rows"]==sum(counts[k] for k in ("outside_healthcare_selection","outside_domestic_filing_scope","unqualified_organization_type","organization_observations")),"region reconciliation")
            regions[str(region)]=dict(counts)
            for k,n in counts.items():
                if k!="input_rows":summary[k]+=n
        require(summary["input_rows"]==len(seen)==release["record_count"],"national publisher record count mismatch")
        count=summary["organization_observations"];require(count>0,"empty organization projection")
        require(count==sum(states.values())==sum(ntee.values())==db.execute("SELECT count(*) FROM organizations").fetchone()[0],"projection count mismatch")
        db.execute("CREATE INDEX organizations_filing_state ON organizations(STATE)")
        db.execute("CREATE INDEX organizations_ntee ON organizations(NTEE_CD)")
        db.commit();check_integrity(db)
    return {"input_rows":summary["input_rows"],"organization_observations":count,
            "excluded_rows":summary["input_rows"]-count,"regions":regions,
            "filing_state_counts":dict(states),"ntee_core_counts":dict(ntee),
            "literal_state_counts":{k:dict(v) for k,v in domain_counts.items()},
            "retained_columns":FIELDS+["region","source_ordinal"],"publisher_record_count":release["record_count"],
            "distinct_input_eins":len(seen),"individual_names_addresses_contacts_retained":0,
            "raw_source_retained":False,"facility_links_established":0,
            "scope":"Source-reported exempt-organization observations; filing state not physical service location; tax amounts not property expenditures; no current status/ownership inference."}

def restore(store,national,rec,root):
    require(rec["summary"]["individual_names_addresses_contacts_retained"]==0,"privacy receipt")
    root.mkdir(mode=0o700)
    for pin in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+pin["path"],pin,root/pin["path"])
    with closing(readonly(root/"projection.sqlite3")) as db:
        check_integrity(db)
        columns=[r[1] for r in db.execute("PRAGMA table_info(organizations)")]
        require(columns==FIELDS+["region","source_ordinal"],"restored projection schema")
        count=db.execute("SELECT count(*) FROM organizations").fetchone()[0]
        require(count==rec["summary"]["organization_observations"],"restored organization count")
        require(dict(db.execute("SELECT STATE,count(*) FROM organizations GROUP BY STATE"))==rec["summary"]["filing_state_counts"],"restored filing state counts")
    audit=json.loads((root/"audit.json").read_text())
    require(audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"],"restored audit mismatch")
    require(audit["projection_sha256"]==sha(root/"projection.sqlite3"),"restored database digest")
    ext.unchanged(store,national)
    return {"status":"PASS","organization_observations":count,"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}

def run(store,national,root,expected_date):
    release=discover();require(release["posting_date"]==expected_date,"IRS posting changed; requalify new metadata")
    prior_path=ROOT/"research/irs_eo_bmf_archive_20261130.json"
    if prior_path.exists():
        prior=json.loads(prior_path.read_text())["receipt"]
        if prior["publisher"]["release"]==release:
            found=storage.existing(store,KEY,prior["source_sha256"])
            require(found==prior,"pinned IRS release receipt drift")
            return {"receipt":found,"independent_restore":restore(store,national,found,root/"restore"),
                    "publisher_downloads":0,"existing_archive_reused":True}
    paths=[];files=[]
    for i,url in enumerate(URLS,1):
        p=root/("region%d.csv"%i);paths.append(p);files.append(download(url,p))
        require(sum(x["bytes"] for x in files)<=MAX_TOTAL,"IRS total transfer bound")
    require(discover()==release,"IRS posting changed during download")
    identity={"release":release,"files":[{k:f[k] for k in ("url","bytes","sha256")} for f in files]}
    meta={"kind":"irs_eo_bmf_regional_release","release":release,"files":files,
          "bytes":sum(f["bytes"] for f in files),"sha256":hashlib.sha256(archive.encode(identity)).hexdigest(),
          "digest_scope":"Canonical release metadata and ordered four-region byte hashes",
          "dictionary":DICT,"retrieved_at":datetime.now(timezone.utc).isoformat()}
    db=root/"projection.sqlite3";summary=project(paths,db,release)
    for p,f in zip(paths,files):
        require(sha(p)==f["sha256"] and p.stat().st_size==f["bytes"],"IRS region source mutation")
        p.unlink()
    old=storage.existing(store,KEY,meta["sha256"])
    if old:
        require(old["summary"]==summary,"existing IRS projection differs")
        rec=old
    else:
        audit={"publisher":meta,"summary":summary,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,
               "public_promotion":False,"reuse_review":"pending"}
        rec=storage.publish(store,KEY,meta,db,audit,root,national)
    return {"receipt":rec,"independent_restore":restore(store,national,rec,root/"restore"),
            "publisher_downloads":4,"existing_archive_reused":bool(old)}

def main():
    p=argparse.ArgumentParser();p.add_argument("--expected-date",required=True);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    require(not args.receipt.exists(),"receipt exists")
    archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="facilitysignal-irs-bmf-") as d:
            result=run(store,national,Path(d),args.expected_date)
        with args.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_IRS_BMF_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        # No raw CSV values, exception body or credential-bearing URL in logs.
        print("FACILITYSIGNAL_IRS_BMF_FAILED",type(e).__name__,getattr(e,"code",None),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
