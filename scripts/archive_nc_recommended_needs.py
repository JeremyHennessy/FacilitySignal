"""Exact-edition private projection of draft NC 2027 recommended needs.

Separate service-area and facility recommendation grains. Facility names,
raw PDF, individual/contact data and inferred identity links are not stored.
No project approvals, purchase intent, capacity or equipment status inferred.
"""
import argparse
import hashlib
import io
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import qualify_nc_recommended_needs as q

KEY="nc-smfp-2027-recommended-needs"
DIGEST="72770400be94d665cbfbf73b3bdb788084b4a47ff7523e38ddb88bb83472e62b"
SIZE=156390
SENSITIVE=re.compile(r"shelter|domestic[\s_-]*violence|battered|carceral|correctional|detention|prison|confidential|protected[\s_-]*location|safe[\s_-]*house",re.I)
AREA_COLS=("page","table_row","type_literal","service_area_literal","chapter_literal","table_literal","need_literal","application_due_literal","review_begin_literal","unit")
FAC_COLS=("page","table_row","county_literal","fid_literal","provider_literal","need_literal","unit")
UNIT={k:("beds" if k.endswith("Beds") else "recommended_equipment_units") for k in q.CONTRACT}
def identity():
    return {"projector_version":1,"url":q.URL,"source_sha256":DIGEST,"source_bytes":SIZE}
def extract(tables):
    require(len(tables)==3,"NC needs archive page count")
    q.area_table(tables[0]);q.dialysis_tables(tables[1:])
    area=[];facility=[]
    for idx,raw in enumerate(tables[0][1:],2):
        r=q.row_values(raw)
        if r[0]=="ESRD Facility Station Needs":continue
        require(not SENSITIVE.search(r[1]),"NC needs archive sensitive area")
        area.append((1,idx,*r,UNIT[r[0]]))
    for page,table in enumerate(tables[1:],2):
        for idx,raw in enumerate(table[1:],2):
            r=q.row_values(raw)
            if re.fullmatch(r"Total [0-9]+ Facilities [0-9]+"," ".join(x for x in r if x)):continue
            county,fid,provider,name,n=r
            require(not SENSITIVE.search(name) and not SENSITIVE.search(county),"NC needs archive sensitive facility")
            facility.append((page,idx,county,fid,provider,n,"dialysis_stations"))
    return area,facility
def summarize(area,facility):
    require(len(area)==34 and len(facility)==62,"NC needs archive row totals")
    require(len({r[:2] for r in area})==34 and len({r[:2] for r in facility})==62,"NC needs archive source ordinals")
    counts=Counter();units=Counter();due=Counter()
    seen=set()
    for p,i,typ,loc,c,t,n,d,e,u in area:
        require(p==1 and 2<=i<=36 and typ in q.CONTRACT and loc and len(loc)<=100 and not SENSITIVE.search(loc),"NC needs archive area domain")
        require((c,t)==q.CONTRACT[typ][:2] and u==UNIT[typ] and (typ,loc) not in seen,"NC needs archive area contract")
        seen.add((typ,loc))
        dd,ee=q.draft_date(d),q.draft_date(e)
        require(dd<ee and ee.day==1,"NC needs archive date order")
        counts[typ]+=1;units[typ]+=q.positive(n);due[str(dd.month).zfill(2)]+=1
    require({k:(counts[k],units[k]) for k in counts}=={k:v[2:] for k,v in q.CONTRACT.items()},"NC needs archive area quantities")
    fids=set();providers=set();counties=set();stations=0;pages=Counter()
    for p,i,c,fid,pr,n,u in facility:
        require(p in (2,3) and 2<=i<=48 and c and len(c)<=100 and not SENSITIVE.search(c) and u=="dialysis_stations","NC needs archive facility domain")
        require(re.fullmatch(r"[0-9]{6}",fid) and re.fullmatch(r"34-[0-9]{4}",pr),"NC needs archive native ids")
        require(fid not in fids and pr not in providers,"NC needs archive duplicate ids")
        fids.add(fid);providers.add(pr);counties.add(c);stations+=q.positive(n);pages[p]+=1
    require(pages=={2:47,3:15} and stations==433 and len(counties)==35,"NC needs archive dialysis totals")
    rows={"area":[list(r) for r in sorted(area)],"facility":[list(r) for r in sorted(facility)]}
    return {"stored_rows":96,"area_recommendation_rows":34,"facility_recommendation_rows":62,
            "area_recommendations_by_type":dict(sorted(counts.items())),
            "recommended_units_by_type":dict(sorted(units.items())),
            "application_due_month_counts":dict(sorted(due.items())),
            "recommended_dialysis_stations":stations,"distinct_county_literals":len(counties),
            "distinct_fid_literals":len(fids),"distinct_provider_literals":len(providers),
            "projected_rows_sha256":hashlib.sha256(archive.encode(rows)).hexdigest(),
            "planning_year":2027,"publication_state":"draft_recommended_not_governor_approved",
            "raw_pdf_retained":False,"facility_name_retained":False,"individual_contact_fields_retained":0,
            "confirmed_facility_links":0,"confirmed_property_links":0,"public_promotion":False,
            "scope":"Draft planning recommendations only. Area/type and facility recommendation grains distinct. Native IDs are not linked or verified as equivalent. No approval, purchasing intent, installed equipment or operating capacity."}
def project(area,facility,path):
    result=summarize(area,facility)
    require(not path.exists(),"NC needs archive projection exists")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE area_recommendations(page INTEGER,table_row INTEGER,type_literal TEXT,service_area_literal TEXT,chapter_literal TEXT,table_literal TEXT,need_literal TEXT,application_due_literal TEXT,review_begin_literal TEXT,unit TEXT,PRIMARY KEY(page,table_row),UNIQUE(type_literal,service_area_literal))")
        db.execute("CREATE TABLE facility_recommendations(page INTEGER,table_row INTEGER,county_literal TEXT,fid_literal TEXT UNIQUE,provider_literal TEXT UNIQUE,need_literal TEXT,unit TEXT,PRIMARY KEY(page,table_row))")
        db.executemany("INSERT INTO area_recommendations VALUES("+",".join("?" for _ in AREA_COLS)+")",area)
        db.executemany("INSERT INTO facility_recommendations VALUES("+",".join("?" for _ in FAC_COLS)+")",facility)
        db.commit();check_integrity(db)
    return result
def restore_projection(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"area_recommendations","facility_recommendations"},"NC needs archive restored tables")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(area_recommendations)"))==AREA_COLS and tuple(r[1] for r in db.execute("PRAGMA table_info(facility_recommendations)"))==FAC_COLS,"NC needs archive restored schema")
        a=db.execute("SELECT * FROM area_recommendations ORDER BY page,table_row").fetchall()
        f=db.execute("SELECT * FROM facility_recommendations ORDER BY page,table_row").fetchall()
        require(summarize(a,f)==summary,"NC needs archive restored summary")
    return len(a),len(f)
def acquire(root):
    import pdfplumber
    raw,validators=q.download()
    require(len(raw)==SIZE and hashlib.sha256(raw).hexdigest()==DIGEST,"NC needs archive exact edition drift")
    proof=q.profile(raw)
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        tables=[page.extract_tables()[0] for page in pdf.pages]
    a,f=extract(tables)
    db=root/"projection.sqlite3";s=project(a,f,db)
    require(s["area_recommendations_by_type"]==proof["area_recommendations_by_type"] and s["recommended_units_by_type"]==proof["recommended_units_by_type"] and s["application_due_month_counts"]==proof["application_due_month_counts"] and s["recommended_dialysis_stations"]==proof["dialysis"]["recommended_dialysis_stations"],"NC needs archive qualification reconciliation")
    restore_projection(db,s)
    meta={"kind":"nc_smfp_draft_recommended_needs_exact_edition","sha256":DIGEST,"identity":identity(),
          "url":q.URL,"catalog":q.CATALOG,"source_bytes":SIZE,"validators":validators,
          "retrieved_at":datetime.now(timezone.utc).isoformat(),"reuse_review":"pending",
          "publisher_use":"official draft planning schedule; private restricted projection only"}
    return meta,db,s
def run(store,national,root):
    rec=storage.existing(store,KEY,DIGEST);reused=rec is not None
    if rec is None:
        meta,db,s=acquire(root)
        rec=storage.publish(store,KEY,meta,db,{"publisher":meta,"summary":s,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"reuse_review":"pending","public_promotion":False},root,national)
    else:require(rec["publisher"]["identity"]==identity(),"NC needs archive existing identity")
    recovered=root/"restored";recovered.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,recovered/f["path"])
    audit=json.loads((recovered/"audit.json").read_text());db=recovered/"projection.sqlite3"
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(db),"NC needs archive restored receipt")
    a,f=restore_projection(db,rec["summary"]);ext.unchanged(store,national)
    return {"receipt":rec,"existing_release_reused":reused,"publisher_pdfs_acquired":0 if reused else 1,
            "independent_restore":{"status":"PASS","checksum_files":2,"sqlite_integrity":"passed","restored_observations":a+f,"area_rows":a,"facility_rows":f,"public_promotion":False}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"NC needs archive receipt exists");archive.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="nc-needs-private-") as d:r=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(r))
        print("FACILITYSIGNAL_NC_RECOMMENDED_NEEDS_PRIVATE_VERIFIED",json.dumps(r,sort_keys=True),flush=True)
    finally:store.close()
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("FACILITYSIGNAL_NC_RECOMMENDED_NEEDS_PRIVATE_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if isinstance(e,ValueError) and str(e).startswith("NC needs archive ") else "",flush=True)
        raise SystemExit(1) from None
