"""Private source-native NC acute licensure observations, exact qualified editions only.

Hospital/ASC source licenses and explicitly labelled site fields; not canonical
properties or CCNs. Secondary facility address, contacts, personal names, raw
workbooks, unsupported equipment and unclassified columns are never retained.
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
from openpyxl import load_workbook, Workbook
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts.qualify_nc_licensure_workbooks import SOURCES, download, zip_gate
from scripts.qualify_nc_licensure_field_domains import CONTRACT, norm, domain, PO, inspect

KEY="nc-dhsr-acute-licensure-institutional"
CATALOG="https://info.ncdhhs.gov/DHSR/ahc/listings.html"
ROOT=Path(__file__).resolve().parents[1]
SCHEMA={
    "hospital":{"license":3,"name":7,"site":11,"city":13,"state":14,"postal":15,"provider":22,
                "header_sha256":"25365843db39289ce8ae943254ea1bb1e77fa7b30588d4202d7834cca1acd3cc"},
    "ambulatory_surgical":{"license":4,"name":5,"site":11,"city":12,"state":13,"postal":14,"provider":None,
                "header_sha256":"909f4da68e8c32c603c63e6af900fa23d1a39198160b93f618e4b9a49904c86f"},
}
LICENSE=re.compile(r"(?=.{2,24}$)(?=.*[0-9])[A-Za-z0-9][A-Za-z0-9-]*\Z")
POSTAL=re.compile(r"[0-9]{5}(?:-[0-9]{4})?\Z")
SENSITIVE=re.compile(r"shelter|domestic[\s_-]*violence|battered|carceral|correctional|detention|prison|confidential|protected[\s_-]*location|safe[\s_-]*house",re.I)
OBS_COLS=("source_kind","source_row","license_literal","site_address_literal","site_city_literal","site_state_literal","site_postal_literal","provider_number_literal","provider_number_state")
CAP_COLS=("source_kind","source_row","source_column","reported_label","native_number_text","native_type")
CAPACITY={
    "hospital":{24:"general beds",38:"open heart surgery rooms",39:"c section rooms",41:"ambulatory surgery rooms",42:"shared inpatient ambulatory surgery rooms",43:"endoscopy rooms"},
    "ambulatory_surgical":{22:"endoscopy rooms"},
}
def clean_text(value,limit):
    return isinstance(value,str) and 0<len(value)<=limit and value==value.strip() and not any(ord(c)<32 or ord(c)==127 for c in value)
def sheet_rows(raw,kind,contract,schema,capacity):
    digest,h,first,last,rows,cols,_=contract
    require(hashlib.sha256(raw).hexdigest()==digest,"NC archive edition drift")
    zip_gate(raw)
    b=load_workbook(io.BytesIO(raw),read_only=False,data_only=False,keep_links=False)
    try:
        require(len(b.worksheets)==1,"NC archive worksheet count")
        s=b.worksheets[0]
        require((s.max_row,s.max_column)==(rows,cols),"NC archive worksheet dimensions")
        header=s[h]
        hsha=hashlib.sha256(json.dumps([c.value for c in header],default=str,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()
        require(hsha==schema["header_sha256"],"NC archive exact header drift")
        require(norm(header[schema["site"]-1].value)=="site address","NC archive source site label")
        require(all(norm(header[schema[x]-1].value)=="site "+x for x in ("city","state")) and norm(header[schema["postal"]-1].value) in {"site zip","site zip code"},"NC archive source geographic labels")
        require(schema["provider"] is None or norm(header[schema["provider"]-1].value)=="provider number","NC archive provider label")
        require(all(norm(header[i-1].value)==label for i,label in capacity.items()),"NC archive native capacity labels")
        disposition=Counter(); observations=[]; counts=[]; seen=set()
        for r in range(first,last+1):
            row=s[r]
            def val(k):return row[schema[k]-1].value
            lic,name,site,city,state,postal=[val(k) for k in ("license","name","site","city","state","postal")]
            # The source publishes institution-type licenses. Never retain name or facility/mailing address.
            if not isinstance(lic,str) or not LICENSE.fullmatch(lic) or not clean_text(name,500):
                disposition["excluded_identity_shape"]+=1;continue
            if any(SENSITIVE.search(x) for x in (name,site,city) if isinstance(x,str)):
                disposition["excluded_sensitive_setting"]+=1;continue
            if not all(clean_text(v,n) for v,n in ((site,300),(city,120),(state,2),(postal,10))) or state!="NC" or not POSTAL.fullmatch(postal) or PO.match(site):
                disposition["excluded_site_shape"]+=1;continue
            require(lic not in seen,"NC archive repeated source license");seen.add(lic)
            provider=None
            if schema["provider"] is None:ps="not_in_source"
            else:
                pc=row[schema["provider"]-1];v=pc.value
                if domain(pc)=="text" and re.fullmatch(r"[0-9]{6}",v):provider=v;ps="six_digit_source_literal"
                elif domain(pc) in {"missing","blank_text"}:ps="missing"
                else:ps="unqualified_omitted"
            observations.append((kind,r,lic,site,city,state,postal,provider,ps))
            disposition["retained"]+=1
            for i,label in capacity.items():
                c=row[i-1];v=c.value
                # All selected cells were native integral nonnegative in the exact prior qualification.
                require(c.data_type!="f" and type(v) in (int,float) and float(v).is_integer() and v>=0,"NC archive native capacity domain")
                counts.append((kind,r,i,label,str(v),"integer" if type(v) is int else "float"))
        require(sum(disposition.values())==last-first+1,"NC archive source row reconciliation")
        return observations,counts,dict(disposition)
    finally:b.close()

def summarize(obs,cap,dispositions):
    require(obs and len({(r[0],r[1]) for r in obs})==len(obs),"NC archive row identity")
    require(len({(r[0],r[2]) for r in obs})==len(obs),"NC archive license grain")
    require(set(dispositions)==set(SCHEMA),"NC archive source coverage")
    require(all(set(d)<={"retained","excluded_identity_shape","excluded_sensitive_setting","excluded_site_shape"} for d in dispositions.values()),"NC archive exclusion domain")
    kinds=Counter(r[0] for r in obs)
    for kind,contract in CONTRACT.items():
        require(sum(dispositions[kind].values())==contract[3]-contract[2]+1 and kinds[kind]==dispositions[kind].get("retained",0) and kinds[kind]>0,"NC archive per source reconciliation")
    for kind,r,lic,site,city,state,postal,p,ps in obs:
        require(kind in CONTRACT and CONTRACT[kind][2]<=r<=CONTRACT[kind][3] and LICENSE.fullmatch(lic),"NC archive restored source identity")
        require(clean_text(site,300) and clean_text(city,120) and state=="NC" and POSTAL.fullmatch(postal) and not PO.match(site) and not SENSITIVE.search(site) and not SENSITIVE.search(city),"NC archive restored geographic scope")
        require((ps=="six_digit_source_literal" and kind=="hospital" and isinstance(p,str) and re.fullmatch(r"[0-9]{6}",p)) or (p is None and ps in ({"not_in_source"} if kind=="ambulatory_surgical" else {"missing","unqualified_omitted"})),"NC archive restored provider domain")
    expected={(r[0],r[1],i,label) for r in obs for i,label in CAPACITY[r[0]].items()}
    require(len(cap)==len(expected) and {r[:4] for r in cap}==expected,"NC archive capacity coverage")
    for kind,r,i,label,v,t in cap:
        require(t in {"integer","float"} and re.fullmatch(r"[0-9]+(?:\.0+)?",v) and (t!="integer" or "." not in v),"NC archive capacity representation")
    prov=[r[7] for r in obs if r[7] is not None]
    return {"stored_rows":len(obs),"source_record_rows":sum(sum(d.values()) for d in dispositions.values()),
            "source_row_dispositions":dispositions,"stored_rows_by_source":dict(kinds),
            "provider_number_states":dict(Counter(r[8] for r in obs)),"distinct_six_digit_provider_literals":len(set(prov)),
            "capacity_field_observations":len(cap),"capacity_field_counts":dict(Counter(r[0]+":"+r[3] for r in cap)),
            "retained_observation_columns":list(OBS_COLS),"retained_capacity_columns":list(CAP_COLS),
            "site_label":"site address","facility_address_retained":False,"raw_source_retained":False,
            "contact_or_person_fields_retained":0,"facility_name_retained":False,
            "confirmed_site_or_parcel_links":0,"provider_ccn_equivalence":False,"fid_equivalence":False,
            "capacity_unit_qualification":False,"public_promotion":False,
            "scope":"Source-native institutional license and explicitly labelled site-address observations; distinct source row grain. Provider number remains source literal; capacity values are reported native fields without installation, operating status or unit equivalence claims. No canonical property or owner links."}

def project(obs,cap,dispositions,path):
    result=summarize(obs,cap,dispositions)
    require(not path.exists(),"NC archive projection exists")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE observations(source_kind TEXT,source_row INTEGER,license_literal TEXT,site_address_literal TEXT,site_city_literal TEXT,site_state_literal TEXT,site_postal_literal TEXT,provider_number_literal TEXT,provider_number_state TEXT,PRIMARY KEY(source_kind,source_row),UNIQUE(source_kind,license_literal))")
        db.execute("CREATE TABLE native_capacity(source_kind TEXT,source_row INTEGER,source_column INTEGER,reported_label TEXT,native_number_text TEXT,native_type TEXT,PRIMARY KEY(source_kind,source_row,source_column))")
        db.executemany("INSERT INTO observations VALUES("+",".join("?" for _ in OBS_COLS)+")",obs)
        db.executemany("INSERT INTO native_capacity VALUES("+",".join("?" for _ in CAP_COLS)+")",cap)
        db.commit();check_integrity(db)
    return result

def restore_projection(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations","native_capacity"},"NC archive restored tables")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(observations)"))==OBS_COLS and tuple(r[1] for r in db.execute("PRAGMA table_info(native_capacity)"))==CAP_COLS,"NC archive restored schema")
        obs=db.execute("SELECT * FROM observations ORDER BY source_kind,source_row").fetchall()
        cap=db.execute("SELECT * FROM native_capacity ORDER BY source_kind,source_row,source_column").fetchall()
        require(summarize(obs,cap,summary["source_row_dispositions"])==summary,"NC archive restored summary")
    return len(obs),len(cap)

def identity():
    return {"projector_version":1,"sources":[{"kind":k,"url":SOURCES[k],"sha256":CONTRACT[k][0],"header_sha256":SCHEMA[k]["header_sha256"]} for k in sorted(SOURCES)]}

def acquire(root):
    proof=json.loads((ROOT/"research/nc_licensure_field_domain_evidence_20261201.json").read_text())["result"]
    obs=[];cap=[];dispositions={};source_info=[]
    for kind,url in SOURCES.items():
        raw,validators=download(url)
        require(inspect(raw,CONTRACT[kind])==proof["sources"][kind],"NC archive prior actual field proof drift")
        rows,fields,states=sheet_rows(raw,kind,CONTRACT[kind],SCHEMA[kind],CAPACITY[kind])
        obs+=rows;cap+=fields;dispositions[kind]=states
        source_info.append({"kind":kind,"url":url,"sha256":CONTRACT[kind][0],"bytes":len(raw),"validators":validators})
        del raw
    meta={"kind":"nc_dhsr_acute_licensure_exact_edition_pair","sha256":hashlib.sha256(archive.encode(identity())).hexdigest(),"identity":identity(),
          "sources":source_info,"catalog":CATALOG,"retrieved_at":datetime.now(timezone.utc).isoformat(),
          "reuse_review":"pending","publisher_use":"official institutional listing for spreadsheet/database use; private restricted projection only"}
    db=root/"projection.sqlite3"
    summary=project(obs,cap,dispositions,db)
    restore_projection(db,summary)
    return meta,db,summary

def run(store,national,root):
    digest=hashlib.sha256(archive.encode(identity())).hexdigest()
    rec=storage.existing(store,KEY,digest)
    reused=rec is not None
    if rec is None:
        meta,db,summary=acquire(root)
        rec=storage.publish(store,KEY,meta,db,{"publisher":meta,"summary":summary,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"reuse_review":"pending","public_promotion":False},root,national)
    else:require(rec["publisher"]["identity"]==identity(),"NC archive existing identity")
    recovered=root/"restored";recovered.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,recovered/f["path"])
    audit=json.loads((recovered/"audit.json").read_text());db=recovered/"projection.sqlite3"
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(db),"NC archive restored receipt")
    n,c=restore_projection(db,rec["summary"]);ext.unchanged(store,national)
    return {"receipt":rec,"existing_release_reused":reused,"publisher_workbooks_acquired":0 if reused else 2,
            "independent_restore":{"status":"PASS","checksum_files":2,"sqlite_integrity":"passed","restored_observations":n,"restored_capacity_fields":c,"public_promotion":False}}

def main():
    p=argparse.ArgumentParser();g=p.add_mutually_exclusive_group(required=True);g.add_argument("--qualify",action="store_true");g.add_argument("--receipt",type=Path);a=p.parse_args()
    if a.qualify:
        with tempfile.TemporaryDirectory(prefix="nc-licensure-local-") as d:
            meta,db,summary=acquire(Path(d))
            print("FACILITYSIGNAL_NC_LICENSURE_PRIVATE_QUALIFICATION",json.dumps({"publisher":meta,"summary":summary,"local_restore":"PASS","azure_writes":0,"retained_artifact":False},sort_keys=True),flush=True)
        return
    require(not a.receipt.exists(),"NC archive receipt exists");archive.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="nc-licensure-private-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_NC_LICENSURE_PRIVATE_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    finally:store.close()
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("FACILITYSIGNAL_NC_LICENSURE_PRIVATE_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if isinstance(e,ValueError) and str(e).startswith(("NC archive ","NC workbook ","NC field diagnostic ")) else "",flush=True)
        raise SystemExit(1) from None
