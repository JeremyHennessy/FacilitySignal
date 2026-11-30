"""Minnesota equipment source observations with exact institutional text candidates.

No owner, address, serial, technical operating specs, equipment location or
current inspection compliance inference. Private archive only.
"""
import argparse,csv,hashlib,io,json,os,re,sqlite3,tempfile,zipfile
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import archive_state_equipment_directory as source
from scripts import archive_epa_frs_institutional as frs

KEYS={"mn-boiler":"mn-boiler-institutional-candidates","mn-elevator":"mn-elevator-institutional-candidates"}
COLS=("source_ordinal","asset_number","reported_type","reported_use","reported_inspection_date",
      "reported_expiration_date","reported_status","reported_year")
def safe(v):
    s=v.strip()
    return s if len(s)<=100 and not any(ord(c)<32 or 127<=ord(c)<=159 for c in s) else ""

def matching(kind,row,index):
    if kind=="mn-boiler":
        name=row["Business_Name"]
        street=" ".join(x.strip() for x in (row["Location_Address1"],row["Location_Address2"]) if x.strip())
    else:
        name=row["BusinessName"];street=row["SiteAddr"]
    ident=frs.identity(name,street,row["Location_City"],"MN",row["Location_Zip"])
    return tuple(sorted(set(index.get(ident,())))) if ident else ()

def scan(kind,f,index):
    scope=source.SCOPES[kind];reader=csv.DictReader(f,strict=True)
    require(reader.fieldnames==scope["headers"],"MN exact reviewed field contract")
    rows=[];pairs=[];counts=Counter();fields=Counter();date_counts={k:Counter() for k in scope["date_fields"]}
    for n,row in enumerate(reader,1):
        require(n<=source.MAX_ROWS and None not in row and all(v is not None for v in row.values()),"MN source row shape/bound")
        require(all(not any(ord(c)<32 and c not in "\r\n\t" or 127<=ord(c)<=159 for c in v) for v in row.values()),"MN decoder review")
        counts["input_rows"]+=1
        for k,v in row.items():fields[k]+=bool(v.strip())
        for k in date_counts:date_counts[k][source.date_state(row[k])]+=1
        match=matching(kind,row,index)
        if not match:counts["no_eligible_exact_identity"]+=1;continue
        asset=safe(row["Asset_Number"])
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./ -]{0,99}",asset):counts["candidate_asset_number_review"]+=1;continue
        if kind=="mn-boiler":
            vals=[row["Asset_Type"],row["Asset_Use"],row["Last_Inspection_Date"],row["Expiration_Date"],"",row["Year_Built"]]
        else:vals=["",row["Elevator_Use"],"",row["ExpirationDate"],row["Status"],row["Install_Year"]]
        rows.append((n,asset,*map(safe,vals)));pairs.extend((n,*key) for key in match)
        counts["retained"]+=1
    require(counts["input_rows"]==sum(counts[k] for k in ("no_eligible_exact_identity","candidate_asset_number_review","retained"))>0,"MN input reconciliation")
    require(all(sum(v.values())==counts["input_rows"] for v in date_counts.values()),"MN date reconciliation")
    require(rows,"MN no eligible equipment observations")
    return rows,pairs,{"input_rows":counts["input_rows"],"source_dispositions":dict(counts),"source_nonblank_field_counts":dict(fields),"source_date_states":{k:dict(v) for k,v in date_counts.items()}}

def summarize(kind,rows,pairs):
    require(rows and len(rows)==len({x[0] for x in rows}),"MN source ordinal scope")
    require(len(pairs)==len(set(pairs)) and {x[0] for x in pairs}=={x[0] for x in rows},"MN candidate membership")
    require(all(d in frs.PACKS and st=="MN" and re.fullmatch(r"[A-Za-z0-9]{6}",ccn) for _,d,st,ccn in pairs),"MN provider domain")
    for r in rows:
        require(len(r)==len(COLS) and all(isinstance(v,str) and safe(v)==v for v in r[1:]),"MN retained literal domain")
        require(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./ -]{0,99}",r[1]),"MN asset number shape")
        require((kind=="mn-boiler" and r[6]=="") or (kind=="mn-elevator" and r[2]==r[4]==""),"MN not reported fields")
    byrow=Counter(x[0] for x in pairs)
    return {"stored_rows":len(rows),"distinct_asset_number_literals":len({x[1] for x in rows}),
            "repeated_asset_number_rows":len(rows)-len({x[1] for x in rows}),
            "candidate_pair_rows":len(pairs),"ambiguous_source_rows":sum(n>1 for n in byrow.values()),
            "distinct_candidate_provider_keys":len({x[1:] for x in pairs}),
            "retained_date_states":{name:dict(Counter(source.date_state(r[i]) for r in rows)) for i,name in ((4,"reported_inspection_date"),(5,"reported_expiration_date"))},
            "confirmed_physical_property_links":0,"confirmed_current_compliance":0,"raw_names_addresses_owner_serial_specs_retained":0,
            "public_promotion":False,"scope":"Exact institutional text candidate associations, not confirmed property/equipment links. Each retained row is a publisher observation, not a unique operating asset. Reported type, use, dates, status and year are uninterpreted source literals; no overdue/compliance claims."}
def project(kind,rows,pairs,out):
    require(not out.exists(),"MN projection exists")
    summary=summarize(kind,rows,pairs)
    with closing(sqlite3.connect(out)) as db:
        db.execute("CREATE TABLE equipment(source_ordinal INTEGER PRIMARY KEY,"+",".join(k+" TEXT NOT NULL" for k in COLS[1:])+")")
        db.execute("CREATE TABLE provider_candidates(source_ordinal INTEGER,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(source_ordinal,dataset,provider_state,ccn))")
        db.executemany("INSERT INTO equipment VALUES("+",".join("?" for _ in COLS)+")",rows)
        db.executemany("INSERT INTO provider_candidates VALUES(?,?,?,?)",pairs);db.commit();check_integrity(db)
    return summary
def recover(kind,out,summary):
    with closing(readonly(out)) as db:
        check_integrity(db)
        require(tuple(x[1] for x in db.execute("PRAGMA table_info(equipment)"))==COLS,"MN restore schema")
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"equipment","provider_candidates"},"MN restore tables")
        actual=summarize(kind,db.execute("SELECT * FROM equipment ORDER BY source_ordinal").fetchall(),db.execute("SELECT * FROM provider_candidates ORDER BY 1,2,3,4").fetchall())
        require(all(summary[k]==v for k,v in actual.items()),"MN restored projection parity")
        return actual["stored_rows"]

def run(store,national,root,kind):
    scope=source.SCOPES[kind];index,pins,_=frs.load_directory()
    index={k:tuple(v) for k,v in index.items() if k[3]=="MN"}
    raw=root/"source.download";meta=source.download(scope["url"],raw)
    require(meta["final_url"]==scope["url"] and sha(raw)==meta["sha256"],"MN exact source URL and digest")
    if scope["zip"]:
        with zipfile.ZipFile(raw) as z:
            ms=[m for m in z.infolist() if not m.is_dir()]
            require(len(ms)==1 and 0<ms[0].file_size<=source.MAX_BYTES and re.fullmatch(r"BPV_SNAP_[0-9]{2}_[0-9]{2}_[0-9]{4}\.csv",Path(ms[0].filename).name,re.I) and not ms[0].flag_bits&1,"MN boiler member scope")
            with z.open(ms[0]) as f,io.TextIOWrapper(f,encoding="cp1252",errors="strict",newline="") as t:rows,pairs,screen=scan(kind,t,index)
            screen["member"]={"name":Path(ms[0].filename).name,"bytes":ms[0].file_size,"crc32":format(ms[0].CRC,"08x")}
    else:
        with raw.open(encoding="cp1252",errors="strict",newline="") as f:rows,pairs,screen=scan(kind,f,index)
    observed=source.head(scope["url"])
    require(any(meta[k] is not None for k in ("etag","last_modified")) and all(observed[k]==meta[k] for k in ("etag","last_modified","bytes") if observed[k] is not None),"MN source edition changed")
    require(sha(raw)==meta["sha256"],"MN source mutated");raw.unlink()
    identity={"source":kind,"raw_sha256":meta["sha256"],"directory_pins":pins,"projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    publisher={"kind":"minnesota_institutional_equipment_projection","identity":identity,"sha256":digest,"source":meta,"retrieved_at":datetime.now(timezone.utc).isoformat()}
    out=root/"projection.sqlite3";summary={**project(kind,rows,pairs,out),**screen}
    rec=storage.existing(store,KEYS[kind],digest)
    if rec:require(rec["summary"]==summary and rec["publisher"]["identity"]==identity,"MN receipt drift")
    else:
        audit={"publisher":publisher,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEYS[kind],publisher,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"MN restored receipt")
    n=recover(kind,restored/"projection.sqlite3",summary);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_rows":n,"restored_candidate_pairs":summary["candidate_pair_rows"],"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=KEYS,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"MN receipt exists");archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="mn-institutional-") as d:result=run(store,national,Path(d),a.source)
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_MN_INSTITUTIONAL_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_MN_INSTITUTIONAL_FAILED",json.dumps({"source":a.source,"type":type(e).__name__,"http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("MN ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
