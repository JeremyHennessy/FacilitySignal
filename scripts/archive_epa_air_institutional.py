"""Narrow private ICIS-Air historical source-row projection (FS-067).

Use only exact public institutional name/address candidates with source-reported
six-digit healthcare NAICS. No plant current status, violation state, emissions,
penalty, activity IDs, names, addresses or equipment retained.
"""
import argparse,hashlib,json,os,re,sqlite3,tempfile,urllib.request,zipfile
from collections import Counter,defaultdict
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import archive_epa_frs_institutional as frs,archive_epa_program_coverage as bulk
from scripts import archive_epa_institutional_programs as existing
from scripts import azure_source_archive as storage,azure_verified_extension as ext

KEY="epa-icis-air-institutional-history"
URL="https://echo.epa.gov/files/echodownloads/ICIS-AIR_downloads.zip"
DOC="https://echo.epa.gov/tools/data-downloads/icis-air-download-summary"
FAC="ICIS-AIR_FACILITIES.csv"
IDENTITY=("FACILITY_NAME","STREET_ADDRESS","CITY","STATE","ZIP_CODE")
FAC_FIELDS=("PGM_SYS_ID",*IDENTITY,"NAICS_CODES","FACILITY_TYPE_CODE")
DATE_FIELDS={
    "ICIS-AIR_FCES_PCES.csv":"ACTUAL_END_DATE",
    "ICIS-AIR_STACK_TESTS.csv":"ACTUAL_END_DATE",
    "ICIS-AIR_TITLEV_CERTS.csv":"ACTUAL_END_DATE",
    "ICIS-AIR_FORMAL_ACTIONS.csv":"SETTLEMENT_ENTERED_DATE",
    "ICIS-AIR_INFORMAL_ACTIONS.csv":"ACHIEVED_DATE",
    "ICIS-AIR_VIOLATION_HISTORY.csv":"EARLIEST_FRV_DETERM_DATE",
}
SCOPE={"url":URL,"doc":DOC,"tables":{FAC:FAC_FIELDS,**{k:("PGM_SYS_ID",v) for k,v in DATE_FIELDS.items()}}}
MAX_DOWNLOAD=200_000_000
MAX_MATCHED=100_000

def key(value):
    k=value.strip()
    return k if re.fullmatch(r"[A-Z0-9-]{1,30}",k) else None

def industry(value):
    s=value.strip()
    if not s:return None
    # Accept only a complete list of six-digit tokens with explicit separators.
    # Unrecognized representations remain unclassified, never guessed.
    if not re.fullmatch(r"[0-9]{6}(?:[ ,;|]+[0-9]{6})*",s):return None
    return frozenset(re.split(r"[ ,;|]+",s))

def candidate(row,index):
    if row["FACILITY_TYPE_CODE"].strip().upper()=="IND":return None
    ident=frs.identity(*(row[k] for k in IDENTITY))
    codes=industry(row["NAICS_CODES"])
    if ident is None or ident not in index or codes is None:return None
    health=tuple(sorted(v for v in codes if v[:3] in frs.HEALTH))
    return (ident[3],tuple(sorted(index[ident])),health) if health else None

def download(path):
    before=existing.head(SCOPE)
    h=hashlib.sha256();n=0
    req=urllib.request.Request(URL,headers={"User-Agent":"FacilitySignal institutional research/1.0","Accept-Encoding":"identity"})
    with urllib.request.build_opener(bulk.NoRedirect()).open(req,timeout=120) as res,path.open("xb") as f:
        require(res.status==200 and res.geturl()==URL and res.headers.get("Content-Encoding","identity").lower()=="identity","ICIS-Air source transport")
        length=res.headers.get("Content-Length")
        if length:require(0<int(length)<=MAX_DOWNLOAD,"ICIS-Air download bound")
        while chunk:=res.read(1024*1024):
            n+=len(chunk);require(n<=MAX_DOWNLOAD,"ICIS-Air download bound");h.update(chunk);f.write(chunk)
        require(n>0 and (not length or n==int(length)),"ICIS-Air complete download")
        meta={"url":URL,"documentation":DOC,"sha256":h.hexdigest(),"bytes":n,"etag":res.headers.get("ETag"),"last_modified":res.headers.get("Last-Modified"),"retrieved_at":datetime.now(timezone.utc).isoformat()}
    after=existing.head(SCOPE)
    require(before==after and all(meta[k]==before[k] for k in ("etag","last_modified")) and before["bytes"] in (None,n),"ICIS-Air publisher edition drift")
    return meta

def scan(path,index):
    matched={};conflicts=set();events=Counter();stats={}
    with zipfile.ZipFile(path) as z:
        ms=bulk.members(z,SCOPE)
        c=Counter()
        for row in bulk.rows(z,ms[FAC],FAC_FIELDS):
            c["screened"]+=1;k=key(row["PGM_SYS_ID"])
            if k is None:c["invalid_program_key"]+=1;continue
            if industry(row["NAICS_CODES"]) is None:c["missing_or_unclassified_industry"]+=1;continue
            v=candidate(row,index)
            if v is None:c["outside_exact_healthcare_candidates"]+=1;continue
            if k in matched and matched[k]!=v:conflicts.add(k)
            else:matched[k]=v
            c["exact_healthcare_candidate_rows"]+=1
            require(len(matched)<=MAX_MATCHED,"ICIS-Air candidate bound")
        # Every occurrence must agree, including missing and conflicting values.
        for row in bulk.rows(z,ms[FAC],FAC_FIELDS):
            k=key(row["PGM_SYS_ID"])
            if k in matched and candidate(row,index)!=matched[k]:conflicts.add(k)
        stats[FAC]=dict(c)
        selected={k:v for k,v in matched.items() if k not in conflicts}
        require(selected,"ICIS-Air no eligible exact institutional candidates")
        for table,field in DATE_FIELDS.items():
            c=Counter()
            for row in bulk.rows(z,ms[table],SCOPE["tables"][table]):
                c["screened"]+=1;k=key(row["PGM_SYS_ID"])
                if k not in selected:c["outside_selected_program_keys"]+=1;continue
                events[(k,table,existing.year(row[field]))]+=1;c["selected_program_source_rows"]+=1
            stats[table]=dict(c)
        members={table:{"bytes":ms[table].file_size,"crc32":format(ms[table].CRC,"08x")} for table in ms}
    require(all(c.get("screened",0)>0 and c["screened"]==sum(v for k,v in c.items() if k!="screened") for c in stats.values()),"ICIS-Air source row reconciliation")
    registry=[(k,v[0]) for k,v in sorted(selected.items())]
    pairs=[(k,*p) for k,v in sorted(selected.items()) for p in v[1]]
    codes=[(k,n) for k,v in sorted(selected.items()) for n in v[2]]
    counts=[(*k,n) for k,n in sorted(events.items())]
    return (registry,pairs,codes,counts),{"source_rows":stats,"members":members,"distinct_exact_program_candidates":len(matched),"conflicting_program_keys_excluded":len(conflicts)}

def summarize(tables):
    registry,pairs,codes,counts=tables
    states=dict(registry)
    require(len(states)==len(registry)>0 and all(key(k)==k and st in frs.STATES for k,st in registry),"ICIS-Air registry domain")
    require(len(pairs)==len(set(pairs)) and len(codes)==len(set(codes)) and len({r[:-1] for r in counts})==len(counts),"ICIS-Air unique projection rows")
    require({r[0] for r in pairs}=={r[0] for r in codes}==set(states),"ICIS-Air projected candidate membership")
    require(all(k in states and d in frs.PACKS and st==states[k] and re.fullmatch(r"[A-Za-z0-9]{6}",ccn) for k,d,st,ccn in pairs),"ICIS-Air provider key domain")
    require(all(re.fullmatch(r"[0-9]{6}",v) and v[:3] in frs.HEALTH for k,v in codes),"ICIS-Air industry domain")
    require(all(k in states and t in DATE_FIELDS and (y in {"date_review","missing"} or re.fullmatch(r"[0-9]{4}",y)) and type(n) is int and n>0 for k,t,y,n in counts),"ICIS-Air historical count domain")
    a=Counter(p[0] for p in pairs);b=Counter(p[1:] for p in pairs);total=Counter();unresolved=Counter()
    for _,t,y,n in counts:
        total[t]+=n
        if y in {"missing","date_review"}:unresolved[y]+=n
    return {"stored_rows":len(registry),"candidate_pair_rows":len(pairs),"distinct_candidate_provider_keys":len(b),
            "one_to_one_candidate_pairs":sum(a[p[0]]==1 and b[p[1:]]==1 for p in pairs),
            "reported_naics_associations":len(codes),"historical_table_year_count_rows":len(counts),
            "selected_child_source_rows":dict(total),"child_source_rows_missing_or_unresolved_date":dict(unresolved),
            "confirmed_property_links":0,"confirmed_current_compliance":0,"event_identities_retained":0,
            "raw_names_addresses_coordinates_retained":0,"penalties_narratives_retained":0,"public_promotion":False,
            "scope":"ICIS-Air reported program keys with exact institutional source text and healthcare NAICS. Historical counts by documented date field, not distinct incidents or current violations, permits, equipment, operating status, emissions or compliance. All facility occurrences must agree."}

NAMES=("registry","provider_candidates","naics","historical_source_counts")
def project(tables,out):
    require(not out.exists(),"ICIS-Air projection exists")
    s=summarize(tables)
    with closing(sqlite3.connect(out)) as db:
        db.executescript("""
        CREATE TABLE registry(program_key TEXT PRIMARY KEY,reported_state TEXT NOT NULL);
        CREATE TABLE provider_candidates(program_key TEXT,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(program_key,dataset,provider_state,ccn));
        CREATE TABLE naics(program_key TEXT,reported_code TEXT,PRIMARY KEY(program_key,reported_code));
        CREATE TABLE historical_source_counts(program_key TEXT,source_table TEXT,date_year_or_state TEXT,source_rows INTEGER NOT NULL,PRIMARY KEY(program_key,source_table,date_year_or_state));
        """)
        for sql,rows in zip(("INSERT INTO registry VALUES (?,?)","INSERT INTO provider_candidates VALUES (?,?,?,?)","INSERT INTO naics VALUES (?,?)","INSERT INTO historical_source_counts VALUES (?,?,?,?)"),tables):db.executemany(sql,rows)
        db.commit();check_integrity(db)
    return s

def recover(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}==set(NAMES),"ICIS-Air restored schema")
        tables=[db.execute("SELECT * FROM "+n+" ORDER BY 1,2").fetchall() for n in NAMES]
        s=summarize(tables);require(s=={k:summary[k] for k in s},"ICIS-Air recovered summary")
        return s["stored_rows"],s["candidate_pair_rows"],s["historical_table_year_count_rows"]

def run(store,national,root):
    idx,pins,dispositions=frs.load_directory()
    raw=root/"source.zip";meta=download(raw);tables,screen=scan(raw,idx)
    require(sha(raw)==meta["sha256"],"ICIS-Air source changed");raw.unlink()
    identity={"raw_sha256":meta["sha256"],"directory_pins":pins,"date_fields":DATE_FIELDS,"projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    source={"kind":"epa_icis_air_institutional_historical_projection","sha256":digest,"identity":identity,"raw_source":meta,"documentation":DOC}
    out=root/"projection.sqlite3";s={**project(tables,out),**screen,"directory_dispositions":dispositions}
    for table in DATE_FIELDS:require(s["selected_child_source_rows"].get(table,0)==screen["source_rows"][table].get("selected_program_source_rows",0),"ICIS-Air child count parity")
    rec=storage.existing(store,KEY,digest)
    if rec:require(rec["summary"]==s and rec["publisher"]["identity"]==identity,"ICIS-Air existing receipt mismatch")
    else:
        audit={"publisher":source,"summary":s,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"ICIS-Air restored receipt")
    n,m,h=recover(restored/"projection.sqlite3",s);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_program_keys":n,"restored_candidate_pairs":m,"restored_table_year_counts":h,"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"ICIS-Air receipt exists");archive.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="icis-air-institutional-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_ICIS_AIR_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_ICIS_AIR_FAILED",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("ICIS-Air ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
