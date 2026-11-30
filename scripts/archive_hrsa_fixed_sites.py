"""FS-009: private, source-native HRSA fixed-site evidence.

New independently hashed CSV/metadata retrieval; no substitution for historical
pins, no raw CSV retention, no suppressed-site reconstruction or public rows.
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
from collections import Counter
from contextlib import closing
from pathlib import Path

import openpyxl
import azure_national_archive as archive
from build_combined import require, check_integrity, sha, readonly
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import qualify_hrsa_sites as prior

ROOT = Path(__file__).resolve().parents[1]
KEY = "hrsa-fixed-health-center-sites"
STATES = set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC AS GU MP PR VI FM MH PW".split())
EXCLUDED = re.compile(r"shelter|domestic[\s_-]*violence|battered|carceral|correctional|detention|prison|confidential|protected[\s_-]*location|safe[\s_-]*house", re.I)
MISSING = {"","na","n a","not available","not applicable","unknown","suppressed","redacted","null","none"}
# Retain a small source-native fixed-site slice; neither source ID is a parcel,
# CCN, NPI or proven organization key across publishers. No contacts or coords.
FIELDS = {
    "BPHC Assigned Number":"site_id",
    "BHCMIS Organization Identification Number":"reported_organization_id",
    "Site Name":"site_name",
    "Site Address":"site_address",
    "Site City":"site_city",
    "Site State Abbreviation":"site_state",
    "Site Postal Code":"site_postal",
    "Health Center Location Type Description":"reported_location_type",
    "Health Center Service Delivery Site Location Setting Description":"reported_setting",
    "Operating Hours per Week":"reported_hours_text",
    "Health Center Operator Description":"reported_operator_text",
    "Health Center Operating Schedule Description":"reported_schedule_text",
    "Site Added to Scope this Date":"reported_scope_date_text",
    "Data Warehouse Record Create Date":"reported_record_date_text",
}
REQUIRED = set(FIELDS) - {"Operating Hours per Week","Health Center Operator Description",
                         "Health Center Operating Schedule Description","Site Added to Scope this Date",
                         "Data Warehouse Record Create Date"}
STATUS = "Site Status Description"  # known historical definition conflict: omit.

def heads(url, observed):
    req=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"FacilitySignal institutional source qualification"})
    with urllib.request.build_opener(prior.Redirect()).open(req,timeout=60) as res:
        require(res.geturl()==url,"HRSA HEAD URL changed")
        etag=res.headers.get("ETag");modified=res.headers.get("Last-Modified")
        require(bool(etag or modified),"missing HRSA version headers")
        require(etag==observed["etag"] and modified==observed["last_modified"],"HRSA source changed during acquisition")
        n=res.headers.get("Content-Length")
        if n is not None:require(int(n)==observed["bytes"],"HRSA content length drift")

def field_definitions(data):
    # Reuse the known workbook expansion and dimensions gates.
    prior.dictionary(data)
    book=openpyxl.load_workbook(io.BytesIO(data),read_only=True,data_only=True,keep_links=False)
    out={h:[] for h in FIELDS}
    try:
        require(len(book.sheetnames)==2,"HRSA metadata sheet count")
        sheet=book.worksheets[0];sheet.reset_dimensions()
        rows=sheet.iter_rows(values_only=True)
        header=next(rows)
        require(len(header)>=11 and isinstance(header[0],str) and isinstance(header[3],str)
                and any(x in prior.norm(header[0]) for x in ("field","label","column","name"))
                and any(x in prior.norm(header[3]) for x in ("definition","description")),
                "HRSA dictionary role headers")
        by_norm={prior.norm(h):h for h in FIELDS}
        for i,row in enumerate(rows,2):
            require(i<=2000 and len(row)<=100,"HRSA dictionary bounds")
            if not row or not isinstance(row[0],str):continue
            h=by_norm.get(prior.norm(row[0]))
            if h is None:continue
            definition=row[3] if len(row)>3 else None
            domain=row[10] if len(row)>10 else None
            if isinstance(definition,str) and definition.strip():
                require(len(definition)<=5000,"HRSA definition length")
                out[h].append({"row":i,"definition":definition.strip(),
                               "domain_sha256":hashlib.sha256(str(domain).encode()).hexdigest()
                               if domain not in (None,"") else None})
    finally:book.close()
    result={}
    for h,entries in out.items():
        defs={x["definition"] for x in entries}
        domains={x["domain_sha256"] for x in entries if x["domain_sha256"] is not None}
        if len(defs)==1:
            result[h]={"definition":next(iter(defs)),"dictionary_rows":[x["row"] for x in entries],
                       "domain_status":"conflicting" if len(domains)>1 else "not_interpreted",
                       "domain_sha256s":sorted(domains)}
    require(REQUIRED<=set(result),"required HRSA dictionary definition missing or conflicting")
    return result

def rows(data,expected_headers):
    f=io.StringIO(data.decode("utf-8-sig"),newline="")
    reader=csv.reader(f,strict=True)
    header=next(reader,None)
    require(header==expected_headers or header==expected_headers+[""],"HRSA site schema drift")
    for ordinal,values in enumerate(reader,1):
        require(ordinal<=100000,"HRSA row bound")
        if len(values)==len(expected_headers)+1 and values[-1]=="" and header[-1]=="":
            values=values[:-1]
        require(len(values)==len(expected_headers),"HRSA row width")
        yield ordinal,dict(zip(expected_headers,values,strict=True))

def missing(s):return prior.norm(s) in MISSING

def classify(row):
    if any(missing(row[h]) for h in ("Site Address","Site Postal Code",
            "Health Center Location Type Description","Health Center Service Delivery Site Location Setting Description")):
        return "excluded_incomplete_or_suppressed"
    if any(EXCLUDED.search(v) for v in row.values()):
        return "excluded_sensitive_setting"
    if prior.norm(row["Health Center Location Type Description"]) not in {"permanent","seasonal"}:
        return "excluded_not_fixed_location"
    if any(missing(row[h]) for h in ("BPHC Assigned Number","Site Name","Site City","Site State Abbreviation")):
        return "excluded_incomplete_identity"
    if row["Site State Abbreviation"].strip() not in STATES:
        return "excluded_unrecognized_jurisdiction"
    if not re.fullmatch(r"\d{5}(?:-\d{4})?",row["Site Postal Code"].strip()):
        return "excluded_unrecognized_postal"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._-]{0,79}",row["BPHC Assigned Number"].strip()):
        return "excluded_site_key_shape"
    return "retained"

def project(data,metadata_defs,dbpath,expected_headers):
    require(not dbpath.exists(),"projection exists")
    retained_fields=[h for h in FIELDS if h in metadata_defs]
    require(REQUIRED<=set(retained_fields),"required dictionary field unavailable")
    columns=[FIELDS[h] for h in retained_fields]
    require(set(retained_fields)<=set(expected_headers) and STATUS not in retained_fields,"projection field scope")
    counts=Counter();states=Counter();kinds=Counter();seen=set()
    with closing(sqlite3.connect(dbpath)) as db:
        db.execute("CREATE TABLE sites (source_ordinal INTEGER PRIMARY KEY,"+
                   ",".join(c+" TEXT NOT NULL"+(" UNIQUE" if c=="site_id" else "") for c in columns)+")")
        for ordinal,row in rows(data,expected_headers):
            state=classify(row);counts[state]+=1
            if state!="retained":continue
            key=row["BPHC Assigned Number"].strip()
            require(key not in seen,"duplicate retained HRSA site key")
            seen.add(key)
            vals=[row[h] for h in retained_fields]
            require(all(len(v)<=2000 and not any(ord(c)<32 for c in v) for v in vals),"retained HRSA literal bounds")
            db.execute("INSERT INTO sites VALUES("+",".join("?" for _ in range(1+len(vals)))+")",(ordinal,*vals))
            states[row["Site State Abbreviation"].strip()]+=1
            kinds[prior.norm(row["Health Center Location Type Description"])]+=1
        n=counts["retained"]
        require(n>0 and n==len(seen)==sum(states.values())==sum(kinds.values())==
                db.execute("SELECT count(*) FROM sites").fetchone()[0],"HRSA retained reconciliation")
        db.execute("CREATE INDEX sites_state ON sites(site_state)")
        db.execute("CREATE INDEX sites_org ON sites(reported_organization_id)")
        db.commit();check_integrity(db)
    return {"input_rows":sum(counts.values()),"stored_rows":n,"row_dispositions":dict(counts),
            "reported_state_counts":dict(states),"fixed_location_types":dict(kinds),
            "retained_columns":["source_ordinal",*columns],
            "dictionary_definition_fields":len(retained_fields),"domain_codes_interpreted":0,
            "site_status_retained":False,"protected_or_incomplete_rows_retained":0,
            "nonfixed_addresses_retained":0,"contact_fields_retained":0,
            "coordinate_fields_retained":0,"raw_source_retained":False,
            "canonical_property_links":0,"public_promotion":False,
            "scope":"Public source-native fixed-location site observations. Source and metadata captured together; no publisher assertion of a shared edition identifier. No inferred active operation, ownership, parcel, license or CCN linkage."}

def recover(store,national,rec,root):
    root.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,root/f["path"])
    audit=json.loads((root/"audit.json").read_text())
    require(audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"] and
            sha(root/"projection.sqlite3")==audit["projection_sha256"],"HRSA restored audit or digest mismatch")
    with closing(readonly(root/"projection.sqlite3")) as db:
        check_integrity(db)
        require([r[1] for r in db.execute("PRAGMA table_info(sites)")]==
                rec["summary"]["retained_columns"],"HRSA restored schema mismatch")
        count=db.execute("SELECT count(*) FROM sites").fetchone()[0]
        require(count==rec["summary"]["stored_rows"],"HRSA restored count mismatch")
        require(dict(db.execute("SELECT trim(site_state),count(*) FROM sites GROUP BY trim(site_state)"))==
                rec["summary"]["reported_state_counts"],"HRSA restored state counts")
        require(not db.execute("SELECT 1 FROM sites WHERE trim(site_address)='' OR trim(site_postal)='' OR lower(trim(reported_location_type)) NOT IN ('permanent','seasonal') LIMIT 1").fetchone(),"HRSA restored exclusion invariant")
    ext.unchanged(store,national)
    return {"status":"PASS","restored_site_observations":count,"checksum_files":2,
            "sqlite_integrity":"passed","public_promotion":False}

def run(store,national,root):
    baseline=json.loads((ROOT/"research/coverage_status.json").read_text())["hrsa_sites_screening_baseline"]["audit"]
    meta,meta_pin=prior.retrieve(prior.META,1_000_000)
    data,source_pin=prior.retrieve(prior.CSV,35_000_000)
    heads(prior.META,meta_pin);heads(prior.CSV,source_pin)
    definitions=field_definitions(meta)
    cells,_=prior.dictionary(meta)
    screened=prior.audit(data,cells)
    require(screened["mapping_complete"] and screened["missing_site_id"]==screened["duplicate_site_id"]==0,
            "HRSA baseline privacy/structural checks")
    identity={"source_sha256":source_pin["sha256"],"dictionary_sha256":meta_pin["sha256"],"projector_version":1}
    source={"kind":"hrsa_site_csv_metadata_pair","sha256":hashlib.sha256(archive.encode(identity)).hexdigest(),
            "identity":identity,"source":source_pin,"dictionary":meta_pin,
            "catalog":"https://catalog.data.gov/dataset/health-center-service-delivery-and-lookalike-sites",
            "license":"https://creativecommons.org/publicdomain/zero/1.0/"}
    out=root/"projection.sqlite3";summary=project(data,definitions,out,baseline["headers"])
    require(summary["input_rows"]==screened["input_rows"] and summary["stored_rows"]<=screened["privacy_screened_rows"],"HRSA screening reconciliation")
    # Drop raw inputs before Azure publication; only projection and metadata audit persist.
    del data,meta
    rec=storage.existing(store,KEY,source["sha256"])
    if rec:
        require(rec["summary"]==summary,"existing HRSA projection differs")
    else:
        audit={"publisher":source,"summary":summary,"field_definitions":definitions,
               "prior_privacy_screened_rows":screened["privacy_screened_rows"],
               "projection_sha256":sha(out),"projection_bytes":out.stat().st_size,
               "reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    return {"receipt":rec,"independent_restore":recover(store,national,rec,root/"restore"),
            "publisher_downloads":2}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"receipt exists")
    archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="facilitysignal-hrsa-sites-") as d:
            result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_HRSA_FIXED_SITES_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        # Never emit row values, arbitrary HTTP error bodies or credentials.
        allowed_errors={"HRSA dictionary role headers","HRSA metadata sheet count",
            "required HRSA dictionary definition missing or conflicting","HRSA site schema drift",
            "HRSA source changed during acquisition","missing HRSA version headers",
            "HRSA content length drift","HRSA row width","HRSA retained reconciliation",
            "retained HRSA literal bounds","HRSA baseline privacy/structural checks",
            "HRSA screening reconciliation","duplicate retained HRSA site key"}
        detail=str(e) if isinstance(e,ValueError) and str(e) in allowed_errors else None
        print("FACILITYSIGNAL_HRSA_FIXED_SITES_FAILED",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),"stage_detail":detail}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
