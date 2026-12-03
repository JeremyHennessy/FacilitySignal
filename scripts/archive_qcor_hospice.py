"""Private exact-edition hospice structured archive; no narrative publication.

Dictionary-qualified source roles, closed field domains and explicit holds.
Pending identifiers and AO/state-agency contexts are not interchangeable.
"""
import argparse
from collections import Counter
from contextlib import closing
from datetime import date, datetime
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

import openpyxl
import azure_national_archive as a
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import qualify_qcor_hospice_workbook as source
from scripts.qualify_cms_public_notices import STATES

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-qcor-hospice-posted-deficiencies"
DIGEST="a553bf377fa9a6fb4ec27c11c822bfe4f65c22ca9a5cec84c2010623c9817ef6"
HEADER_DIGEST="e02793c0d70e0dcfc360aec89f098c12bdd5644b411f911158f1b6a9ef2cbdc0"
DICT_DIGEST="0d47d1ee2032b470e9c037917478981bc1db442fe9fd4dace7a8285ed2657616"
PIN=ROOT/"research/qcor_hospice_qualification_receipt_20261203.json"
# Original column numbers from the exact dictionary, not inferred headers.
# Names/addresses/city/ZIP, CMS region, generic description and CFR remain held
# pending their separate literal-domain/reuse review; S through AC are text.
FIELDS={
    "reported_ccn":0,"reported_state":4,"certification_status":7,
    "survey_authority":8,"survey_type":9,"survey_end_date":10,
    "survey_event":11,"survey_visit":12,"deficiency_tag":13,
    "tag_level":16,"immediate_jeopardy":17,
}
COLS=("source_ordinal",)+tuple(k for f in FIELDS for k in (f,f+"_status"))+("row_kind",)
# Explicit US state/territory labels. Retain exact publisher literal; don't
# infer geography from a CCN or name. Codes and names are distinct literals.
NAMES="Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|District of Columbia|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming|American Samoa|Guam|Northern Mariana Islands|Puerto Rico|Virgin Islands|U.S. Virgin Islands|US Virgin Islands"
STATE_LITERALS={x.casefold() for x in STATES}|{x.casefold() for x in NAMES.split("|")}
AUTHORITY={"state agency","sa","chap","tjc","achc"}
STATE_AUTHORITY={"state agency","sa"}
SURVEY_TYPES={"complaint","full accreditation","initial","initial with ccn","reaccreditation",
              "follow-up","initial follow-up","initial with ccn follow-up","initial certification",
              "recertification","focused infection control","vaccine requirement","sample validation","other-fed"}
CERTIFICATION={"certified","terminated"}
LEVEL={"condition","standard","memo","condition-level","standard-level"}
YES_NO={"yes","no"}
HOLD_ORDINALS=[2,3,4,6,7,15,16]+list(range(19,30))
SCOPE=("Historical posted hospice deficiency survey observations, 2021-10 through 2026-09. "
       "Dictionary-qualified structured roles only; unrecognized literals held with field status. "
       "Survey visit number is sequential, not proof of correction. Pending/unknown CCN not merged. "
       "AO and state agency scopes kept distinct. Reported certification status as of September 30, "
       "2026 only, state-agency scope. Memo and no-tag rows not citations. No current compliance, "
       "confirmed provider/property identity, narrative or public redistribution.")

def proof():
    p=json.loads(PIN.read_bytes());q=p["qualification"]
    require(p["qualified_head"]=="8c7606d022f3bd09443e9ac1ee1659ebbd19f2aa"
            and p["qualification_run"]==47167328014 and p["qualification_artifact"]["independently_rehashed"] is True
            and q["status"]=="SCHEMA_PROFILED" and q["source_data_rows"]==89041
            and q["workbook"]["sha256"]==DIGEST and q["workbook"]["bytes"]==38702621
            and q["dictionary_download"]["sha256"]==DICT_DIGEST
            and q["worksheets"][0]["original_columns"]==29
            and q["worksheets"][0]["header_sha256"]==HEADER_DIGEST
            and q["retained_row_level_records"]==q["azure_writes"]==0 and q["public_promotion"] is False,
            "exact source proof")
    return q

def blank(v):
    return v is None or v==""

def literal(v,allowed):
    if blank(v):return None,"blank"
    if isinstance(v,str) and v==v.strip() and v.casefold() in allowed:return v,"qualified"
    return None,"unqualified_literal"

def ccn(v):
    if blank(v):return None,"blank"
    if isinstance(v,str) and re.fullmatch(r"[0-9]{6}",v):return v,"qualified"
    if isinstance(v,str) and v.casefold()=="pending":return v,"pending"
    return None,"unqualified_literal"

def event_id(v):
    if blank(v):return None,"blank"
    if isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9]+(?:[-][A-Za-z0-9]+)*",v) and len(v)<=32:return v,"qualified"
    if type(v) is int and 0<=v<=10**15:return str(v),"qualified"
    return None,"unqualified_literal"

def day(v):
    if blank(v):return None,"blank"
    if isinstance(v,datetime):
        if v.time()!=datetime.min.time():return None,"unqualified_literal"
        d=v.date()
    elif isinstance(v,date):d=v
    else:return None,"unqualified_literal"
    if date(2021,10,1)<=d<=date(2026,9,30):return d.isoformat(),"qualified"
    return None,"outside_dictionary_period"

def visit(v):
    if blank(v):return None,"blank"
    if type(v) is int and 1<=v<=999:return str(v),"qualified"
    if isinstance(v,str) and re.fullmatch(r"[1-9][0-9]{0,2}",v):return v,"qualified"
    return None,"unqualified_literal"

def tag(v):
    if blank(v):return None,"blank"
    if isinstance(v,str) and re.fullmatch(r"[EKL][0-9]{4}",v):return v,"qualified"
    return None,"unqualified_literal"

def project_row(ordinal,values):
    row=tuple(values)+(None,)*(29-len(values))
    require(len(row)==29,"column bound")
    authority=literal(row[8],AUTHORITY)
    is_sa=authority[1]=="qualified" and authority[0].casefold() in STATE_AUTHORITY
    def sa_only(value,func):
        return func(value) if is_sa or blank(value) else (None,"authority_scope_held")
    vals={
        "reported_ccn":ccn(row[0]),"reported_state":literal(row[4],STATE_LITERALS),
        "certification_status":sa_only(row[7],lambda x:literal(x,CERTIFICATION)),
        "survey_authority":authority,"survey_type":literal(row[9],SURVEY_TYPES),
        "survey_end_date":day(row[10]),"survey_event":event_id(row[11]),
        "survey_visit":sa_only(row[12],visit),"deficiency_tag":tag(row[13]),
        "tag_level":literal(row[16],LEVEL),"immediate_jeopardy":literal(row[17],YES_NO),
    }
    code,tag_status=vals["deficiency_tag"]
    level,level_status=vals["tag_level"]
    kind=("no_tag_reported" if tag_status=="blank" else "unqualified_tag" if tag_status!="qualified"
          else "memo" if code[-4:] in ("0000","9999") else "nonmemo_tag")
    if level_status=="qualified" and ((level.casefold()=="memo")!=(kind=="memo")):
        kind="tag_level_conflict"
    return (ordinal,*(v for k in FIELDS for v in vals[k]),kind)

def encode(value):
    return json.dumps(value,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()

def rows_digest(rows):
    h=hashlib.sha256()
    for row in rows:h.update(encode(row)+b"\n")
    return h.hexdigest()

def summarize(rows,expected):
    require(len(rows)==expected,"source row count")
    states={k:Counter() for k in FIELDS}
    domains={k:Counter() for k in ("certification_status","survey_authority","survey_type","tag_level","immediate_jeopardy")}
    kinds=Counter();contexts=set();event_keys=set();date_values=[]
    for ordinal,row in enumerate(rows,2):
        require(row[0]==ordinal and len(row)==len(COLS),"row ordinal/schema")
        d=dict(zip(COLS,row))
        for f in FIELDS:
            status=d[f+"_status"];v=d[f]
            require(status in {"qualified","blank","pending","unqualified_literal","outside_dictionary_period","authority_scope_held"} and
                    ((isinstance(v,str) and bool(v)) if status in {"qualified","pending"} else v is None),
                    "field status/value parity")
            require(status!="pending" or f=="reported_ccn","pending identity only")
            states[f][status]+=1
            if f in domains and status=="qualified":domains[f][v]+=1
        kinds[d["row_kind"]]+=1
        require(d["row_kind"] in {"memo","nonmemo_tag","no_tag_reported","unqualified_tag","tag_level_conflict"},"row class")
        if d["survey_end_date"] is not None:date_values.append(d["survey_end_date"])
        if d["reported_ccn_status"]=="qualified" and d["reported_state_status"]=="qualified":
            contexts.add((d["reported_ccn"],d["reported_state"]))
            if all(d[f+"_status"]=="qualified" for f in ("survey_authority","survey_end_date","survey_event")):
                event_keys.add((d["reported_ccn"],d["reported_state"],d["survey_authority"],d["survey_event"],d["survey_end_date"]))
    require(all(sum(c.values())==expected for c in states.values()) and sum(kinds.values())==expected,"field population")
    return {"stored_rows":expected,"source_observations":expected,
            "projected_rows_sha256":rows_digest(rows),"field_states":{k:dict(v) for k,v in states.items()},
            "qualified_literal_domains":{k:dict(v) for k,v in domains.items()},
            "row_kinds":dict(kinds),"qualified_reported_ccn_state_contexts":len(contexts),
            "qualified_source_scoped_event_keys":len(event_keys),
            "survey_date_min":min(date_values) if date_values else None,
            "survey_date_max":max(date_values) if date_values else None,
            "source_rows_removed_as_duplicates":0,"confirmed_facility_associations":0,
            "confirmed_property_links":0,"retained_narratives":0,"held_original_column_ordinals":HOLD_ORDINALS,
            "projected_columns":list(COLS),"public_promotion":False,"scope":SCOPE}

def project(path,q):
    source.safe_zip(path,"xl/workbook.xml",2_000_000_000)
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(book.worksheets)==1,"one worksheet")
        sheet=book.worksheets[0];sheet.reset_dimensions()
        it=iter(sheet.iter_rows(values_only=True))
        header=tuple(next(it,()))
        require(len(header)==29 and hashlib.sha256(encode(header)).hexdigest()==q["worksheets"][0]["header_sha256"],
                "exact original header identity")
        require(all(header[f["ordinal"]-1]==f["header"] for f in q["worksheets"][0]["fields"] if f["header"] is not None),
                "known header parity")
        presence=[Counter() for _ in header];rows=[]
        for ordinal,row in enumerate(it,2):
            row=list(row)
            while row and row[-1] is None:row.pop()
            require(ordinal<=q["source_data_rows"]+1 and 0<len(row)<=29 and any(not blank(v) for v in row),"source row bound")
            for i,c in enumerate(presence):c[source.shape(row[i] if i<len(row) else None)]+=1
            rows.append(project_row(ordinal,row))
        require(len(rows)==q["source_data_rows"] and all(dict(c)==f["shape_counts"] for c,f in zip(presence,q["worksheets"][0]["fields"])),
                "full original field shape parity")
        return rows
    finally:book.close()

def write(rows,path):
    require(not path.exists(),"fresh private projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE observations (source_ordinal INTEGER PRIMARY KEY, "+", ".join(x+" TEXT" for x in COLS[1:])+")")
        with db:db.executemany("INSERT INTO observations VALUES ("+",".join("?" for _ in COLS)+")",rows)

def read(path,q):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations"} and
                tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==COLS,"exact SQLite field scope")
        rows=db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()
    return rows,summarize(rows,q["source_data_rows"])

def independent(store,national,root,q):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pins={x["path"]:x for x in rec["files"]};prefix=rec["payload_prefix"]
    db=root/"restored.sqlite3";audit_path=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],audit_path)
    rows,summary=read(db,q);audit=json.loads(audit_path.read_bytes())
    require(summary==audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"]
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and rec["publisher"]["sha256"]==DIGEST and rec["publisher"]["projected_rows_sha256"]==rows_digest(rows),"restored parity")
    ext.unchanged(store,national)
    return rec

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--restore-sha256")
    args=p.parse_args();stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh receipt");q=proof();a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="qcor-hospice-structured-") as tmp:
                root=Path(tmp);downloads=0
                if args.restore_sha256:require(args.restore_sha256==DIGEST,"exact restore pin")
                elif storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete prior archive")
                    stage="pinned_publisher_workbook"
                    path=root/"source.xlsx";meta=source.download(source.WORKBOOK,path,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");downloads=1
                    require(meta["sha256"]==DIGEST and meta["bytes"]==q["workbook"]["bytes"],"publisher edition changed")
                    stage="dictionary_scoped_field_projection"
                    rows=project(path,q);summary=summarize(rows,q["source_data_rows"])
                    db=root/"projection.sqlite3";write(rows,db);back,check=read(db,q)
                    require(back==rows and check==summary,"local exact projection parity")
                    meta.update(kind="qcor_hospice_posted_deficiencies",report_url=source.REPORT,
                                dictionary_sha256=DICT_DIGEST,dictionary_review_run=47168644296,
                                original_header_sha256=HEADER_DIGEST,structural_qualification_run=47167328014,
                                projected_rows_sha256=rows_digest(rows),projection_schema=1,
                                source_workbook_retained=False,source_use_scope="Public official factual structured fields; private bounded projection; public reuse pending.")
                    audit={"publisher":meta,"summary":summary,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,
                           "original_field_profile":q["worksheets"][0],"reuse_review":"pending"}
                    stage="immutable_archive_publish";storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_readback";rec=independent(store,national,root,q)
            out={"status":"PASS","source_sha256":DIGEST,"publisher_downloads":downloads,"receipt":rec,
                 "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("FACILITYSIGNAL_QCOR_HOSPICE_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,"Hospice structured archive stopped at "+stage+"; no raw source values emitted.\n")

if __name__=="__main__":main()
