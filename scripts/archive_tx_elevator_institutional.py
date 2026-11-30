"""FS-112: Texas public elevator export, private institutional candidate projection.

The publisher specifies a 19-column ASCII comma/quote-delimited export.
Retain only exact public CMS institutional building text candidates. No owner,
contact, serial, precise coordinate, floor/drive or internal-location data.
"""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import tempfile
import urllib.request
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from datetime import datetime,timezone
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import archive_epa_frs_institutional as frs
from scripts.archive_state_equipment_directory import date_state

KEY="tx-elevator-institutional-candidates"
URL="https://www.tdlr.texas.gov/Elevator_SearchApp/Elevator/ExportCsv"
DOC="https://www.tdlr.texas.gov/Elevator_SearchApp/Home/SearchHelp"
MAX_BYTES=40000000
MAX_ROWS=250000
# Source position contract from the official help page. The labels below are
# canonical internal aliases, not a claim of a CSV header.
FIELDS=["tdlr_id","building_number","decal","building_name","building_name2",
        "address1","address2","city","zip","county","owner_name","contact_name",
        "last_certified_inspection","next_inspection","last_five_year_test",
        "equipment_type","drive_type","number_of_floors","year_installed"]
COLS=["source_ordinal","tdlr_id","building_number","decal","reported_equipment_type",
      "reported_last_inspection","reported_next_inspection","reported_last_five_year_test","reported_install_year"]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):raise ValueError("Texas elevator unexpected redirect")

def acquire(path):
    req=urllib.request.Request(URL,headers={"User-Agent":"FacilitySignal institutional data research/1.0",
                                            "Accept":"text/csv,application/octet-stream,text/plain","Accept-Encoding":"identity"})
    h=hashlib.sha256();n=0
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=90) as res,path.open("xb") as out:
        require(res.geturl()==URL and res.status==200 and res.headers.get("Content-Encoding","identity").lower()=="identity",
                "Texas elevator response scope")
        require(res.headers.get_content_type() in ("text/csv","application/csv","application/octet-stream","text/plain","application/vnd.ms-excel"),
                "Texas elevator media type")
        length=res.headers.get("Content-Length")
        if length:require(0<int(length)<=MAX_BYTES,"Texas elevator byte cap")
        while chunk:=res.read(128*1024):
            n+=len(chunk);require(n<=MAX_BYTES,"Texas elevator byte cap");h.update(chunk);out.write(chunk)
        require(n>0 and (not length or int(length)==n),"Texas elevator incomplete transfer")
        return {"url":URL,"bytes":n,"sha256":h.hexdigest(),"etag":res.headers.get("ETag"),
                "last_modified":res.headers.get("Last-Modified"),"retrieved_at":datetime.now(timezone.utc).isoformat()}

def clean(v,bound=100):
    require(isinstance(v,str) and len(v)<=bound and not any(ord(c)<32 for c in v),"Texas elevator retained literal")
    return v

def token(v):
    s=v.strip()
    return s if re.fullmatch(r"[0-9]{1,20}",s) else None

def directory():
    full,pins,_=frs.load_directory()
    result={k:tuple(sorted(v)) for k,v in full.items() if k[3]=="TX"}
    return result,pins

def matching_keys(row,index):
    # No dropping second address/name lines. Exact source text only. Consider
    # the publisher's two building-name lines as separate candidates, not aliases
    # proven to denote the same legal entity.
    address=" ".join(v.strip() for v in (row["address1"],row["address2"]) if v.strip())
    names=[row["building_name"]]
    if row["building_name2"].strip():names.append(row["building_name"]+" "+row["building_name2"])
    found=set()
    for name in names:
        key=frs.identity(name,address,row["city"],"TX",row["zip"])
        if key:found.update(index.get(key,()))
    return tuple(sorted(found))

def parse(path,index):
    source_counts=Counter();date_counts={k:Counter() for k in FIELDS[12:15]};width=Counter()
    records=[];pairs=[];seen=set();headers=0
    with path.open(encoding="ascii",errors="strict",newline="") as f:
        for ordinal,values in enumerate(csv.reader(f,strict=True),1):
            require(ordinal<=MAX_ROWS,"Texas elevator row cap")
            if ordinal==1 and len(values)==19 and frs.normalize(values[0]).replace(" ","") in {"tdlrid","id"} and "decal" in frs.normalize(values[2]):
                headers=1;continue
            require(len(values)==len(FIELDS),"Texas elevator source column count")
            source_counts["input_rows"]+=1;width[len(values)]+=1
            row=dict(zip(FIELDS,values,strict=True))
            for k in date_counts:date_counts[k][date_state(row[k])]+=1
            match=matching_keys(row,index)
            if not match:source_counts["no_eligible_exact_candidate"]+=1;continue
            ids=[token(row[k]) for k in FIELDS[:3]]
            if None in ids:source_counts["matched_key_review"]+=1;continue
            key=ids[0]
            require(key not in seen,"Texas elevator repeated retained TDLR ID")
            seen.add(key)
            vals=[ordinal,*ids,*[clean(row[k]) for k in ("equipment_type","last_certified_inspection","next_inspection","last_five_year_test","year_installed")]]
            records.append(tuple(vals));pairs.extend((ordinal,*x) for x in match)
            source_counts["retained"]+=1
    require(source_counts["input_rows"]>0 and source_counts["input_rows"]==sum(source_counts[k] for k in
            ("no_eligible_exact_candidate","matched_key_review","retained")) and records,"Texas elevator source reconciliation")
    require(all(sum(v.values())==source_counts["input_rows"] for v in date_counts.values()),"Texas elevator date count")
    return records,pairs,{"input_rows":source_counts["input_rows"],"source_dispositions":dict(source_counts),
                         "source_header_rows":headers,"source_width_counts":{str(k):v for k,v in width.items()},
                         "source_date_states":{k:dict(v) for k,v in date_counts.items()}}

def summarize(records,pairs):
    require(len(records)>0 and len({r[0] for r in records})==len({r[1] for r in records})==len(records),
            "Texas elevator projection identity")
    require(len(pairs)==len(set(pairs)) and {r[0] for r in pairs}=={r[0] for r in records},
            "Texas elevator candidate membership")
    require(all(d in frs.PACKS and st=="TX" and re.fullmatch(r"[A-Za-z0-9]{6}",ccn) for _,d,st,ccn in pairs),
            "Texas elevator provider domain")
    for r in records:
        require(len(r)==len(COLS) and all(token(v)==v for v in r[1:4]),"Texas elevator registration scope")
        for v in r[4:]:clean(v)
    byrow=Counter(r[0] for r in pairs)
    return {"stored_rows":len(records),"candidate_pair_rows":len(pairs),
            "distinct_source_building_numbers":len({r[2] for r in records}),
            "distinct_source_decal_literals":len({r[3] for r in records}),
            "distinct_candidate_provider_keys":len({r[1:] for r in pairs}),
            "ambiguous_candidate_rows":sum(n>1 for n in byrow.values()),
            "retained_date_states":{k:dict(Counter(date_state(r[i]) for r in records)) for i,k in zip((5,6,7),FIELDS[12:15])},
            "confirmed_physical_property_links":0,"confirmed_current_compliance":0,"owner_contact_address_retained":0,
            "public_promotion":False,"scope":"Publisher registration observations selected by exact institutional name/street/city/state/ZIP5 text. Source reports coverage gaps. IDs and dates are source literals; not a unique operating equipment count, verified property, current compliance or overdue determination."}

def project(records,pairs,out):
    require(not out.exists(),"Texas elevator projection exists")
    summary=summarize(records,pairs)
    with closing(sqlite3.connect(out)) as db:
        db.execute("CREATE TABLE equipment(source_ordinal INTEGER PRIMARY KEY,"+",".join(k+" TEXT NOT NULL" for k in COLS[1:])+")")
        db.execute("CREATE UNIQUE INDEX equipment_tdlr ON equipment(tdlr_id)")
        db.execute("CREATE TABLE provider_candidates(source_ordinal INTEGER,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(source_ordinal,dataset,provider_state,ccn))")
        db.executemany("INSERT INTO equipment VALUES ("+",".join("?" for _ in COLS)+")",records)
        db.executemany("INSERT INTO provider_candidates VALUES (?,?,?,?)",pairs)
        db.commit();check_integrity(db)
    return summary

def verify(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require([r[1] for r in db.execute("PRAGMA table_info(equipment)")]==COLS,"Texas elevator restored schema")
        rows=db.execute("SELECT * FROM equipment ORDER BY source_ordinal").fetchall()
        pairs=db.execute("SELECT * FROM provider_candidates ORDER BY 1,2,3,4").fetchall()
        actual=summarize(rows,pairs)
        require(all(summary[k]==v for k,v in actual.items()),"Texas elevator restored summary")
    return len(rows)

def run(store,national,root):
    index,pins=directory();raw=root/"source.csv";again=root/"repeat.csv"
    first=acquire(raw);second=acquire(again)
    require(first["sha256"]==second["sha256"] and first["bytes"]==second["bytes"] and
            all(first[k]==second[k] for k in ("etag","last_modified")),"Texas elevator export changed during independent read")
    again.unlink()
    records,pairs,screen=parse(raw,index)
    require(sha(raw)==first["sha256"],"Texas elevator source mutation");raw.unlink()
    identity={"raw_sha256":first["sha256"],"directory_pins":pins,"projector_version":1,
              "scope":"source-native Texas institutional candidate equipment records"}
    source={"kind":"texas_elevator_institutional_projection","identity":identity,
            "sha256":hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "publisher_downloads":[first,second],"documentation":DOC}
    out=root/"projection.sqlite3";summary={**project(records,pairs,out),**screen}
    rec=storage.existing(store,KEY,source["sha256"])
    if rec:require(rec["summary"]==summary and rec["publisher"]["identity"]==identity,"Texas elevator existing receipt drift")
    else:
        audit={"publisher":source,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,
               "reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and
            audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"Texas elevator restored receipt")
    n=verify(restored/"projection.sqlite3",summary);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_rows":n,"checksum_files":2,
             "sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"Texas elevator receipt exists");archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="tx-elevator-institutional-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_TX_ELEVATOR_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_TX_ELEVATOR_FAILED",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),
               "detail":str(e) if isinstance(e,ValueError) and str(e).startswith("Texas elevator ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
