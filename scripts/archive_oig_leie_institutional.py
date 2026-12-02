"""FS-078 exact-edition institution-only private source archive.
No raw CSV persistence, personal records, online identity-verification query,
provider matches, public output or determination of current exclusion status.
"""
import argparse
import csv
import io
import json
import os
import re
import sqlite3
import tempfile
import urllib.parse
from collections import Counter
from contextlib import closing
from pathlib import Path

import azure_national_archive as a
from build_combined import require, sha
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import qualify_oig_leie_institutional as q

KEY="oig-leie-2026-10-institutional"
PIN_PATH=Path(__file__).resolve().parents[1]/"research/oig_leie_202610_qualification_receipt.json"
PIN=json.loads(PIN_PATH.read_text())
DIGEST=PIN["source"]["sha256"]
AUTHORITIES="https://oig.hhs.gov/exclusions/background-information-exclusion-authorities/"
# Closed compact and parenthesized forms of the publisher-documented statutes.
# No inference from an unknown code, sentence, legal minimum or date.
STATUTES=["1128(a)("+str(i)+")" for i in range(1,5)]+[
    "1128(c)(3)(G)(i)","1128(c)(3)(G)(ii)","1128(b)(1)(A)","1128(b)(1)(B)",
    "1128(b)(8)(A)","1156"]+["1128(b)("+str(i)+")" for i in range(2,17)]
CODE_MAP={}
for statute in STATUTES:
    for spelling in (statute,statute.replace("(","").replace(")","")):
        CODE_MAP[spelling.casefold()]=statute
COLS=("source_ordinal","business_name","reported_city","reported_state",
      "exclusion_code_literal","authority_reference","code_state",
      "exclusion_date","exclusion_date_state","reinstatement_date","reinstatement_date_state",
      "waiver_date","waiver_date_state","reported_waiver_state","waiver_state_state")
LIMIT=("Publisher October 2026 monthly exclusion snapshot, conservative source-business candidates only. "
       "Not a unique-entity count, historical event ledger, legal status determination, confirmed provider/property relationship or clearance. "
       "Identity requires publisher verification; public reuse remains unapproved. No individual records, DOB, NPI, UPIN, street address, specialty or raw CSV retained.")

def code_field(raw):
    known=CODE_MAP.get(raw.casefold())
    if known is not None:
        return raw,known,"documented_authority_form"
    return None,None,"blank" if not raw else "unqualified"

def date_field(raw):
    if raw and re.fullmatch(r"0{1,8}",raw):
        return None,"zero_sentinel_unqualified"
    return q.date_field(raw)

def project(raw):
    # Existing qualification algorithm must reproduce its exact source result,
    # including the conservative original field dispositions and candidate hash.
    require(q.digest(raw)==DIGEST and len(raw)==PIN["source"]["bytes"],"source pin")
    prior=q.project(raw)
    for k in ("source_rows","candidate_rows","row_dispositions","field_dispositions","candidate_projection_sha256"):
        require(prior[k]==PIN[k],"prior qualification parity")
    rows=[]
    reader=csv.reader(io.StringIO(raw.decode(prior["source_encoding"]),newline=""),strict=True)
    h=tuple({"ZIP CODE":"ZIP","WAIVERSTATE":"WVRSTATE"}.get(x.strip().upper(),x.strip().upper()) for x in next(reader))
    require(h==q.HEADER,"source header")
    for ordinal,values in enumerate(reader,1):
        row=dict(zip(h,(x.strip() for x in values)))
        if q.business_candidate(row)!="legal_form_candidate":
            continue
        name,city=row["BUSNAME"],row["CITY"]
        require(0<len(name)<=30 and len(city)<=20
                and all(c.isprintable() for c in name+city),"institutional source text bound")
        state,_=q.state_field(row["STATE"])
        wstate,wstatus=q.state_field(row["WVRSTATE"])
        code,authority,cstatus=code_field(row["EXCLTYPE"])
        ed,es=date_field(row["EXCLDATE"])
        rd,rs=date_field(row["REINDATE"])
        wd,ws=date_field(row["WAIVERDATE"])
        require(state is not None and es=="valid","qualified state and exclusion date")
        rows.append((ordinal,name,city,state,code,authority,cstatus,ed,es,rd,rs,wd,ws,wstate,wstatus))
    require(len(rows)==PIN["candidate_rows"],"retained row count")
    return rows

def summarize(rows):
    counts=Counter()
    previous=0
    for r in rows:
        require(len(r)==len(COLS) and isinstance(r[0],int) and previous<r[0]<=PIN["source_rows"],"ordered source ordinal")
        previous=r[0]
        require(0<len(r[1])<=30 and len(r[2])<=20 and all(c.isprintable() for c in r[1]+r[2]),"institution text")
        require(q.business_candidate({"LASTNAME":"","FIRSTNAME":"","MIDNAME":"","DOB":"","NPI":"","UPIN":"","BUSNAME":r[1]})=="legal_form_candidate","legal form")
        require(r[3] in q.STATE,"reported state")
        if r[6]=="documented_authority_form":
            require(code_field(r[4])==(r[4],r[5],r[6]),"authority form")
        else:
            require(r[4] is None and r[5] is None and r[6] in {"blank","unqualified"},"unknown code")
        for date,status in ((r[7],r[8]),(r[9],r[10]),(r[11],r[12])):
            if status=="valid":
                require(isinstance(date,str) and q.date_field(date.replace("-",""))==(date,"valid"),"valid date")
            else:
                require(date is None and status in {"blank","zero_sentinel_unqualified","unqualified"},"unknown date")
        require(r[8]=="valid","exclusion date")
        require((r[14]=="valid" and r[13] in q.STATE) or
                (r[14] in {"blank","unqualified"} and r[13] is None),"waiver state")
        for field,index in (("code",6),("exclusion_date",8),("reinstatement_date",10),("waiver_date",12),("waiver_state",14)):
            counts[field+":"+r[index]]+=1
    require(len(rows)==PIN["candidate_rows"],"archived candidate row count")
    return {"stored_rows":len(rows),"source_observations":len(rows),
            "publisher_rows_screened":PIN["source_rows"],"source_row_dispositions":PIN["row_dispositions"],
            "projection_sha256":q.digest(q.canonical(rows)),"field_dispositions":dict(sorted(counts.items())),
            "retained_columns":list(COLS),"personal_rows_retained":0,
            "personal_identifiers_retained":0,"street_addresses_retained":0,"raw_csv_retained":False,
            "confirmed_provider_links":0,"confirmed_property_links":0,"public_promotion":False,"limits":LIMIT}

def write_db(path, rows):
    require(not path.exists(),"fresh private projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE observations (source_ordinal INTEGER PRIMARY KEY,"+
                   ",".join(c+" TEXT" for c in COLS[1:])+")")
        db.executemany("INSERT INTO observations VALUES ("+",".join("?" for _ in COLS)+")",rows)
        db.commit()
    require(read_db(path)==rows,"SQLite row parity")
    return summarize(rows)

def read_db(path):
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"SQLite integrity")
        require(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()==[("observations",)],"table scope")
        require(tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==COLS,"column scope")
        rows=db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()
    summarize(rows)
    return rows

def acquire(root):
    paths={urllib.parse.urlsplit(q.INDEX).path}
    before,_=q.get(q.INDEX,paths,3_000_000)
    require(q.index_pin(before)==PIN["publisher"],"publisher edition")
    raw,transfer=q.get(PIN["publisher"]["url"],{q.CSV_PATH},q.MAX_BYTES)
    require(transfer==PIN["source"],"exact prior publisher response")
    after,_=q.get(q.INDEX,paths,3_000_000)
    require(q.index_pin(after)==PIN["publisher"],"publisher edition stability")
    rows=project(raw)
    del raw
    path=root/"projection.sqlite3"
    summary=write_db(path,rows)
    publisher={"kind":"oig_leie_202610_institutional_projection","sha256":DIGEST,
               "edition":PIN["publisher"],"source":transfer,
               "qualification_run":PIN["qualification_run"],"qualification_artifact":PIN["qualification_artifact"],
               "prior_candidate_sha256":PIN["candidate_projection_sha256"],"authority_reference":AUTHORITIES,
               "source_use_scope":"OIG documents local database use. Private minimal business-source projection only; specific identity verification and public commercial reuse remain separate."}
    audit={"publisher":publisher,"summary":summary,"projection_sha256":sha(path),"projection_bytes":path.stat().st_size,"reuse_review":"pending"}
    return publisher,path,audit

def restore(store,national,root):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    files={f["path"]:f for f in rec["files"]}
    db=root/"restored.sqlite3"; audit_path=root/"restored-audit.json"
    for dest,name in ((db,"projection.sqlite3"),(audit_path,"audit.json")):
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+name,files[name],dest)
    audit=json.loads(audit_path.read_bytes())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"]
            and summarize(read_db(db))==rec["summary"] and audit["projection_sha256"]==sha(db)
            and audit["projection_bytes"]==db.stat().st_size and rec["publisher"]["sha256"]==DIGEST
            and rec["public_promotion"] is False,"restored archive evidence")
    ext.unchanged(store,national)
    return rec

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--receipt",type=Path,required=True)
    parser.add_argument("--restore-only",action="store_true")
    args=parser.parse_args(); stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh receipt")
        a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            stage="national_manifest";national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="leie-institutional-") as td:
                root=Path(td);downloads=0
                if not args.restore_only and storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete prior release")
                    stage="exact_source_projection";publisher,db,audit=acquire(root);downloads=1
                    stage="immutable_archive";storage.publish(store,KEY,publisher,db,audit,root,national)
                stage="verified_restore";rec=restore(store,national,root)
            out={"status":"PASS","receipt":rec,"publisher_csv_downloads":downloads,"independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as fp:fp.write(a.encode(out))
            print("FACILITYSIGNAL_LEIE_PRIVATE_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        parser.exit(1,"LEIE private archive stopped at "+stage+"; no source record values emitted.\n")

if __name__=="__main__":
    main()
