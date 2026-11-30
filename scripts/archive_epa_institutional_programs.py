"""Private historical RCRA/NPDES source-program evidence for exact institutional text candidates.

Retains program key, state, reported healthcare industry codes and historical
table/year row counts. No narrative, penalty, contact, address, coordinates,
discharge point or present compliance inference. NPDES Part 2 is out of scope.
"""
import argparse,hashlib,json,os,re,sqlite3,tempfile,urllib.request,zipfile
from collections import Counter,defaultdict
from contextlib import closing
from datetime import datetime,timezone,date
from pathlib import Path
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import archive_epa_program_coverage as bulk,archive_epa_frs_institutional as frs
from scripts import azure_source_archive as storage,azure_verified_extension as ext

KEYS={"rcra":"epa-rcra-institutional-history","npdes":"epa-npdes-institutional-history"}
FAC_FIELDS={
 "rcra":("FACILITY_NAME","STREET_ADDRESS","CITY_NAME","STATE_CODE","ZIP_CODE"),
 "npdes":("FACILITY_NAME","LOCATION_ADDRESS","CITY","STATE_CODE","ZIP"),
}
DATE_FIELDS={
 "rcra":{"RCRA_EVALUATIONS.csv":"EVALUATION_START_DATE","RCRA_VIOLATIONS.csv":"DATE_VIOLATION_DETERMINED","RCRA_ENFORCEMENTS.csv":"ENFORCEMENT_ACTION_DATE"},
 "npdes":{"ICIS_PERMITS.csv":"ISSUE_DATE","NPDES_INSPECTIONS.csv":"ACTUAL_BEGIN_DATE","NPDES_PS_VIOLATIONS.csv":"SCHEDULE_DATE","NPDES_CS_VIOLATIONS.csv":"SCHEDULE_DATE","NPDES_SE_VIOLATIONS.csv":"SINGLE_EVENT_VIOLATION_DATE","NPDES_FORMAL_ENFORCEMENT_ACTIONS.csv":"SETTLEMENT_ENTERED_DATE","NPDES_INFORMAL_ENFORCEMENT_ACTIONS.csv":"ACHIEVED_DATE"}
}

def key(program,row):
    k=bulk.key_for(program,row)
    return k if program=="rcra" else (k,"") if k is not None else None

def facility_identity(program,row):
    if program=="npdes":
        if row["FACILITY_TYPE_CODE"].strip().upper()=="IND":return None
        street=" ".join(s.strip() for s in (row["LOCATION_ADDRESS"],row["SUPPLEMENTAL_ADDRESS_TEXT"]) if s.strip())
        return frs.identity(row["FACILITY_NAME"],street,row["CITY"],row["STATE_CODE"],row["ZIP"])
    return frs.identity(*(row[k] for k in FAC_FIELDS[program]))

def year(v):
    s=v.strip()
    if not s:return "missing"
    for pattern,fmt in [(r"[0-9]{4}-[0-9]{2}-[0-9]{2}","%Y-%m-%d"),(r"[0-9]{2}/[0-9]{2}/[0-9]{4}","%m/%d/%Y"),(r"[0-9]{8}","%Y%m%d")]:
        if re.fullmatch(pattern,s):
            try:d=datetime.strptime(s,fmt).date()
            except ValueError:return "date_review"
            return str(d.year) if date(1900,1,1)<=d<=datetime.now(timezone.utc).date() else "date_review"
    return "date_review"

def head(scope):
    req=urllib.request.Request(scope["url"],method="HEAD",headers={"User-Agent":"FacilitySignal institutional research/1.0","Accept-Encoding":"identity"})
    with urllib.request.build_opener(bulk.NoRedirect()).open(req,timeout=120) as r:
        require(r.status==200 and r.geturl()==scope["url"] and r.headers.get("Content-Encoding","identity").lower()=="identity","EPA program response scope")
        m={"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified"),"bytes":int(r.headers["Content-Length"]) if r.headers.get("Content-Length") else None}
        require(bool(m["etag"] or m["last_modified"]),"EPA program source validators")
        return m

def scan(program,path,index):
    scope=bulk.SCOPES[program];facility=scope["facility"];naics=scope["naics"]
    stats={};matched={};conflicts=set();eligible=defaultdict(set);events=Counter()
    extra=set(FAC_FIELDS[program])
    if program=="npdes":extra|={"SUPPLEMENTAL_ADDRESS_TEXT","FACILITY_TYPE_CODE"}
    with zipfile.ZipFile(path) as z:
        ms=bulk.members(z,scope);c=Counter()
        # First pass identifies only positive exact candidate rows.
        for row in bulk.rows(z,ms[facility],set(scope["tables"][facility])|extra):
            c["screened"]+=1;ident=facility_identity(program,row);k=key(program,row)
            if k is None:c["unrecognized_program_key"]+=1;continue
            if ident is None or ident not in index:c["no_eligible_exact_identity"]+=1;continue
            val=(ident[3],tuple(sorted(index[ident])))
            if k in matched and matched[k]!=val:conflicts.add(k)
            else:matched[k]=val
            c["exact_candidate_rows"]+=1
        # Second pass checks every occurrence of the selected key. A key with
        # conflicting/missing facility text is not a confirmed linkage candidate.
        for row in bulk.rows(z,ms[facility],set(scope["tables"][facility])|extra):
            k=key(program,row)
            if k not in matched:continue
            ident=facility_identity(program,row)
            if ident is None or ident not in index or (ident[3],tuple(sorted(index[ident])))!=matched[k]:conflicts.add(k)
        stats[facility]=dict(c)
        c=Counter()
        for row in bulk.rows(z,ms[naics],scope["tables"][naics]):
            c["screened"]+=1;k=key(program,row);v=row["NAICS_CODE"].strip()
            if k not in matched or k in conflicts:c["outside_unambiguous_program_candidates"]+=1;continue
            if not re.fullmatch(r"[0-9]{6}",v) or v[:3] not in {"621","622","623"}:c["nonqualifying_healthcare_naics"]+=1;continue
            eligible[k].add(v);c["reported_healthcare_naics_rows"]+=1
        stats[naics]=dict(c)
        for table,field in DATE_FIELDS[program].items():
            c=Counter()
            for row in bulk.rows(z,ms[table],set(scope["tables"][table])|{field}):
                c["screened"]+=1;k=key(program,row)
                if k not in eligible:c["outside_selected_program_keys"]+=1;continue
                events[(*k,table,year(row[field]))]+=1;c["selected_program_source_rows"]+=1
            stats[table]=dict(c)
        members={table:{"bytes":ms[table].file_size,"crc32":format(ms[table].CRC,"08x")} for table in stats}
    require(all(c["screened"]>0 and c["screened"]==sum(v for k,v in c.items() if k!="screened") for c in stats.values()),"EPA program row reconciliation")
    require(eligible,"EPA program no qualified institutional candidates")
    registry=[(*k,matched[k][0]) for k in sorted(eligible)]
    pairs=[(*k,*p) for k in sorted(eligible) for p in matched[k][1]]
    codes=[(*k,v) for k in sorted(eligible) for v in sorted(eligible[k])]
    years=[(*k,n) for k,n in sorted(events.items())]
    return (registry,pairs,codes,years),{"source_rows":stats,"members":members,"distinct_exact_program_candidates":len(matched),"conflicting_program_keys_excluded":len(conflicts),"no_qualifying_healthcare_code_keys":len(matched)-len(conflicts)-len(eligible)}

def summarize(program,tables):
    registry,pairs,codes,years=tables
    states={(k,l):st for k,l,st in registry}
    require(len(states)==len(registry)>0 and all(st in frs.STATES for st in states.values()),"EPA program registry identity")
    for (k,l) in states:
        r={"ID_NUMBER":k,"ACTIVITY_LOCATION":l} if program=="rcra" else {"NPDES_ID":k}
        require(key(program,r)==(k,l),"EPA program retained key domain")
    require(len(pairs)==len(set(pairs)) and len(codes)==len(set(codes)) and len({r[:-1] for r in years})==len(years),"EPA program unique projection pairs")
    require({r[:2] for r in pairs}=={r[:2] for r in codes}==set(states),"EPA program candidate/code membership")
    require(all((k,l) in states and states[k,l]==st and d in frs.PACKS and re.fullmatch(r"[A-Za-z0-9]{6}",ccn) for k,l,d,st,ccn in pairs),"EPA program candidate domain")
    require(all(re.fullmatch(r"[0-9]{6}",v) and v[:3] in {"621","622","623"} for k,l,v in codes),"EPA program NAICS domain")
    require(all((k,l) in states and t in DATE_FIELDS[program] and (y in {"date_review","missing"} or re.fullmatch(r"[0-9]{4}",y)) and type(n) is int and n>0 for k,l,t,y,n in years),"EPA program event count domain")
    per=Counter(r[:2] for r in pairs);pv=Counter(r[2:] for r in pairs);total=Counter();unresolved=Counter()
    for _,_,t,y,n in years:
        total[t]+=n
        if y in {"missing","date_review"}:unresolved[y]+=n
    return {"stored_rows":len(registry),"candidate_pair_rows":len(pairs),"distinct_candidate_provider_keys":len(pv),
            "one_to_one_candidate_pairs":sum(per[r[:2]]==1 and pv[r[2:]]==1 for r in pairs),
            "reported_naics_associations":len(codes),"historical_table_year_count_rows":len(years),
            "selected_child_source_rows":dict(total),"child_source_rows_missing_or_unresolved_date":dict(unresolved),
            "program":program,"confirmed_property_links":0,"confirmed_current_compliance":0,"event_identities_retained":0,
            "raw_names_addresses_coordinates_retained":0,"penalties_narratives_retained":0,"public_promotion":False,
            "scope":"Exact institutional text and reported NAICS 621-623. Source program keys with all facility occurrences in agreement; candidate links remain unconfirmed. Historical child table rows grouped by the named publisher date field, not deduplicated regulatory events or unresolved/current violations. NPDES Part 2 and effluent/DMR outside scope."}

def project(program,tables,out):
    require(not out.exists(),"EPA program projection exists")
    s=summarize(program,tables)
    with closing(sqlite3.connect(out)) as db:
        db.executescript("""
        CREATE TABLE registry(program_key TEXT,activity_location TEXT,reported_state TEXT,PRIMARY KEY(program_key,activity_location));
        CREATE TABLE provider_candidates(program_key TEXT,activity_location TEXT,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(program_key,activity_location,dataset,provider_state,ccn));
        CREATE TABLE naics(program_key TEXT,activity_location TEXT,reported_code TEXT,PRIMARY KEY(program_key,activity_location,reported_code));
        CREATE TABLE historical_source_counts(program_key TEXT,activity_location TEXT,source_table TEXT,date_year_or_state TEXT,source_rows INTEGER NOT NULL,PRIMARY KEY(program_key,activity_location,source_table,date_year_or_state));
        """)
        for sql,rows in zip(("INSERT INTO registry VALUES (?,?,?)","INSERT INTO provider_candidates VALUES (?,?,?,?,?)","INSERT INTO naics VALUES (?,?,?)","INSERT INTO historical_source_counts VALUES (?,?,?,?,?)"),tables):db.executemany(sql,rows)
        db.commit();check_integrity(db)
    return s

def recover(program,path,s):
    with closing(readonly(path)) as db:
        check_integrity(db)
        names=("registry","provider_candidates","naics","historical_source_counts")
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}==set(names),"EPA program restore schema")
        actual=summarize(program,[db.execute("SELECT * FROM "+n+" ORDER BY 1,2").fetchall() for n in names])
        require(all(s[k]==v for k,v in actual.items()),"EPA program recovered summary parity")

def run(store,national,root,program):
    scope=bulk.SCOPES[program];index,pins,dispositions=frs.load_directory()
    path=root/"source.zip";before=head(scope);raw=bulk.download(scope,path);after=head(scope)
    require(before==after and all(raw[k]==before[k] for k in ("etag","last_modified")) and before["bytes"] in (None,raw["bytes"]),"EPA program source version changed")
    tables,screen=scan(program,path,index)
    require(sha(path)==raw["sha256"],"EPA program source mutated");path.unlink()
    identity={"program":program,"raw_sha256":raw["sha256"],"directory_pins":pins,"date_fields":DATE_FIELDS[program],"projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    source={"kind":"epa_program_institutional_historical_projection","sha256":digest,"identity":identity,"raw_source":raw,"documentation":scope["doc"],"retrieved_at":datetime.now(timezone.utc).isoformat()}
    out=root/"projection.sqlite3";s={**project(program,tables,out),**screen,"directory_dispositions":dispositions}
    for table,n in s["selected_child_source_rows"].items():require(n==screen["source_rows"][table]["selected_program_source_rows"],"EPA program historical count parity")
    rec=storage.existing(store,KEYS[program],digest)
    if rec:require(rec["summary"]==s and rec["publisher"]["identity"]==identity,"EPA program receipt drift")
    else:
        audit={"publisher":source,"summary":s,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEYS[program],source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"EPA program restored receipt")
    recover(program,restored/"projection.sqlite3",s);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_program_keys":s["stored_rows"],"restored_candidate_pairs":s["candidate_pair_rows"],"restored_table_year_counts":s["historical_table_year_count_rows"],"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--source",choices=KEYS,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"EPA program receipt exists");archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="epa-institutional-program-") as d:result=run(store,national,Path(d),a.source)
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_EPA_INSTITUTIONAL_PROGRAM_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_EPA_INSTITUTIONAL_PROGRAM_FAILED",json.dumps({"source":a.source,"type":type(e).__name__,"http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("EPA program ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
