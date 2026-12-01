"""Florida DBPR elevator licensure: strictly qualified private projection.

Source: HR Elevators, not the inspector, company or permit extracts.
Source-native license identifiers are not confirmed physical assets.
Raw owner, contact, address, technical and maintenance data are discarded.
"""
import argparse,csv,hashlib,json,os,re,sqlite3,tempfile,urllib.request
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path

import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import archive_epa_frs_institutional as frs
from scripts.archive_state_equipment_directory import date_state

URL="https://www2.myfloridalicense.com/sto/file_download/extracts/elevator.csv"
DOC="https://www2.myfloridalicense.com/elevator-safety/public-records/"
KEY="fl-elevator-licensure-candidates"
FIELDS=tuple("""board occupation licensee rank class_code class_description mailing_address mailing_address2 mailing_address3 mailing_city mailing_state mailing_zip mailing_county mailing_phone business location_address location_address2 location_address3 location_city location_state location_zip location_county location_phone license status_code status_description expiry last_passed landings capacity installed fire_key_description fire_key_code manufacturer installer building_type speed_up speed_down travel two_stop maintenance_modifier maintenance_license maintenance_name alternate_power_description alternate_power_code insurance_expiry""".split())
COLS=("source_ordinal","license_number","reported_class_code","reported_status_code","reported_expiry_date","reported_last_passed_date")
MAX_BYTES=250_000_000
MAX_ROWS=500_000
CLASS=set("01 02 03 04 05 06 07 08 09 10 11 12 14 15 16 17 18".split())
STATUS=set("20 21 22 30 31 32 42 45 46 47 48 49 92".split())

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def response(method):
    req=urllib.request.Request(URL,method=method,headers={"User-Agent":"FacilitySignal source qualification","Accept":"text/csv,application/octet-stream,text/plain","Accept-Encoding":"identity"})
    return urllib.request.build_opener(NoRedirect()).open(req,timeout=90)

def metadata(r):
    require(r.geturl()==URL and r.headers.get("Content-Encoding","identity").lower()=="identity","FL transport scope")
    length=r.headers.get("Content-Length")
    return {"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified"),"bytes":int(length) if length else None}

def head():
    with response("HEAD") as r:return metadata(r)

def download(path,before):
    with response("GET") as r,path.open("xb") as f:
        m=metadata(r)
        require(r.status==200 and r.headers.get_content_type() in {"text/csv","text/plain","application/octet-stream","application/csv","application/vnd.ms-excel"},"FL transport media type")
        n=0;h=hashlib.sha256()
        while chunk:=r.read(1024*1024):
            n+=len(chunk);require(n<=MAX_BYTES,"FL download bound");h.update(chunk);f.write(chunk)
        require(0<n and m["bytes"] in (None,n),"FL transfer completeness")
    require(bool(before["etag"] or before["last_modified"]) and all(m[k]==v for k,v in before.items() if v is not None) and head()==before,"FL publisher edition drift")
    return {"url":URL,"sha256":h.hexdigest(),"bytes":n,"etag":m["etag"],"last_modified":m["last_modified"]}

def safe_literal(v):
    v=v.strip()
    require(len(v)<=100 and all(ord(c)>=32 and not 127<=ord(c)<=159 for c in v),"FL retained literal domain")
    return v

def classified(v,allowed):
    v=v.strip()
    return v if v in allowed else "blank" if not v else "unreviewed_code"

def matching(row,index):
    address=" ".join(row[k].strip() for k in ("location_address","location_address2","location_address3") if row[k].strip())
    ident=frs.identity(row["business"],address,row["location_city"],row["location_state"],row["location_zip"])
    return tuple(sorted(set(index.get(ident,())))) if ident and ident[3]=="FL" else ()

def scan(f,index):
    records=[];pairs=[];counts=Counter();classes=Counter();statuses=Counter();dates={k:Counter() for k in ("expiry","last_passed")};fields=Counter();width=None
    for n,values in enumerate(csv.reader(f,strict=True),1):
        require(n<=MAX_ROWS,"FL row bound")
        # Publisher's final insurance field applies only to CEIs. No other
        # positional omissions are accepted; require uniform reviewed width.
        require(len(values) in (45,46),"FL undocumented row width "+str(len(values)))
        require(width in (None,len(values)),"FL mixed row widths");width=len(values)
        row=dict(zip(FIELDS,values+[""]*(46-len(values))))
        require(row["board"].strip()=="210" and row["occupation"].strip()=="2101" and row["rank"].strip()=="ELEV","FL published elevator discriminator")
        require(not row["insurance_expiry"].strip(),"FL CEI-only field populated")
        require(all(not any(ord(c)<32 and c not in "\r\n\t" or 127<=ord(c)<=159 for c in v) for v in values),"FL decoder control-character review")
        counts["input_rows"]+=1
        for k,v in row.items():fields[k]+=bool(v.strip())
        classes[classified(row["class_code"],CLASS)]+=1
        statuses[classified(row["status_code"],STATUS)]+=1
        for k in dates:dates[k][date_state(row[k])]+=1
        match=matching(row,index)
        if not match:counts["no_exact_institutional_candidate"]+=1;continue
        license_number=row["license"].strip()
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./ -]{0,99}",license_number):counts["license_review"]+=1;continue
        records.append((n,license_number,safe_literal(row["class_code"]),safe_literal(row["status_code"]),safe_literal(row["expiry"]),safe_literal(row["last_passed"])))
        pairs.extend((n,*p) for p in match);counts["retained"]+=1
    total=counts["input_rows"]
    require(total>0 and total==sum(counts[k] for k in ("no_exact_institutional_candidate","license_review","retained")),"FL input reconciliation")
    require(all(sum(v.values())==total for v in (classes,statuses,*dates.values())) and all(v<=total for v in fields.values()),"FL aggregate parity")
    require(records,"FL no exact candidate observations")
    return records,pairs,{"input_rows":total,"observed_columns":width,"source_dispositions":dict(counts),"source_nonblank_field_counts":dict(fields),"source_class_code_buckets":dict(classes),"source_status_code_buckets":dict(statuses),"source_date_states":{k:dict(v) for k,v in dates.items()}}

def summarize(rows,pairs):
    require(rows and len(rows)==len({r[0] for r in rows}),"FL source ordinal scope")
    require(len(pairs)==len(set(pairs)) and {p[0] for p in pairs}=={r[0] for r in rows},"FL candidate membership")
    require(all(d in frs.PACKS and st=="FL" and re.fullmatch(r"[A-Za-z0-9]{6}",ccn) for _,d,st,ccn in pairs),"FL candidate domain")
    for r in rows:
        require(len(r)==len(COLS) and type(r[0]) is int and r[0]>0 and all(isinstance(v,str) and safe_literal(v)==v for v in r[1:]) and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./ -]{0,99}",r[1]),"FL source record domain")
    byrow=Counter(p[0] for p in pairs)
    return {"stored_rows":len(rows),"distinct_license_literals":len({r[1] for r in rows}),"candidate_pair_rows":len(pairs),"ambiguous_source_rows":sum(v>1 for v in byrow.values()),"distinct_candidate_provider_keys":len({p[1:] for p in pairs}),"retained_class_buckets":dict(Counter(classified(r[2],CLASS) for r in rows)),"retained_status_buckets":dict(Counter(classified(r[3],STATUS) for r in rows)),"retained_date_states":{k:dict(Counter(date_state(r[i]) for r in rows)) for i,k in ((4,"expiry"),(5,"last_passed"))},"confirmed_current_compliance":0,"confirmed_physical_property_links":0,"raw_names_addresses_owner_contacts_technical_specs_retained":0,"public_promotion":False,"scope":"Florida elevator licensure publisher observations with exact institutional text candidates; not verified equipment inventories, current inspection or operating condition. License identifiers and dates are source literals, not legal conclusions."}

def project(rows,pairs,path,screen):
    result={**summarize(rows,pairs),**screen}
    require(not path.exists(),"FL projection exists")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE equipment(source_ordinal INTEGER PRIMARY KEY,"+",".join(k+" TEXT NOT NULL" for k in COLS[1:])+")")
        db.execute("CREATE TABLE provider_candidates(source_ordinal INTEGER,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(source_ordinal,dataset,provider_state,ccn))")
        db.execute("CREATE TABLE source_profile(id INTEGER PRIMARY KEY,summary_json TEXT NOT NULL)")
        db.executemany("INSERT INTO equipment VALUES(?,?,?,?,?,?)",rows)
        db.executemany("INSERT INTO provider_candidates VALUES(?,?,?,?)",pairs)
        db.execute("INSERT INTO source_profile VALUES(1,?)",(json.dumps(screen,sort_keys=True),))
        db.commit();check_integrity(db)
    return result

def recover(path,expected):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"equipment","provider_candidates","source_profile"},"FL restore schema")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(equipment)"))==COLS,"FL restore columns")
        a=db.execute("SELECT * FROM source_profile").fetchall()
        require(len(a)==1 and a[0][0]==1,"FL restore profile grain")
        screen=json.loads(a[0][1]);rows=db.execute("SELECT * FROM equipment ORDER BY source_ordinal").fetchall();pairs=db.execute("SELECT * FROM provider_candidates ORDER BY 1,2,3,4").fetchall()
        require({**summarize(rows,pairs),**screen}==expected and screen["source_dispositions"]["retained"]==len(rows),"FL recovery parity")
    return len(rows)

def run(store,national,root):
    index,pins,_=frs.load_directory();index={k:tuple(v) for k,v in index.items() if k[3]=="FL"}
    raw=root/"source.download";meta=download(raw,head())
    require(sha(raw)==meta["sha256"],"FL source digest")
    with raw.open(encoding="cp1252",errors="strict",newline="") as f:rows,pairs,screen=scan(f,index)
    require(sha(raw)==meta["sha256"],"FL source mutated");raw.unlink()
    identity={"source":"fl-dbpr-hr-elevators","raw_sha256":meta["sha256"],"directory_pins":pins,"projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    publisher={"kind":"florida_institutional_elevator_projection","identity":identity,"sha256":digest,"raw_source":meta,"documentation":DOC,"retrieved_at":datetime.now(timezone.utc).isoformat(),"decoder":"cp1252 strict; publisher character encoding not independently declared"}
    out=root/"projection.sqlite3";summary=project(rows,pairs,out,screen)
    rec=storage.existing(store,KEY,digest);created=rec is None
    if rec:require(rec["summary"]==summary and rec["publisher"]["identity"]==identity,"FL existing receipt drift")
    else:
        audit={"publisher":publisher,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,publisher,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==summary and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"FL restored receipt")
    n=recover(restored/"projection.sqlite3",summary);ext.unchanged(store,national)
    return {"archive_created":created,"receipt":rec,"independent_restore":{"status":"PASS","restored_rows":n,"restored_candidate_pairs":summary["candidate_pair_rows"],"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"FL receipt exists");archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="fl-elevator-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_FL_ELEVATOR_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_FL_ELEVATOR_FAILED",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("FL ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
