"""Archive complete current CMS hospital reference and HCAHPS collections.

Use the existing immutable source archive and independent readback. Keep all
source-native literals and row ordinals; hospital telephone values are restricted
to presence as in Hospital General Information. No individual patient records,
property linkage, inference of quality or public promotion.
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
from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path

import azure_national_archive as a
import collect_cms as cms
from build_combined import require, sha
from scripts import archive_cms_hospital_general as h
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts.cms_hospital_clinical_specs import CLINICAL_SPECS, LIMIT as CLINICAL_LIMIT
from scripts.cms_hospital_oas_specs import OAS_SPECS, LIMIT as OAS_LIMIT
from scripts.cms_hospital_payment_specs import PAYMENT_SPECS, LIMIT as PAYMENT_LIMIT, unit as payment_unit, period_pairs as payment_period_pairs
from scripts.cms_hospital_pch_specs import PCH_SPECS, LIMIT as PCH_LIMIT, unit as pch_unit
from scripts.cms_hospital_supplemental_specs import SUPPLEMENTAL_SPECS, LIMIT as SUPPLEMENTAL_LIMIT, unit as supplemental_unit
from scripts.cms_hospital_catalog_specs import CATALOG_SPECS, LIMIT as CATALOG_LIMIT, unit as catalog_unit
from scripts.cms_hospital_remaining_specs import REMAINING_SPECS, CONTRACTS as REMAINING_CONTRACTS, VHA, DIRECTORY_CANDIDATE, LIMIT as REMAINING_LIMIT, unit as remaining_unit

RELEASE="2026-11-12"
IDENTITY=("Facility ID","Facility Name","Address","City/Town","State","ZIP Code","County/Parish","Telephone Number")
SURVEY=("HCAHPS Measure ID","HCAHPS Question","HCAHPS Answer Description")
HOSPITAL=IDENTITY+SURVEY+("Patient Survey Star Rating","Patient Survey Star Rating Footnote","HCAHPS Answer Percent","HCAHPS Answer Percent Footnote","HCAHPS Linear Mean Value","Number of Completed Surveys","Number of Completed Surveys Footnote","Survey Response Rate Percent","Survey Response Rate Percent Footnote","Start Date","End Date")
NATIONAL=SURVEY+("HCAHPS Answer Percent","Footnote","Start Date","End Date")
SPECS={
    "footnote":("cms-hospital-footnote-crosswalk-"+RELEASE,"y9us-9xdf",("Footnote","Footnote Text"),32,"publisher footnote definition"),
    "dates":("cms-hospital-measure-dates-"+RELEASE,"4j6d-yzce",("Measure ID","Measure Name","Measure Start Quarter","Start Date","Measure End Quarter","End Date"),178,"publisher measure collection period"),
    "hospital":("cms-hcahps-hospital-"+RELEASE,"dgck-syfz",HOSPITAL,512209,"hospital aggregate survey measure/response-category observation"),
    "state":("cms-hcahps-state-"+RELEASE,"84jm-wiui",("State",)+NATIONAL,4704,"publisher state aggregate survey response-category observation"),
    "national":("cms-hcahps-national-"+RELEASE,"99ue-w85f",NATIONAL,None,"publisher national aggregate survey response-category observation"),
}
REUSE="https://data.cms.gov/provider-data/topics/hospitals/about-data"
DICTIONARY="https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospital/HOSPITAL_Data_Dictionary.pdf"
LIMIT="Official aggregated, publisher-reported patient experience and reference data; not individual reviews, patient records, current performance, unique responses, clinical risk or property identity. Survey counts and response rates repeat across measure rows and must not be summed. Preserve missingness and original dates. Provider joins use exact reported CCN/state only; unresolved rows retained. No public promotion."
RAW_LIMIT=16*1024*1024

def canonical(v):
    return json.dumps(v,sort_keys=True,ensure_ascii=True,separators=(",",":"))

def scope(which):
    if which in REMAINING_SPECS:return REMAINING_SPECS[which]
    key,ident,fields,n,grain=SPECS[which] if which in SPECS else CLINICAL_SPECS[which] if which in CLINICAL_SPECS else OAS_SPECS[which] if which in OAS_SPECS else PCH_SPECS[which] if which in PCH_SPECS else PAYMENT_SPECS[which] if which in PAYMENT_SPECS else SUPPLEMENTAL_SPECS[which] if which in SUPPLEMENTAL_SPECS else CATALOG_SPECS[which]
    return key,ident,fields,n,grain

def provider_grain(which):
    fields=scope(which)[2]
    return fields[:len(IDENTITY)]==IDENTITY or (which in PAYMENT_SPECS or which in PCH_SPECS or which in CATALOG_SPECS or which in REMAINING_SPECS) and "Facility ID" in fields

def phone_index(which):
    fields=scope(which)[2]
    return fields.index("Telephone Number") if "Telephone Number" in fields else None

def inventory(which):
    key,ident,fields,n,grain=scope(which)
    out=[]
    for i,f in enumerate(fields,1):
        private=f=="Telephone Number"
        unit=("presence only" if private else "percent" if f.endswith("Percent") else "stars" if f=="Patient Survey Star Rating" else "completed questionnaires" if f=="Number of Completed Surveys" else "publisher date literal" if f.endswith(" Date") else "source-native text")
        if which in CLINICAL_SPECS and f in ("Score","National Rate","Lower Estimate","Higher Estimate","Denominator","Sample"):
            unit="measure-specific publisher literal; definition qualification pending"
        if which in CLINICAL_SPECS and (f.startswith("Number of Hospitals ") or f in ("Number of Patients","Number of Patients Returned")):
            unit="publisher-reported count literal; not additive across measures"
        if which in PAYMENT_SPECS and not private:unit=payment_unit(which,f)
        if which in PCH_SPECS and not private:unit=pch_unit(f,unit)
        if which in SUPPLEMENTAL_SPECS and not private:unit=supplemental_unit(which,f)
        if which in CATALOG_SPECS and not private:unit=catalog_unit(f,unit)
        if which in REMAINING_SPECS and not private:unit=remaining_unit(f,unit)
        out.append({"ordinal":i,"field":f,"grain":grain,"type":"boolean presence only" if private else "exact source-native text","unit":unit,
            "definition_basis":"publisher column name and catalog description; detailed dictionary interpretation tracked separately",
            "measurement_period":"source-reported fiscal year and named date-pair periods where present; not source publication date" if which in PAYMENT_SPECS else "source reporting year and named date-pair periods where present; not source publication date" if which in CATALOG_SPECS or which in REMAINING_SPECS else "source-reported Start Date and End Date where present; not source publication date",
            "missingness":"blank, Not Available, Not Applicable, and other source literals preserved separately",
            "disposition":"restricted_presence_only" if private else "private_exact_literal",
            "exclusion_reason":"existing institutional telephone presence-only restriction" if private else None,
            "source_id":ident,"public_accessibility":"not established by archive","dictionary":DICTIONARY})
    return out

def state_of(raw):
    v=raw.strip()
    if not v:return "blank"
    low=v.casefold()
    if low=="not available":return "not_available"
    if low=="not applicable":return "not_applicable"
    if low=="suppressed":return "suppressed"
    return "reported_literal"

def numeric_state(f,raw):
    status=state_of(raw)
    if status!="reported_literal":return status
    v=raw.strip()
    if f=="Patient Survey Star Rating":
        return "qualified_star" if v in {"1","2","3","4","5"} else "unqualified_literal"
    if f in ("HCAHPS Answer Percent","OAS CAHPS Answer Percent","Survey Response Rate Percent"):
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",v):return "unqualified_literal"
        return "numeric_percent_0_100" if 0<=float(v)<=100 else "numeric_outside_percent_domain"
    if f=="Number of Completed Surveys":
        return "nonnegative_integer" if re.fullmatch(r"[0-9]+",v) else "unqualified_literal"
    if f in ("HCAHPS Linear Mean Value","OAS CAHPS Linear Mean Value"):
        return "numeric_literal" if re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?",v) else "unqualified_literal"
    return status

def dates(values,fields):
    if "Start Date" not in fields:return ("not_applicable",None,None)
    raw=[values[fields.index(f)] for f in ("Start Date","End Date")]
    if not all(v and v.strip() for v in raw):return ("missing_date",None,None)
    try:
        d=[datetime.strptime(v.strip(),"%m/%d/%Y").date().isoformat() for v in raw]
    except ValueError:return ("unqualified_date",None,None)
    return ("qualified_period",*d) if d[0]<=d[1] else ("reversed_period",None,None)

def association(which,v,keys):
    if not provider_grain(which):return (None,None,"not_provider_grain")
    if which=="catalog-asc-quality-facility":
        fields=scope(which)[2];ccn=v[fields.index("Facility ID")].strip().upper();st=v[fields.index("State")].strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{10}",ccn) or not re.fullmatch(r"[A-Z]{2}",st):return (None,None,"unqualified_reported_key")
        return (ccn,st,"asc_directory_not_qualified")
    if which in VHA:
        fields=scope(which)[2];ident=v[fields.index("Facility ID")].strip().upper();st=v[fields.index("State")].strip().upper()
        if not re.fullmatch(r"[A-Z0-9-]{1,32}",ident) or not re.fullmatch(r"[A-Z]{2}",st):return (None,None,"unqualified_vha_reported_key")
        return (ident,st,"vha_directory_not_qualified")
    if which in PAYMENT_SPECS or which in PCH_SPECS or which in CATALOG_SPECS or which in REMAINING_SPECS:
        fields=scope(which)[2];ccn=v[fields.index("Facility ID")].strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{6}",ccn):return (None,None,"unqualified_reported_key")
        if "State" not in fields:return (ccn,None,"reported_ccn_only_no_state")
        st=v[fields.index("State")].strip().upper()
        if not re.fullmatch(r"[A-Z]{2}",st):return (ccn,None,"unqualified_reported_state")
        return (ccn,st,"one_exact_ccn_state_candidate" if (ccn,st) in keys else "no_exact_ccn_state_candidate")
    ccn,st=v[0].strip().upper(),v[4].strip().upper()
    if which=="oas-asc-facility":
        if not re.fullmatch(r"[A-Z0-9]{10}",ccn) or not re.fullmatch(r"[A-Z]{2}",st):return (None,None,"unqualified_reported_key")
        return (ccn,st,"asc_directory_not_qualified")
    if not re.fullmatch(r"[A-Z0-9]{6}",ccn) or not re.fullmatch(r"[A-Z]{2}",st):
        return (None,None,"unqualified_reported_key")
    return (ccn,st,"one_exact_ccn_state_candidate" if (ccn,st) in keys else "no_exact_ccn_state_candidate")

def project_row(which,ordinal,raw,keys):
    _,_,fields,_,_=scope(which)
    require(len(raw)==len(fields) and type(ordinal) is int and ordinal>0,"source row shape")
    require(all(type(v) is str and len(v)<=4096 and all(c.isprintable() or c in "\t\r\n" for c in v) for v in raw),"bounded structured source literal")
    v=list(raw);phone=None
    pi=phone_index(which)
    if pi is not None:phone=int(bool(v[pi].strip()));v[pi]=None
    ccn,st,status=association(which,v,keys)
    return (ordinal,canonical(v),phone,ccn,st,status)

def validate_row(which,row,keys):
    o,encoded,phone,ccn,st,status=row
    _,_,fields,_,_=scope(which)
    v=json.loads(encoded)
    require(type(o) is int and o>0 and type(v) is list and len(v)==len(fields) and canonical(v)==encoded,"stored literal schema")
    pi=phone_index(which)
    if pi is not None:
        require(v[pi] is None and phone in (0,1) and type(phone) is int,"telephone restriction")
    else:require(phone is None,"unexpected telephone presence")
    require(all(type(x) is str and len(x)<=4096 and all(c.isprintable() or c in "\t\r\n" for c in x) for i,x in enumerate(v) if i!=pi),"stored literal domain")
    require((ccn,st,status)==association(which,v,keys),"provider candidate parity")
    return v

def reader(which,stream,keys):
    _,_,fields,_,_=scope(which)
    rows=csv.reader(stream,strict=True)
    require(tuple(next(rows))==fields,"exact publisher header")
    for o,raw in enumerate(rows,1):yield project_row(which,o,raw,keys)

class Reconciliation:
    def __init__(self,which,keys):
        self.which=which;self.keys=keys
        self.fields=scope(which)[2];self.n=0
        self.hash=hashlib.sha256();self.profiles=[Counter() for _ in self.fields]
        self.associations=Counter();self.periods=Counter();self.providers=set();self.matched=set()
        self.measure_ids=set()
        self.payment_periods={pair:Counter() for pair in payment_period_pairs(self.fields)} if which in PAYMENT_SPECS else {}
        self.fiscal_years=Counter()
        self.catalog_years=Counter()
        self.catalog_periods={start:Counter() for start in self.fields if start.endswith("Start Date") and start.replace("Start Date","End Date") in self.fields} if which in CATALOG_SPECS or which in REMAINING_SPECS else {}
    def add(self,row):
        self.n+=1
        require(row[0]==self.n,"source ordinal sequence")
        v=validate_row(self.which,row,self.keys)
        self.hash.update((canonical(row)+"\n").encode("ascii"))
        for i,f in enumerate(self.fields):
            classification=("present" if row[2] else "blank") if f=="Telephone Number" else numeric_state(f,v[i])
            if (self.which in PAYMENT_SPECS or self.which in CATALOG_SPECS or self.which in REMAINING_SPECS) and f!="Telephone Number":
                if v[i].strip().casefold()=="n/a":classification="publisher_na_literal"
                elif v[i].strip().casefold()=="too few to report":classification="too_few_to_report"
            self.profiles[i][classification]+=1
        self.associations[row[5]]+=1
        if row[3] is not None:self.providers.add((row[3],row[4]))
        if row[5]=="one_exact_ccn_state_candidate":self.matched.add((row[3],row[4]))
        period=dates(v,self.fields)
        self.periods[period]+=1
        for (start,end),counts in self.payment_periods.items():counts[dates([v[self.fields.index(start)],v[self.fields.index(end)]],("Start Date","End Date"))]+=1
        if self.which in PAYMENT_SPECS and "Fiscal Year" in self.fields:self.fiscal_years[v[self.fields.index("Fiscal Year")]]+=1
        if self.which in CATALOG_SPECS and "Year" in self.fields:self.catalog_years[v[self.fields.index("Year")]]+=1
        for start,counts in self.catalog_periods.items():counts[dates([v[self.fields.index(start)],v[self.fields.index(start.replace("Start Date","End Date"))]],("Start Date","End Date"))]+=1
        if "HCAHPS Measure ID" in self.fields:self.measure_ids.add(v[self.fields.index("HCAHPS Measure ID")])
        elif "OAS CAHPS Measure ID" in self.fields:self.measure_ids.add(v[self.fields.index("OAS CAHPS Measure ID")])
        elif "Measure ID" in self.fields:self.measure_ids.add(v[self.fields.index("Measure ID")])
    def summary(self,expected,raw_retained):
        require(self.n==expected and self.n>0,"independent publisher row count")
        out={"stored_rows":self.n,"source_observations":self.n,"source_columns":len(self.fields),
            "exact_literal_columns":len(self.fields)-int(phone_index(self.which) is not None),
            "restricted_presence_columns":int(phone_index(self.which) is not None),
            "projected_rows_sha256":self.hash.hexdigest(),
            "field_inventory":inventory(self.which),
            "field_value_states":{f:dict(c) for f,c in zip(self.fields,self.profiles)},
            "association_states":dict(self.associations),"distinct_reported_provider_keys":len(self.providers),
            "distinct_exact_directory_candidates":len(self.matched),
            "period_counts":[{"state":k[0],"start":k[1],"end":k[2],"rows":v} for k,v in sorted(self.periods.items(),key=lambda p:canonical(p[0]))],
            "distinct_measure_literals":len(self.measure_ids),
            "raw_csv_retained":raw_retained,"telephone_literals_retained":0,"patient_records_retained":0,
            "confirmed_property_links":0,"public_promotion":False,"limits":CLINICAL_LIMIT if self.which in CLINICAL_SPECS else OAS_LIMIT if self.which in OAS_SPECS else PAYMENT_LIMIT if self.which in PAYMENT_SPECS else PCH_LIMIT if self.which in PCH_SPECS else SUPPLEMENTAL_LIMIT if self.which in SUPPLEMENTAL_SPECS else CATALOG_LIMIT if self.which in CATALOG_SPECS else REMAINING_LIMIT if self.which in REMAINING_SPECS else LIMIT}
        if self.which in PAYMENT_SPECS:
            out["fiscal_year_literals"]=dict(self.fiscal_years)
            out["named_period_counts"]={start+" / "+end:[{"state":k[0],"start":k[1],"end":k[2],"rows":v} for k,v in sorted(counts.items(),key=lambda p:canonical(p[0]))] for (start,end),counts in self.payment_periods.items()}
        if self.which in CATALOG_SPECS or self.which in REMAINING_SPECS:
            out["reporting_year_literals"]=dict(self.catalog_years)
            out["named_period_counts"]={start+" / "+start.replace("Start Date","End Date"):[{"state":k[0],"start":k[1],"end":k[2],"rows":v} for k,v in sorted(counts.items(),key=lambda p:canonical(p[0]))] for start,counts in self.catalog_periods.items()}
        return out

def table_read(db):
    return db.execute("SELECT source_ordinal,values_json,phone_present,ccn,state,association FROM observations ORDER BY source_ordinal")

def summarize(which,dbpath,keys,expected,source_sha):
    raw_retained=phone_index(which) is None
    with closing(sqlite3.connect(dbpath.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"SQLite integrity")
        require(db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()==([("field_inventory",),("observations",),("source_original",)] if raw_retained else [("field_inventory",),("observations",)]),"table scope")
        require(db.execute("SELECT ordinal,definition_json FROM field_inventory ORDER BY ordinal").fetchall()==[(x["ordinal"],canonical(x)) for x in inventory(which)],"field inventory parity")
        acc=Reconciliation(which,keys)
        for row in table_read(db):acc.add(row)
        summary=acc.summary(expected,raw_retained)
        if raw_retained:
            raw=db.execute("SELECT content FROM source_original").fetchall()
            require(len(raw)==1 and hashlib.sha256(raw[0][0]).hexdigest()==source_sha,"original source bytes")
            second=Reconciliation(which,keys)
            for row in reader(which,io.StringIO(raw[0][0].decode("utf-8-sig"),newline=""),keys):second.add(row)
            require(second.summary(expected,True)==summary,"original-to-normalized parity")
        return summary

def write_db(which,raw,dbpath,keys,expected,source_sha):
    require(not dbpath.exists() and sha(raw)==source_sha,"source pin")
    acc=Reconciliation(which,keys)
    with closing(sqlite3.connect(dbpath)) as db,raw.open(encoding="utf-8-sig",newline="") as stream:
        db.executescript("CREATE TABLE field_inventory(ordinal INTEGER PRIMARY KEY,definition_json TEXT NOT NULL); CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,values_json TEXT NOT NULL,phone_present INTEGER,ccn TEXT,state TEXT,association TEXT NOT NULL);")
        db.executemany("INSERT INTO field_inventory VALUES(?,?)",[(x["ordinal"],canonical(x)) for x in inventory(which)])
        batch=[]
        for row in reader(which,stream,keys):
            acc.add(row);batch.append(row)
            if len(batch)>=5000:db.executemany("INSERT INTO observations VALUES(?,?,?,?,?,?)",batch);batch=[]
        db.executemany("INSERT INTO observations VALUES(?,?,?,?,?,?)",batch)
        db.execute("CREATE INDEX observations_provider ON observations(state,ccn)")
        if phone_index(which) is None:
            require(raw.stat().st_size<=RAW_LIMIT,"reference/benchmark raw retention size")
            db.execute("CREATE TABLE source_original(content BLOB NOT NULL)")
            db.execute("INSERT INTO source_original VALUES(?)",(raw.read_bytes(),))
        db.commit()
    summary=acc.summary(expected,phone_index(which) is None)
    require(sha(raw)==source_sha and summarize(which,dbpath,keys,expected,source_sha)==summary,"archive source parity")
    return summary

def download(which,root):
    key,ident,fields,expected,grain=scope(which)
    meta=cms.metadata(ident);require(meta["released"]==RELEASE,"publisher edition changed")
    if which in REMAINING_SPECS:require(meta==REMAINING_CONTRACTS[ident]["source_metadata"],"exact qualified distribution identity")
    n=cms.count(ident);require(expected is None or n==expected,"publisher population changed")
    require(0<n<=1_000_000,"publisher row bound")
    path=root/"source.csv";digest=hashlib.sha256();size=0
    with cms.response(meta["url"]) as response,path.open("xb") as out:
        while chunk:=response.read(1024*1024):
            size+=len(chunk);require(size<=cms.MAX_BYTES,"publisher byte bound")
            digest.update(chunk);out.write(chunk)
    require(size>0 and cms.metadata(ident)==meta and cms.count(ident)==n,"publisher edition/count changed during acquisition")
    if which in REMAINING_SPECS:
        with path.open("rb") as f:header=f.readline(65537)
        require(hashlib.sha256(header).hexdigest()==REMAINING_CONTRACTS[ident]["header_sha256"],"exact qualified header bytes")
    return path,{"kind":"cms_hospital_native_source_projection","sha256":digest.hexdigest(),"edition":RELEASE,
                 "dataset_id":ident,"source_metadata":meta,"source_rows":n,"source_columns":len(fields),"source_bytes":size,
                 "grain":grain,"source_use_scope":REUSE,"dictionary":DICTIONARY}

def find_existing(store,which):
    key=scope(which)[0];prefix=storage.PREFIX+"/"+key+"/v1/"
    digests=set();complete=set()
    # Strictly bounded enumeration of this one authorized source-edition key.
    for i,blob in enumerate(store.container.list_blobs(name_starts_with=prefix,include=["metadata"])):
        require(i<32,"unexpected edition inventory size")
        if str((blob.metadata or {}).get("hdi_isfolder","")).lower()=="true":continue
        name=blob.name;storage.safe(name)
        require(name.startswith(prefix),"source edition boundary")
        digest=name[len(prefix):].split("/")[0]
        digests.add(digest)
        if name.endswith("/complete.json"):complete.add(digest)
    require(len(digests)<=1 and digests==complete,"incomplete or ambiguous prior edition")
    return next(iter(complete),None)

def directory_keys(store,national):
    p=national["files"][h.DIRECTORY]
    require(p["sha256"]==h.DIRECTORY_SHA and sha(h.ROOT/h.DIRECTORY)==h.DIRECTORY_SHA,"directory pin")
    a.verify(store,national["receipt"]["payload_prefix"]+"/"+h.DIRECTORY,p)
    data=json.loads((h.ROOT/h.DIRECTORY).read_bytes())
    keys={(v["ccn"],v["state"]) for v in data["records"]}
    require(len(keys)==h.COUNT,"directory key population")
    return keys

def restore(store,national,which,digest,root,keys):
    key,ident,fields,expected,_=scope(which)
    rec=storage.existing(store,key,digest)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pub=rec["publisher"]
    require(pub["dataset_id"]==ident and pub["edition"]==RELEASE and pub["sha256"]==digest
            and pub["source_columns"]==len(fields) and (expected is None or pub["source_rows"]==expected),"archive source pin")
    if which in REMAINING_SPECS:require(pub["source_metadata"]==REMAINING_CONTRACTS[ident]["source_metadata"],"retained exact distribution identity")
    files={f["path"]:f for f in rec["files"]}
    db=root/"restored.sqlite3";audit_path=root/"restored-audit.json"
    for path,name in ((db,"projection.sqlite3"),(audit_path,"audit.json")):
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+name,files[name],path)
    audit=json.loads(audit_path.read_bytes())
    require(audit["publisher"]==pub and audit["summary"]==rec["summary"]==summarize(which,db,keys,pub["source_rows"],digest)
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and rec["public_promotion"] is False,"independent source restoration")
    ext.unchanged(store,national)
    return rec

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset",choices=tuple(SPECS)+tuple(CLINICAL_SPECS)+tuple(OAS_SPECS)+tuple(PAYMENT_SPECS)+tuple(PCH_SPECS)+tuple(SUPPLEMENTAL_SPECS)+tuple(CATALOG_SPECS)+tuple(REMAINING_SPECS),required=True)
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--restore-only",action="store_true")
    args=p.parse_args();stage="preflight"
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(h.ROOT),"fresh external receipt")
        a.run_key(os.environ);os.umask(0o077);store=storage.SourceAzure(os.environ)
        try:
            stage="archive_lookup";national=storage.national_manifest(store)
            store.private()
            keys=directory_keys(store,national) if provider_grain(args.dataset) and args.dataset not in ("oas-asc-facility","catalog-asc-quality-facility") and args.dataset not in VHA and args.dataset!="remaining-cjr-provider" else set()
            digest=find_existing(store,args.dataset);downloads=0
            with tempfile.TemporaryDirectory(prefix="cms-hospital-reference-patient-") as tmp:
                root=Path(tmp)
                if digest is None:
                    require(not args.restore_only,"no archived edition")
                    stage="publisher_acquisition";raw,pub=download(args.dataset,root);downloads=1
                    digest=pub["sha256"];db=root/"projection.sqlite3";stage="full_literal_projection"
                    summary=write_db(args.dataset,raw,db,keys,pub["source_rows"],digest)
                    audit={"publisher":pub,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"summary":summary}
                    stage="immutable_archive";storage.publish(store,scope(args.dataset)[0],pub,db,audit,root,national)
                stage="independent_restore";rec=restore(store,national,args.dataset,digest,root,keys)
            out={"status":"PASS","dataset":args.dataset,"receipt":rec,"publisher_csv_downloads":downloads,
                 "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("CMS_HOSPITAL_REFERENCE_HCAHPS_ARCHIVE",json.dumps({"dataset":args.dataset,"status":"PASS","source_sha256":digest,"rows":rec["summary"]["stored_rows"],"columns":rec["summary"]["source_columns"],"association_states":rec["summary"]["association_states"],"publisher_csv_downloads":downloads},sort_keys=True),flush=True)
        finally:store.close()
    except Exception as error:
        p.exit(1,"CMS hospital source stopped at "+stage+"; "+json.dumps(cms.failure_evidence(error),sort_keys=True)+"; no source row values emitted.\n")

if __name__=="__main__":main()
