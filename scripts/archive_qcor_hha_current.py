"""Private structured archive of the pinned new QCOR HHA workbook.

Every occurrence and original column disposition accounted for. Admit only
source-native roles corroborated by publisher labels, with explicit value states.
Unknown fields, descriptions, names/addresses and narratives never enter the
projection. Historical reduced release unchanged; no public approval.
"""
import argparse,hashlib,json,os,re,sqlite3,tempfile
from collections import Counter
from contextlib import closing
from datetime import date,datetime
from pathlib import Path
import openpyxl
import azure_national_archive as a
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import qualify_qcor_hha_fields as source
from scripts import archive_qcor_hospice as common

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-qcor-hha-current-structured"
DIGEST="6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56"
HEADER_DIGEST="2d297ecbc7567348ac36b4f7f181d239fc1d947b277d34b8430ebc4b4079a069"
PIN=ROOT/"research/qcor_hha_current_header_diagnostic_receipt_20261203.json"
N=134770
# Explicit label families, never a positional assumption for an unknown header.
# Date of survey remains a source-reported date, not a correction or revisit date.
ALIASES={
 "reported_ccn":{"ccn","cms certification number","cms certification number (ccn)","provider number"},
 "reported_state":{"state/territory","state","state or territory","us state or territory"},
 "survey_authority":{"surveyed by","survey conducted by","survey authority","survey organization"},
 "survey_type":{"survey type"},
 "survey_date":{"survey date","date of survey","date of cms survey","survey end date","survey completion date","survey date (mm/dd/yyyy)"},
 "survey_event":{"survey event id","survey event identifier","event id"},
 "deficiency_tag":{"deficiency tag","tag","tag code"},
 "tag_level":{"tag type","deficiency tag type","tag level","deficiency tag level","deficiency level"},
 "immediate_jeopardy":{"immediate jeopardy","immediate jeopardy (ij)","immediate jeopardy (y/n)","ij"},
}
COLS=("source_ordinal",)+tuple(k for f in ALIASES for k in (f,f+"_status"))+("row_kind",)
VALUE_STATES={"qualified","blank","unqualified_literal","unresolved_header","outside_source_period","numeric_source_value"}
SCOPE=("Private structured HHA factual observations, source period 2021-10 through 2026-09. "
       "All original occurrences retained, unresolved roles explicit, no field mapping by position, "
       "no physical-facility identity, correction or current compliance inference. "
       "Names, addresses, narratives, descriptions and unqualified source values not retained. "
       "Publication and AO disclosure eligibility require separate review.")

def proof():
    p=json.loads(PIN.read_text())
    require(p["status"]=="HEADER_DOMAIN_DIAGNOSTIC" and p["workflow_run"]==47200688691
            and p["independent_artifact_byte_rehash"] is True and p["source"]["sha256"]==DIGEST
            and p["source"]["bytes"]==61192557 and p["source"]["url"]==source.CURRENT_URL
            and p["header_sha256"]==HEADER_DIGEST and p["source_observations"]==N
            and p["original_columns"]==30 and len(p["column_presence"])==30
            and p["historical_source_sha256"]==source.OLD_SHA and p["public_promotion"] is False,
            "exact independently profiled current HHA edition")
    return p

def role_map(header):
    require(len(header)==len(set(header)) and all(isinstance(v,str) and v for v in header),"unique source header")
    result={}
    for role,labels in ALIASES.items():
        hits=[i for i,v in enumerate(header) if v.strip().casefold() in labels]
        require(len(hits)<=1,"ambiguous factual role")
        if hits:result[role]=hits[0]
    return result

def header_inventory(header,mapping):
    reverse={v:k for k,v in mapping.items()}
    result=[]
    for i,v in enumerate(header):
        # Header row is publisher metadata, never emit cell values from data rows.
        # Only bounded conventional header labels retained, unusual labels digest-only.
        safe=bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9 /_().,:'&%+-]{0,149}",v))
        label=v if safe else None
        result.append({"ordinal":i+1,"header_label":label,"header_literal_sha256":hashlib.sha256(v.encode()).hexdigest(),
                       "role":reverse.get(i),"disposition":"private_factual_role" if i in reverse else "held_source_field"})
    return result

def ccn(v):
    if common.blank(v):return None,"blank"
    if type(v) is int and 0<=v<=999999:return str(v).zfill(6),"numeric_source_value"
    if isinstance(v,str) and v==v.strip():
        try:
            if source.q.provider_key(v)==v:return v,"qualified"
        except ValueError:pass
    return None,"unqualified_literal"

def event(v):
    if common.blank(v):return None,"blank"
    if isinstance(v,str) and len(v)<=64 and re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*",v):
        return v,"qualified"
    if type(v) is int and 0<=v<=10**15:return str(v),"numeric_source_value"
    return None,"unqualified_literal"

def survey_day(v):
    if common.blank(v):return None,"blank"
    if isinstance(v,datetime):
        if v.time()!=datetime.min.time():return None,"unqualified_literal"
        d=v.date()
    elif isinstance(v,date):d=v
    elif isinstance(v,str):
        try:
            if re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):d=date.fromisoformat(v)
            elif re.fullmatch(r"\d{2}/\d{2}/\d{4}",v):d=datetime.strptime(v,"%m/%d/%Y").date()
            else:return None,"unqualified_literal"
        except ValueError:return None,"unqualified_literal"
    else:return None,"unqualified_literal"
    if not date(2021,10,1)<=d<=date(2026,9,30):return None,"outside_source_period"
    return d.isoformat(),"qualified"

def tag(v):
    if common.blank(v):return None,"blank"
    if isinstance(v,str) and re.fullmatch(r"[A-Z][0-9]{4}",v):return v,"qualified"
    return None,"unqualified_literal"

def row_kind(values):
    tag,ts=values["deficiency_tag"];level,ls=values["tag_level"]
    if ts=="blank" and ls=="blank":return "no_tag_reported"
    if ts!="qualified" or ls!="qualified":return "unresolved_tag_kind"
    if level.casefold()=="memo":return "memo"
    if tag.endswith("0000"):return "tag_level_conflict"
    return "nonmemo_tag"

def project_row(ordinal,row,m):
    funcs={"reported_ccn":ccn,"reported_state":lambda x:common.literal(x,common.STATE_LITERALS),
        "survey_authority":lambda x:common.literal(x,common.AUTHORITY),
        "survey_type":lambda x:common.literal(x,source.SURVEY_TYPES),
        "survey_date":survey_day,"survey_event":event,"deficiency_tag":tag,
        "tag_level":lambda x:common.literal(x,source.TAG_TYPES|{"condition-level","standard-level"}),
        "immediate_jeopardy":lambda x:common.literal(x,common.YES_NO)}
    vals={k:funcs[k](row[m[k]]) if k in m else (None,"unresolved_header") for k in ALIASES}
    return (ordinal,*(v for k in ALIASES for v in vals[k]),row_kind(vals))

def summarize(rows,expected,m):
    require(len(rows)==expected,"full row population")
    fields={k:Counter() for k in ALIASES};kinds=Counter()
    for ordinal,row in enumerate(rows,2):
        require(len(row)==len(COLS) and row[0]==ordinal,"source ordinal/schema parity")
        d=dict(zip(COLS,row));values={}
        for k in ALIASES:
            v,status=d[k],d[k+"_status"]
            require(status in VALUE_STATES and (isinstance(v,str) and bool(v))==(status in {"qualified","numeric_source_value"}),"field value state")
            require((status=="unresolved_header")==(k not in m),"header disposition parity")
            fields[k][status]+=1;values[k]=(v,status)
        require(d["row_kind"]==row_kind(values),"row-kind parity")
        kinds[d["row_kind"]]+=1
    return {"source_observations":expected,"stored_rows":len(rows),"projected_columns":list(COLS),
            "field_states":{k:dict(sorted(c.items())) for k,c in fields.items()},"row_kinds":dict(sorted(kinds.items())),
            "projected_rows_sha256":common.rows_digest(rows),"source_rows_removed_as_duplicates":0,
            "confirmed_facility_associations":0,"confirmed_property_links":0,"retained_narratives":0,
            "public_promotion":False,"scope":SCOPE}

def project(path,p):
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(book.worksheets)==1,"one sheet")
        sh=book.worksheets[0];sh.reset_dimensions();it=iter(sh.iter_rows(values_only=True))
        header=tuple(next(it,()))
        require(len(header)==30 and hashlib.sha256(source.encoded(list(map(str,header)))).hexdigest()==HEADER_DIGEST,"exact pinned new header")
        m=role_map(header)
        require(all(m.get(k)==i for k,i in {"reported_ccn":0,"reported_state":4,"survey_authority":8,"survey_type":9,"survey_event":11,"deficiency_tag":13}.items()),"previously reviewed role anchors")
        inventory=header_inventory(header,m);rows=[];presence=[Counter() for _ in header]
        for ordinal,raw in enumerate(it,2):
            require(ordinal<=N+1 and len(raw)<=30 and any(not common.blank(v) for v in raw),"source row scope")
            row=tuple(raw)+(None,)*(30-len(raw))
            for i,v in enumerate(row):presence[i]["blank" if common.blank(v) else "nonblank"]+=1
            rows.append(project_row(ordinal,row,m))
        require(len(rows)==N and [dict(c) for c in presence]==p["column_presence"],"original all-column presence parity")
        return rows,m,inventory
    finally:book.close()

def write(rows,path):
    require(not path.exists(),"fresh projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,"+",".join(k+" TEXT" for k in COLS[1:])+")")
        with db:db.executemany("INSERT INTO observations VALUES("+",".join("?" for _ in COLS)+")",rows)

def read(path,m,expected=N):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations"}
                and tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==COLS,"exact table schema")
        rows=db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()
    return rows,summarize(rows,expected,m)

def independent(store,national,root,p):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pins={x["path"]:x for x in rec["files"]};prefix=rec["payload_prefix"]
    db=root/"restored.sqlite3";audit_path=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],audit_path)
    audit=json.loads(audit_path.read_bytes());m=audit["role_mapping"];inventory=audit["source_field_inventory"]
    require(len(inventory)==30 and [x["ordinal"] for x in inventory]==list(range(1,31))
            and len(set(m.values()))==len(m) and set(m)<=set(ALIASES)
            and {x["role"]:x["ordinal"]-1 for x in inventory if x["role"] is not None}==m,"field inventory reconciliation")
    rows,summary=read(db,m)
    require(summary==audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"]
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and rec["publisher"]["sha256"]==DIGEST and rec["publisher"]["projected_rows_sha256"]==common.rows_digest(rows)
            and audit["original_column_presence"]==p["column_presence"],"independent exact projection")
    ext.unchanged(store,national)
    return rec,inventory

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--receipt",type=Path,required=True);parser.add_argument("--restore-sha256");args=parser.parse_args()
    stage="preflight";progress={"stage":"none","report_requests":0,"workbook_requests":0}
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        p=proof();source.validate_prior();a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hha-current-private-") as td:
                root=Path(td)
                if args.restore_sha256:require(args.restore_sha256==DIGEST,"exact restore pin")
                elif storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete existing archive")
                    stage="publisher_acquire";path=root/"source.xlsx";meta=source.acquire(path,progress)
                    require(all(meta[k]==p["source"][k] for k in ("sha256","bytes","url")),"exact current source edition")
                    stage="structured_projection";rows,m,inventory=project(path,p)
                    db=root/"projection.sqlite3";write(rows,db);back,summary=read(db,m)
                    require(back==rows,"local exact projection parity")
                    meta.update(kind=KEY,original_header_sha256=HEADER_DIGEST,projection_schema=1,
                                projected_rows_sha256=common.rows_digest(rows),source_workbook_retained=False,
                                structural_qualification_run=47200688691,source_use_scope=SCOPE)
                    audit={"publisher":meta,"summary":summary,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,
                           "role_mapping":m,"source_field_inventory":inventory,"original_column_presence":p["column_presence"],"reuse_review":"pending"}
                    stage="immutable_private_archive";storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_readback";rec,inventory=independent(store,national,root,p)
            result={"status":"PASS","source_sha256":DIGEST,"publisher_downloads":progress["workbook_requests"],
                    "receipt":rec,"source_field_inventory":inventory,"independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as out:out.write(a.encode(result))
            print("FACILITYSIGNAL_HHA_PRIVATE_ARCHIVE",json.dumps(result,sort_keys=True),flush=True)
        finally:store.close()
    except Exception as exc:
        from urllib.error import HTTPError
        parser.exit(1,json.dumps({"status":"FAILED_CLOSED","stage":stage,"transport_stage":progress["stage"],
            "exception_type":type(exc).__name__,"http_status":exc.code if isinstance(exc,HTTPError) else progress.get("http_status"),
            "publisher_workbook_requests":progress["workbook_requests"],"public_promotion":False})+"\n")
if __name__=="__main__":main()
