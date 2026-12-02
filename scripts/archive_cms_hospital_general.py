"""Recover exact Hospital General Information source literals into the existing private archive.

No patient records, private telephone values, current-quality inference, new
property linkage, public promotion, or national pointer changes.
"""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

import azure_national_archive as a
import facilitysignal as fs
from build_combined import require, sha
from qualified_data_use import source_rows, compare_directory
from restore_snapshot import LOCK, load_lock, materialize
from scripts import azure_source_archive as storage, azure_verified_extension as ext

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-hospital-general-2026-11-12-full-fields"
DIGEST="ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559"
RELEASE="2026-11-12"
COUNT=5435
OVERLAY=ROOT/"research/hospital_column_semantics_20261126.json"
DIRECTORY="web/public-directory/hospital.json"
DIRECTORY_SHA="222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"
LIMITS=("Source-native CMS institutional and aggregate clinical context. Raw telephone "
        "values excluded under prior presence-only hold. Footnote codes retained literally, "
        "not interpreted. Official quality stars are not infrastructure risk. No current "
        "operating status, individual patient review, property linkage or public promotion.")

def canonical(x):
    return json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(",",":"))

def pins():
    pin=next(x for x in load_lock(LOCK)["sources"] if x["key"]=="hospital")
    overlay=json.loads(OVERLAY.read_bytes())
    fields=overlay["fields"]
    require(pin["sha256"]==overlay["source_sha256"]==DIGEST and
            pin["release"]==overlay["release"]==RELEASE and
            pin["stored_rows"]==pin["input_rows"]==overlay["rows"]==COUNT and
            pin["excluded_rows"]==0,"source edition")
    require(len(fields)==38 and [f["ordinal"] for f in fields]==list(range(1,39)) and
            len({f["field"] for f in fields})==38 and
            fields[7]["field"]=="Telephone Number" and
            fields[7]["application_disposition"]=="restricted_presence_only" and
            fields[12]["field"]=="Hospital overall rating","field inventory")
    require(sha(ROOT/DIRECTORY)==DIRECTORY_SHA,"directory pin")
    return pin,fields

def state(raw):
    v=raw.strip()
    return "blank" if not v else "not_available" if v.casefold()=="not available" else "other_nonblank"

def literal(f,raw):
    require(isinstance(raw,str) and len(raw)<=2048 and
            all(c.isprintable() or c in "\t\r\n" for c in raw),"bounded literal")
    v=raw.strip();kind=f["kind"]
    if kind=="clinical_rating":
        require(v in {"1","2","3","4","5"} or state(raw)!="other_nonblank","rating domain")
    elif kind in {"clinical_group_count","clinical_facility_count","clinical_comparison_count"}:
        require(state(raw)!="other_nonblank" or re.fullmatch(r"[0-9]+",v),"measure-count domain")
    elif kind=="clinical_footnote":
        require(not v or re.fullmatch(r"[0-9]+(?:[\s,;]+[0-9]+)*",v),"footnote grammar")
    return raw

def project_values(raw,fields):
    values=[];phone=None
    for f in fields:
        x=raw[f["field"]]
        if f["kind"]=="restricted_presence":
            require(f["field"]=="Telephone Number" and isinstance(x,str),"restricted field")
            phone=bool(x.strip());values.append(None)
        else: values.append(literal(f,x))
    require(type(phone) is bool,"telephone presence")
    return values,phone

def identity(values,fields):
    raw={fs.clean_key(f["field"]):v.strip() for f,v in zip(fields,values) if v is not None}
    v=fs.normalize_facility("hospital",raw)
    return dict(zip(("ccn","name","address","city","state","zip"),v[1:7]))

def inventory(fields):
    return [{"ordinal":f["ordinal"],"field":f["field"],"meaning":f["meaning"],"unit":f["unit"],"kind":f["kind"],
             "type":"boolean presence only" if f["kind"]=="restricted_presence" else "source-native text",
             "grain":"published hospital provider record",
             "measurement_period":"source edition; measure-specific periods not supplied in this file",
             "missing_value_policy":"preserve publisher literals; blank and Not Available distinct",
             "suppression_policy":"no inferred reason; footnote interpretation pending",
             "source_id":"xubh-q36u",
             "disposition":"restricted_presence_only" if f["kind"]=="restricted_presence" else "private_source_literal",
             "excluded_reason":"existing telephone presence-only restriction" if f["kind"]=="restricted_presence" else None,
             "application_accessibility":"not established by archive",
             "prior_qualification":f["application_disposition"]} for f in fields]

def summarize(rows,fields,directory,count=COUNT,check_profile=True):
    require(len(rows)==count and [r[0] for r in rows]==list(range(1,count+1)),"source ordinals")
    profiles=[Counter() for _ in fields];ratings=Counter();normalized={}
    for ordinal,ccn,st,values,phone in rows:
        require(type(phone) is bool and len(values)==len(fields),"row shape")
        ident=identity(values,fields)
        require((ccn,st)==(ident["ccn"],ident["state"]) and (ccn,st) not in normalized,"source provider key")
        normalized[(ccn,st)]=({},ident)
        for i,(f,v) in enumerate(zip(fields,values)):
            if f["kind"]=="restricted_presence":
                require(v is None,"telephone literal prohibited")
                profiles[i]["nonblank" if phone else "blank"]+=1
            else:
                literal(f,v);profiles[i][state(v)]+=1
        ratings[values[12].strip()]+=1
    compare_directory(directory,{"key":"hospital","release":RELEASE},normalized)
    if check_profile:
        for f,c in zip(fields,profiles):
            require(dict(c)==(f["presence_only"] if f["kind"]=="restricted_presence" else f["profile_states"]),
                    "prior per-field population parity")
        require(sum(ratings.get(str(i),0) for i in range(1,6))==3166 and
                sum(n for k,n in ratings.items() if state(k)=="not_available")==2269,"rating availability parity")
    return {"stored_rows":len(rows),"source_observations":len(rows),"source_columns":len(fields),
            "exact_literal_columns":sum(f["kind"]!="restricted_presence" for f in fields),
            "restricted_presence_columns":sum(f["kind"]=="restricted_presence" for f in fields),
            "exact_directory_source_keys":len(normalized),"unmatched_source_keys":0,
            "field_inventory":inventory(fields),"field_value_states":{f["field"]:dict(c) for f,c in zip(fields,profiles)},
            "official_rating_literal_counts":dict(ratings),
            "projected_rows_sha256":hashlib.sha256(canonical(rows).encode("ascii")).hexdigest(),
            "raw_csv_retained":False,"telephone_literals_retained":0,"patient_records_retained":0,
            "confirmed_property_links":0,"public_promotion":False,"limits":LIMITS}

def field_rows(fields):
    return [(f["ordinal"],f["field"],f["disposition"],canonical(f)) for f in inventory(fields)]

def read_db(path,fields):
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"SQLite integrity")
        require(db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()==
                [("field_inventory",),("observations",)],"table scope")
        require(db.execute("SELECT ordinal,source_name,disposition,definition_json FROM field_inventory ORDER BY ordinal").fetchall()==field_rows(fields),"field inventory parity")
        out=[]
        for o,c,s,v,p in db.execute("SELECT source_ordinal,ccn,state,values_json,phone_present FROM observations ORDER BY source_ordinal"):
            require(type(p) is int and p in (0,1),"presence domain")
            out.append((o,c,s,json.loads(v),bool(p)))
        return out

def write_db(path,rows,fields):
    require(not path.exists(),"fresh projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE field_inventory (ordinal INTEGER PRIMARY KEY,source_name TEXT UNIQUE NOT NULL,disposition TEXT NOT NULL,definition_json TEXT NOT NULL)")
        db.execute("CREATE TABLE observations (source_ordinal INTEGER PRIMARY KEY,ccn TEXT NOT NULL,state TEXT NOT NULL,values_json TEXT NOT NULL,phone_present INTEGER NOT NULL CHECK(phone_present IN (0,1)),UNIQUE(ccn,state))")
        db.executemany("INSERT INTO field_inventory VALUES(?,?,?,?)",field_rows(fields))
        db.executemany("INSERT INTO observations VALUES(?,?,?,?,?)",[(o,c,s,canonical(v),int(p)) for o,c,s,v,p in rows])
        db.commit()
    require(read_db(path,fields)==rows,"SQLite exact row and field parity")

def acquire(root,national,store):
    pin,fields=pins()
    matches=[r for r in national["files"].values() if r["sha256"]==DIGEST and r["bytes"]==pin["bytes"]]
    require(len(matches)<=1,"ambiguous exact archived source")
    if matches:
        raw=root/"hospital.csv";r=matches[0]
        ext.fetch_verified(store,national["receipt"]["payload_prefix"]+"/"+r["path"],r,raw)
        downloads=0
    else:
        # Existing national archive contains a reduced directory/database, not the raw source.
        raw=materialize(pin,None,root,True);downloads=1
    a.verify(store,national["receipt"]["payload_prefix"]+"/"+DIRECTORY,national["files"][DIRECTORY])
    require(national["files"][DIRECTORY]["sha256"]==DIRECTORY_SHA,"national directory pin")
    directory=json.loads((ROOT/DIRECTORY).read_bytes())
    source=source_rows(raw,pin,[f["field"] for f in fields])
    compare_directory(directory,pin,source)
    rows=[]
    for ordinal,((ccn,st),(raw_row,_)) in enumerate(source.items(),1):
        values,phone=project_values(raw_row,fields)
        rows.append((ordinal,ccn,st,values,phone))
    summary=summarize(rows,fields,directory)
    db=root/"projection.sqlite3";write_db(db,rows,fields)
    require(summarize(read_db(db,fields),fields,directory)==summary,"normalized row parity")
    publisher={"kind":"cms_hospital_general_source_literal_projection","sha256":DIGEST,"edition":RELEASE,
               "dataset_id":"xubh-q36u","source":pin,"field_overlay_sha256":sha(OVERLAY),
               "directory_sha256":DIRECTORY_SHA,"source_use_scope":"CMS government data; existing restrictions retained",
               "source_rows":COUNT,"source_columns":len(fields)}
    audit={"publisher":publisher,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"summary":summary}
    return publisher,db,audit,downloads

def restore(store,national,root):
    pin,fields=pins();rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    files={f["path"]:f for f in rec["files"]}
    db=root/"restored.sqlite3";audit_path=root/"restored-audit.json"
    for dest,name in ((db,"projection.sqlite3"),(audit_path,"audit.json")):
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+name,files[name],dest)
    audit=json.loads(audit_path.read_bytes());directory=json.loads((ROOT/DIRECTORY).read_bytes())
    require(audit["publisher"]==rec["publisher"] and rec["publisher"]["source"]==pin and
            rec["publisher"]["field_overlay_sha256"]==sha(OVERLAY) and
            audit["summary"]==rec["summary"]==summarize(read_db(db,fields),fields,directory) and
            audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size and
            rec["public_promotion"] is False,"restored field and association parity")
    ext.unchanged(store,national)
    return rec

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--restore-only",action="store_true")
    args=p.parse_args();stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh receipt")
        a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            stage="national_manifest";national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cms-hospital-fields-") as d:
                root=Path(d);downloads=0
                if not args.restore_only and storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete prior release")
                    stage="recover_missing_source_fields";publisher,db,audit,downloads=acquire(root,national,store)
                    stage="immutable_archive";storage.publish(store,KEY,publisher,db,audit,root,national)
                stage="verified_restore";rec=restore(store,national,root)
            out={"status":"PASS","receipt":rec,"publisher_csv_downloads":downloads,
                 "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("CMS_HOSPITAL_GENERAL_PRIVATE_ARCHIVE",json.dumps({
                "status":"PASS","source_sha256":DIGEST,"source_rows":rec["summary"]["stored_rows"],
                "literal_fields":rec["summary"]["exact_literal_columns"],
                "restricted_presence_fields":rec["summary"]["restricted_presence_columns"],
                "publisher_csv_downloads":downloads,"public_promotion":False}),flush=True)
        finally:store.close()
    except Exception as error:
        p.exit(1,"Hospital General Information archive stopped at "+stage+" ("+type(error).__name__+"); no source row values emitted.\n")

if __name__=="__main__":
    main()
