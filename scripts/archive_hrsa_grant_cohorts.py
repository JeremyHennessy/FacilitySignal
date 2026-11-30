"""HRSA active/awarded grants: source-row program context, private institutional text candidates.

No recipient identifiers, names, addresses, coordinates, abstracts, grant numbers,
amounts, or public provider links are persisted. Cohorts may overlap; not unique grants.
"""
import argparse,csv,hashlib,json,os,re,sqlite3,tempfile,urllib.request,zipfile
from collections import Counter
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
from openpyxl import load_workbook
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import archive_epa_frs_institutional as frs
from scripts.qualify_hrsa_grants import NoRedirect,ROOT,inspect_dictionary

KEY="hrsa-grants-program-cohorts"
REPO=Path(__file__).resolve().parents[1]
EDITION_PINS={"active":"hrsa_grants_fs061_structural_20261130.json","awarded":"hrsa_awarded_grants_fs061_structural_20261130.json"}
SOURCES={
 "active":(ROOT+"EHB_ACTIVE_GRANT_FA_AGR.csv",ROOT+"Active_Grants_Data_Download_Metadata.xlsx",40000000),
 "awarded":(ROOT+"FS_EHB_AWARD_GRANT_FA_AGR_MVX.csv",ROOT+"Awarded_Grants_Data_Download_Metadata.xlsx",150000000),
}
FIELDS=("Award Year","Grant Activity Code","HRSA Program Area Code","HRSA Program Area Name","Grant Program Name","Grantee State Abbreviation")
MATCH=("Grantee Name","Grantee Address","Grantee City","Grantee State Abbreviation","Grantee ZIP Code")
REQUIRED=set(FIELDS+MATCH+("Grantee Type Description",))
ORGANIZATIONAL_CLASSES=set("Corporate Entity, Federal Tax Exempt|Corporate Entity, Not Federal Tax Exempt|County|For Profit: General|For Profit: Small Business|Foreign Government|Independent School District|Indian Tribe|Intermunicipal|International Organization|Interstate|Municipal|Not for Profit Organization|Other Not for Profit Organization [OBSOLETE]|Partnership|Private Non-Profit|Private Nonprofit|Private Profit Organization|Private University|Profit Organization|Public Federal|Public Local|Public State|Special District|State".split("|"))
COLUMNS=("source_ordinal","award_year","activity_code","area_code","area_name","program_name","reported_state")
MAX_ROWS=1000000

def response_meta(r,url,limit):
    require(r.status==200 and r.geturl()==url and r.headers.get("Content-Encoding","identity").lower()=="identity","HRSA response scope")
    length=r.headers.get("Content-Length")
    out={"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified"),"bytes":int(length) if length else None}
    require(bool(out["etag"] or out["last_modified"]),"HRSA source validators absent")
    require(out["bytes"] is None or 0<out["bytes"]<=limit,"HRSA byte bound")
    return out

def acquire(url,limit,path,pin):
    require(any(url in x[:2] for x in SOURCES.values()) and pin["url"]==url,"HRSA source URL")
    require(type(pin["bytes"]) is int and 0<pin["bytes"]<=limit and re.fullmatch(r"[0-9a-f]{64}",pin["sha256"]),"HRSA edition pin")
    req=urllib.request.Request(url,headers={"Accept-Encoding":"identity","User-Agent":"FacilitySignal institutional data research/1.0"})
    digest=hashlib.sha256();size=0
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=120) as r,path.open("xb") as out:
        actual=response_meta(r,url,limit)
        while chunk:=r.read(1024*1024):
            size+=len(chunk);require(size<=limit,"HRSA download bound");digest.update(chunk);out.write(chunk)
    require(size==pin["bytes"] and digest.hexdigest()==pin["sha256"] and actual["bytes"] in (None,size),"HRSA exact qualified edition mismatch")
    return {"url":url,"sha256":digest.hexdigest(),"bytes":size,"etag":actual["etag"],"last_modified":actual["last_modified"],"independently_qualified_exact_bytes":True}


def header_contract(header):
    trailing=bool(header and header[-1]=="")
    named=header[:-1] if trailing else header
    require(0<len(named)<=150 and all(x.strip() and len(x)<=150 and "\n" not in x and "\r" not in x for x in named),"HRSA header")
    require(len({x.strip().casefold() for x in named})==len(named) and REQUIRED<=set(named),"HRSA field contract")
    return named,trailing

def metadata_labels(path,headers):
    profile=inspect_dictionary(path,headers)
    # The field-label column, not incidental repeated words in descriptions.
    hits={k:[x for x in profile["exact_label_candidates"][k] if x[2]==1] for k in REQUIRED}
    require(all(len(v)==1 for v in hits.values()),"HRSA dictionary label coverage")
    return hits

def safe_literal(v,limit):
    v=v.strip()
    return v if len(v)<=limit and not any(ord(c)<32 or ord(c)==127 for c in v) else ""

def classify(row):
    y=row["Award Year"].strip()
    year=y if re.fullmatch(r"[0-9]{4}",y) and 1900<=int(y)<=2100 else ""
    activity=row["Grant Activity Code"].strip()
    activity=activity if re.fullmatch(r"[A-Za-z0-9-]{1,16}",activity) else ""
    area=row["HRSA Program Area Code"].strip()
    area=area if re.fullmatch(r"[A-Za-z0-9-]{1,20}",area) else ""
    state=row["Grantee State Abbreviation"].strip().upper()
    state=state if state in frs.STATES else ""
    return year,activity,area,safe_literal(row["HRSA Program Area Name"],180),safe_literal(row["Grant Program Name"],250),state

def summarize(rows,pairs):
    require(rows and len(rows)==len({r[0] for r in rows}) and all(r[0]==i for i,r in enumerate(rows,1)),"HRSA source ordinal reconciliation")
    states={r[0]:r[-1] for r in rows}
    require(len(pairs)==len(set(pairs)) and all(n in states and st==states[n] and d in frs.PACKS and re.fullmatch(r"[A-Za-z0-9]{6}",c) for n,d,st,c in pairs),"HRSA candidate domain")
    per=Counter(x[0] for x in pairs)
    return {"stored_rows":len(rows),"candidate_pair_rows":len(pairs),"source_rows_with_candidates":len(per),
            "ambiguous_source_rows":sum(v>1 for v in per.values()),"distinct_candidate_provider_keys":len({x[1:] for x in pairs}),
            "by_award_year":dict(Counter(r[1] or "missing_or_unrecognized" for r in rows)),
            "by_reported_state":dict(Counter(r[-1] or "missing_or_unrecognized" for r in rows)),
            "nonblank_selected_fields":{c:sum(bool(r[i]) for r in rows) for i,c in enumerate(COLUMNS[1:],1)},
            "confirmed_facility_links":0,"retained_recipient_identifiers":0,"retained_raw_names_addresses_coordinates":0,
            "retained_grant_numbers_amounts_abstracts":0,"public_promotion":False,
            "scope":"One row per source record, not unique grant or facility. Program/year/state literals only. Exact institutional text candidate pairs are unconfirmed; no funding, property, current award status or purchasing intent inferred. Active and awarded cohorts may overlap."}

def scan(path,dictionary,index):
    rows=[];pairs=[];widths=Counter();types=Counter()
    with path.open(encoding="utf-8-sig",newline="") as f:
        reader=csv.reader(f,strict=True)
        header=next(reader);named,trailing=header_contract(header)
        labels=metadata_labels(dictionary,named)
        for n,values in enumerate(reader,1):
            require(n<=MAX_ROWS,"HRSA row cap")
            require(len(values)==len(named) or (trailing and len(values)==len(header) and values[-1]==""),"HRSA row width")
            widths[len(values)]+=1
            row=dict(zip(named,values[:len(named)]))
            selected=classify(row);rows.append((n,*selected))
            eligible=row["Grantee Type Description"].strip() in ORGANIZATIONAL_CLASSES
            types["publisher_organizational_class" if eligible else "excluded_or_unrecognized_class"]+=1
            ident=frs.identity(*(row[k] for k in MATCH)) if eligible else None
            if ident is not None:
                pairs.extend((n,*key) for key in index.get(ident,()))
    require(len(rows)>0 and sum(widths.values())==len(rows),"HRSA source reconciliation")
    return rows,pairs,{"input_rows":len(rows),"row_width_counts":{str(k):v for k,v in sorted(widths.items())},"named_columns":len(named),"excluded_empty_trailing_ordinal":len(header) if trailing else None,"metadata_label_positions":labels,"candidate_class_dispositions":dict(types)}

def project(rows,pairs,out):
    require(not out.exists(),"HRSA projection exists")
    s=summarize(rows,pairs)
    with closing(sqlite3.connect(out)) as db:
        db.execute("CREATE TABLE grant_program_rows(source_ordinal INTEGER PRIMARY KEY,"+",".join(c+" TEXT NOT NULL" for c in COLUMNS[1:])+")")
        db.execute("CREATE TABLE provider_candidates(source_ordinal INTEGER,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(source_ordinal,dataset,provider_state,ccn))")
        db.executemany("INSERT INTO grant_program_rows VALUES (?,?,?,?,?,?,?)",rows)
        db.executemany("INSERT INTO provider_candidates VALUES (?,?,?,?)",pairs)
        db.commit();check_integrity(db)
    return s

def recover(path,s):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"grant_program_rows","provider_candidates"},"HRSA restored schema")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(grant_program_rows)"))==COLUMNS,"HRSA restored fields")
        actual=summarize(db.execute("SELECT * FROM grant_program_rows ORDER BY source_ordinal").fetchall(),db.execute("SELECT * FROM provider_candidates ORDER BY 1,2,3,4").fetchall())
        require(all(s[k]==v for k,v in actual.items()),"HRSA restored summary parity")

def run(store,national,root,cohort):
    url,meta_url,limit=SOURCES[cohort]
    proof=json.loads((REPO/"research"/EDITION_PINS[cohort]).read_text())
    require(proof["status"]=="structural_screen_pass" and proof["institutional_rows_retained"]==0,"HRSA structural evidence scope")
    d=root/"metadata.xlsx";c=root/"source.csv";m=acquire(meta_url,2000000,d,proof["dictionary_receipt"]);raw=acquire(url,limit,c,proof["csv_receipt"])
    index,pins,coverage=frs.load_directory()
    rows,pairs,profile=scan(c,d,index)
    require(profile["input_rows"]==proof["profile"]["rows"] and profile["named_columns"]==proof["profile"]["named_columns"],"HRSA independently qualified count drift")
    require(sha(c)==raw["sha256"] and sha(d)==m["sha256"],"HRSA source bytes changed")
    c.unlink();d.unlink()
    identity={"cohort":cohort,"csv_sha256":raw["sha256"],"dictionary_sha256":m["sha256"],"directory_pins":pins,"projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    source={"kind":"hrsa_grant_program_source_rows","sha256":digest,"identity":identity,"csv":raw,"metadata":m,"catalog":"https://catalog.data.gov/dataset/grants","retrieved_at":datetime.now(timezone.utc).isoformat()}
    out=root/"projection.sqlite3";summary={**project(rows,pairs,out),**profile,"cohort":cohort,"directory_dispositions":coverage}
    rec=storage.existing(store,KEY,digest)
    if rec:require(rec["summary"]==summary and rec["publisher"]["identity"]==identity,"HRSA receipt drift")
    else:
        audit={"publisher":source,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"HRSA recovered receipt")
    recover(restored/"projection.sqlite3",summary);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_rows":summary["stored_rows"],"restored_candidate_pairs":summary["candidate_pair_rows"],"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--cohort",choices=SOURCES,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"HRSA receipt exists");archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="hrsa-grants-") as d:result=run(store,national,Path(d),a.cohort)
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_HRSA_GRANT_COHORT_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_HRSA_GRANT_COHORT_FAILED",json.dumps({"cohort":a.cohort,"type":type(e).__name__,"http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("HRSA ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
