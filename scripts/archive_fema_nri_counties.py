"""FS-084: full county-level FEMA NRI selected-attribute acquisition.

County context only. Never attach a county score to a property or infer
individual building loss, insurability, eligibility or price.
"""
import argparse
import hashlib
import json
import math
import os
import re
import sqlite3
import tempfile
import urllib.parse
import urllib.request
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext

KEY = "fema-nri-county-context"
LAYER = "https://services.arcgis.com/XG15cJAlne2vxtgt/arcgis/rest/services/National_Risk_Index_Counties/FeatureServer/0"
CATALOG = "https://catalog.data.gov/dataset/national-risk-index-nri-data"
METADATA = "https://www.arcgis.com/sharing/rest/content/items/39485e8035d446a5bff03259508ae355/info/metadata/metadata.xml?format=default&output=html"
HAZARDS = "AVLN CFLD CWAV DRGT ERQK HAIL HWAV HRCN ISTM LNDS LTNG IFLD SWND TRND TSUN VLCN WFIR WNTW".split()
TEXT = ["NRI_ID","STATE","STATEABBRV","STATEFIPS","COUNTY","COUNTYTYPE","COUNTYFIPS","STCOFIPS","NRI_VER",
        "RISK_RATNG","EAL_RATNG"] + [f"{h}_RISKR" for h in HAZARDS]
# The publisher drought category has agriculture EAL, not building EAL.
NUM = ["RISK_SCORE","EAL_SCORE","EAL_VALB"] + [f"{h}_RISKS" for h in HAZARDS] + [f"{h}_EALB" for h in HAZARDS if h!="DRGT"]
FIELDS = ["OBJECTID", *TEXT, *NUM]
MAX_ROWS = 5000
MAX_BYTES = 5_000_000
CHUNK = 350
RATINGS = {"Very High","Relatively High","Relatively Moderate","Relatively Low","Very Low"}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("unexpected NRI redirect")

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=True, allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def get(params=None):
    endpoint = LAYER if params is None else LAYER + "/query"
    url = endpoint + "?" + urllib.parse.urlencode({"f":"json", **(params or {})})
    req = urllib.request.Request(url, headers={"User-Agent":"FacilitySignal institutional data research/1.0",
                                               "Accept":"application/json","Accept-Encoding":"identity"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=60) as res:
        require(res.geturl()==url and res.status==200 and res.headers.get("Content-Encoding","identity").lower()=="identity",
                "NRI transport scope")
        raw = res.read(MAX_BYTES+1)
    require(0 < len(raw) <= MAX_BYTES,"NRI response bound")
    result = json.loads(raw, parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite NRI JSON")))
    require(isinstance(result,dict) and "error" not in result,"NRI API error")
    return result, hashlib.sha256(raw).hexdigest()

def schema_differences(data):
    fields={x["name"]:x for x in data["fields"]}
    out=[]
    for name in FIELDS:
        expected="esriFieldTypeOID" if name=="OBJECTID" else "esriFieldTypeString" if name in TEXT else "esriFieldTypeDouble"
        actual=fields.get(name,{}).get("type")
        if actual!=expected:
            out.append({"field":name,"expected":expected,
                        "actual":actual if isinstance(actual,str) and re.fullmatch(r"esriFieldType[A-Za-z0-9]+",actual) else "missing_or_unrecognized"})
    return out

def metadata_contract(data):
    require(data.get("name")=="NRI_Counties_Prod" and data.get("objectIdField")=="OBJECTID" and
            data.get("geometryType")=="esriGeometryPolygon" and data.get("maxRecordCount",0)>=CHUNK,
            "NRI layer identity")
    fields={x["name"]:x for x in data["fields"]}
    require(not schema_differences(data),"NRI schema drift")
    editing=data.get("editingInfo",{})
    require(type(editing.get("lastEditDate")) is int and editing["lastEditDate"]>0,"NRI version metadata")
    return {"name":data["name"],"object_id":data["objectIdField"],"editing_info":editing,
            "fields":[{k:fields[n].get(k) for k in ("name","type","alias","nullable")} for n in FIELDS]}

def membership():
    count,csha=get({"where":"1=1","returnCountOnly":"true"})
    ids,isha=get({"where":"1=1","returnIdsOnly":"true"})
    values=ids.get("objectIds")
    require(type(count.get("count")) is int and 0<count["count"]<=MAX_ROWS and
            ids.get("objectIdFieldName")=="OBJECTID" and isinstance(values,list) and
            len(values)==count["count"] and all(type(x) is int and x>0 for x in values) and
            len(set(values))==len(values),"NRI independent membership")
    return sorted(values),[csha,isha]

def validate_row(row):
    require(isinstance(row,dict) and set(row)==set(FIELDS),"NRI attribute scope")
    require(type(row["OBJECTID"]) is int and row["OBJECTID"]>0,"NRI object key")
    for name in TEXT:
        value=row[name]
        require(value is None or (isinstance(value,str) and len(value)<=255 and
                not any(ord(c)<32 for c in value)),"NRI literal type")
    for name in NUM:
        value=row[name]
        require(value is None or (type(value) in (int,float) and math.isfinite(value)),"NRI numeric type")
    fips=row["STCOFIPS"]
    require(isinstance(fips,str) and bool(re.fullmatch(r"[0-9]{5}",fips)) and
            row["STATEFIPS"]==fips[:2] and row["COUNTYFIPS"]==fips[2:],"NRI FIPS reconciliation")
    require(all(isinstance(row[k],str) and row[k].strip() for k in
                ("NRI_ID","STATE","STATEABBRV","COUNTY","NRI_VER")),"NRI identity missing")
    return row

def collect():
    raw,meta_sha=get();before=metadata_contract(raw)
    ids,hashes=membership()
    rows=[]
    page_hashes=[]
    for start in range(0,len(ids),CHUNK):
        group=ids[start:start+CHUNK]
        payload,h=get({"objectIds":",".join(map(str,group)),"outFields":",".join(FIELDS),"returnGeometry":"false"})
        require(payload.get("exceededTransferLimit") is not True and isinstance(payload.get("features"),list),
                "NRI page incomplete")
        values=[]
        for f in payload["features"]:
            require(set(f)=={"attributes"},"NRI unexpected geometry or feature fields")
            values.append(validate_row(f["attributes"]))
        require(sorted(x["OBJECTID"] for x in values)==group,"NRI page membership")
        rows.extend(values);page_hashes.append(h)
    after_ids,after_hashes=membership()
    after,after_meta_sha=get()
    require(after_ids==ids and metadata_contract(after)==before,"NRI changed during acquisition")
    rows.sort(key=lambda x:x["OBJECTID"])
    require([x["OBJECTID"] for x in rows]==ids,"NRI full object membership")
    identity={"layer":LAYER,"schema_sha256":digest(before),"attributes_sha256":digest(rows),
              "object_membership_sha256":digest(ids),"projector_version":1}
    source={"kind":"fema_nri_county_selected_attributes","sha256":digest(identity),"identity":identity,
            "catalog":CATALOG,"publisher_metadata":METADATA,"selected_fields":before["fields"],
            "edition_editing_info":before["editing_info"],"independent_count":len(ids),
            "response_sha256s":{"metadata_before":meta_sha,"metadata_after":after_meta_sha,
                                "membership_before":hashes,"membership_after":after_hashes,"pages":page_hashes},
            "retrieved_at":datetime.now(timezone.utc).isoformat()}
    return rows,source

def summarize(rows):
    for row in rows:validate_row(row)
    require(0<len(rows)<=MAX_ROWS and len({r["OBJECTID"] for r in rows})==len(rows) and
            len({r["STCOFIPS"] for r in rows})==len(rows) and len({r["NRI_ID"] for r in rows})==len(rows),
            "NRI unique county keys")
    versions=sorted({r["NRI_VER"] for r in rows})
    require(len(versions)==1,"NRI mixed editions")
    def score_state(v):
        return "missing" if v is None else "bounded_0_100" if 0<=v<=100 else "out_of_range_literal"
    def rating_state(v):
        return "missing" if v is None or v=="" else "standard_rating" if v in RATINGS else "other_literal_review"
    def loss_state(v):
        return "missing" if v is None else "nonnegative" if v>=0 else "negative_literal_review"
    summaries={}
    for h,score,rating,loss in [("composite","RISK_SCORE","RISK_RATNG","EAL_VALB")]+[
            (h,h+"_RISKS",h+"_RISKR",None if h=="DRGT" else h+"_EALB") for h in HAZARDS]:
        summaries[h]={"score_states":dict(Counter(score_state(r[score]) for r in rows)),
                      "rating_states":dict(Counter(rating_state(r[rating]) for r in rows)),
                      "building_loss_field_present":loss is not None,
                      "building_loss_states":dict(Counter(loss_state(r[loss]) for r in rows)) if loss is not None else {"not_provided_by_source":len(rows)}}
    return {"stored_rows":len(rows),"input_rows":len(rows),"county_fips_count":len(rows),
            "reported_state_counts":dict(Counter(r["STATEABBRV"] for r in rows)),
            "reported_version_literals":versions,"hazards":len(HAZARDS),"selected_field_count":len(FIELDS),
            "field_domain_screen":summaries,"attributes_sha256":digest(sorted(rows,key=lambda x:x["OBJECTID"])),
            "geometry_retained":False,"facility_links":0,"public_promotion":False,
            "scope":"County-level publisher-selected attributes, not facilities, parcel-level flood zones, actual losses, underwriting decisions or individualized property risk. Nulls and nonstandard literals preserved, not converted to zero."}

def project(rows,out):
    require(not out.exists(),"NRI projection exists")
    summary=summarize(rows)
    with closing(sqlite3.connect(out)) as db:
        db.execute("CREATE TABLE counties (object_id INTEGER PRIMARY KEY, fips TEXT UNIQUE NOT NULL, state TEXT NOT NULL, attributes_json TEXT NOT NULL)")
        db.executemany("INSERT INTO counties VALUES (?,?,?,?)",
                       [(r["OBJECTID"],r["STCOFIPS"],r["STATEABBRV"],canonical(r).decode()) for r in rows])
        db.execute("CREATE INDEX counties_state ON counties(state)")
        db.commit();check_integrity(db)
    return summary

def verify_projection(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require([r[1] for r in db.execute("PRAGMA table_info(counties)")]==
                ["object_id","fips","state","attributes_json"],"NRI restored schema")
        records=[]
        for oid,fips,state,raw in db.execute("SELECT object_id,fips,state,attributes_json FROM counties ORDER BY object_id"):
            row=json.loads(raw)
            require((oid,fips,state)==(row["OBJECTID"],row["STCOFIPS"],row["STATEABBRV"]),"NRI restored key mismatch")
            records.append(row)
        require(summarize(records)==summary,"NRI restored projection mismatch")
    return len(records)

def run(store,national,root):
    rows,source=collect()
    out=root/"projection.sqlite3";summary=project(rows,out)
    require(summary["stored_rows"]==source["independent_count"] and
            summary["attributes_sha256"]==source["identity"]["attributes_sha256"],"NRI source projection parity")
    rec=storage.existing(store,KEY,source["sha256"])
    if rec:
        require(rec["summary"]==summary and rec["publisher"]["identity"]==source["identity"],"NRI existing receipt mismatch")
    else:
        audit={"publisher":source,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,
               "reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    recovered=root/"recovered";recovered.mkdir(mode=0o700)
    for item in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,recovered/item["path"])
    audit=json.loads((recovered/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and
            audit["projection_sha256"]==sha(recovered/"projection.sqlite3"),"NRI restored receipt")
    n=verify_projection(recovered/"projection.sqlite3",summary)
    ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_counties":n,
             "checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def query_diagnostic():
    """Bounded public request checks; never log returned county records."""
    raw,_=get();metadata_contract(raw)
    def attempt(stage, params):
        try:
            payload,h=get(params)
            print("NRI_QUERY_DIAGNOSTIC",json.dumps({"stage":stage,"status":"PASS","sha256":h,
                  "count":payload.get("count"),"ids":len(payload.get("objectIds",[])),
                  "features":len(payload.get("features",[]))},sort_keys=True),flush=True)
            return payload
        except Exception as e:
            print("NRI_QUERY_DIAGNOSTIC",json.dumps({"stage":stage,"status":"FAIL",
                  "type":type(e).__name__,"http_status":getattr(e,"code",None)},sort_keys=True),flush=True)
            raise
    count=attempt("count",{"where":"1=1","returnCountOnly":"true"})
    ids=attempt("ids",{"where":"1=1","returnIdsOnly":"true"})
    values=sorted(ids["objectIds"])
    require(len(values)==count["count"] and 0<len(values)<=MAX_ROWS,"NRI diagnostic membership")
    for n in (1,CHUNK):
        group=values[:n]
        payload=attempt("page_"+str(n),{"objectIds":",".join(map(str,group)),
                      "outFields":",".join(FIELDS),"returnGeometry":"false"})
        require(len(payload["features"])==len(group),"NRI diagnostic page count")
        for row in payload["features"]:
            validate_row(row["attributes"])

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path);p.add_argument("--schema-only",action="store_true");p.add_argument("--query-diagnostic",action="store_true");a=p.parse_args()
    if a.query_diagnostic:
        query_diagnostic();return
    if a.schema_only:
        meta,raw_sha=get()
        diffs=schema_differences(meta)
        # Only preapproved field names and constrained type tokens are emitted.
        print("NRI_SCHEMA_DIAGNOSTIC",json.dumps({"metadata_response_sha256":raw_sha,"differences":diffs},sort_keys=True),flush=True)
        require(not diffs,"NRI schema drift")
        metadata_contract(meta)
        return
    require(a.receipt is not None and not a.receipt.exists(),"NRI receipt exists")
    archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="fema-nri-county-") as d:
            result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_NRI_COUNTY_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        # No arbitrary remote payloads or credentials in logs.
        print("FACILITYSIGNAL_NRI_COUNTY_FAILED",json.dumps({"type":type(e).__name__,
              "http_status":getattr(e,"code",None),"stage":str(e) if isinstance(e,ValueError) and str(e).startswith("NRI ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":
    main()
