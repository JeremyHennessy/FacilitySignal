"""FS-019: USGS hospital/medical-center source features with exact provider candidates.

No coordinates requested, raw name/address retention, inferred campus/building
identity, protected-location records or publication. The source represents
mapped inpatient buildings or complexes, not a complete hospital inventory.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, HTTPRedirectHandler, build_opener

from build_combined import require, sha, readonly, check_integrity
from scripts import archive_epa_frs_institutional as frs

KEY = "usgs-hospital-structure-candidates"
URL = "https://cartowfs.nationalmap.gov/arcgis/rest/services/structures/FeatureServer/0"
DOC = "https://www.usgs.gov/ngp-standards-and-specifications/cartographic-specifications-structures"
CODE = 80012
WHERE = "fcode=80012"
FIELDS = ("objectid", "fcode", "name", "address", "addressbuildingname", "city", "state", "zipcode",
          "pointlocationtype", "admintype")
DATASETS = {"hospital", "long-term-hospital", "rehabilitation"}
BATCH = 150
MAX_ROWS = 30000
MAX_BYTES = 3_000_000

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def get(path, params):
    require(path in ("", "/query"), "USGS endpoint")
    url = URL + path + "?" + urlencode(params)
    req = Request(url, headers={"Accept":"application/json","User-Agent":"FacilitySignal public data qualification"})
    with build_opener(NoRedirect()).open(req, timeout=60) as response:
        require(response.status == 200 and response.geturl() == url, "USGS response identity")
        raw = response.read(MAX_BYTES+1)
        require(0 < len(raw) <= MAX_BYTES, "USGS response bound")
    doc = json.loads(raw)
    require(isinstance(doc, dict) and "error" not in doc, "USGS query error")
    return doc

def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",",":"), ensure_ascii=True, allow_nan=False).encode()

def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()

def schema(doc):
    require(doc.get("id") == 0 and doc.get("name") == "USGS TNM Structures" and
            doc.get("geometryType") == "esriGeometryPoint", "USGS layer identity")
    fields = doc.get("fields")
    require(isinstance(fields,list) and 0<len(fields)<=100, "USGS fields bound")
    domain = {f["name"]:f for f in fields}
    require(len(domain)==len(fields) and set(FIELDS)<=set(domain), "USGS required field contract")
    expected = {"objectid":"esriFieldTypeOID","fcode":"esriFieldTypeInteger",
                "pointlocationtype":"esriFieldTypeInteger","admintype":"esriFieldTypeInteger",
                **dict.fromkeys(FIELDS[2:8],"esriFieldTypeString")}
    require(all(domain[k].get("type")==v for k,v in expected.items()),"USGS field types")
    require(doc.get("maxRecordCount",0)>=BATCH,"USGS page cap")
    return {"name":doc["name"],"layer":0,"geometry_type":doc["geometryType"],
            "selected_field_contract":{k:domain[k]["type"] for k in FIELDS},
            "copyright":doc.get("copyrightText"),"last_edit_date":doc.get("editingInfo",{}).get("lastEditDate"),
            "schema_sha256":digest([(f["name"],f["type"]) for f in fields])}

def membership(fetch):
    count = fetch("/query",{"f":"json","where":WHERE,"returnCountOnly":"true","returnGeometry":"false"})
    require(set(count)=={"count"} and type(count["count"]) is int and 0<count["count"]<=MAX_ROWS,
            "USGS count domain")
    ids = fetch("/query",{"f":"json","where":WHERE,"returnIdsOnly":"true","returnGeometry":"false"})
    values=ids.get("objectIds")
    require(isinstance(values,list) and all(type(x) is int and x>0 for x in values)
            and len(values)==len(set(values))==count["count"] and not ids.get("exceededTransferLimit"),
            "USGS ID membership")
    return sorted(values)

def read_page(fetch, ids):
    data=fetch("/query",{"f":"json","where":WHERE,"objectIds":",".join(map(str,ids)),
                          "outFields":",".join(FIELDS),"returnGeometry":"false"})
    require(not data.get("exceededTransferLimit") and isinstance(data.get("features"),list),
            "USGS incomplete page")
    rows=[]
    for feature in data["features"]:
        require(isinstance(feature,dict) and not feature.get("geometry") and isinstance(feature.get("attributes"),dict),
                "USGS geometry or feature shape")
        a=feature["attributes"]
        require(set(a)==set(FIELDS) and type(a["objectid"]) is int and a["fcode"]==CODE,
                "USGS feature field or code drift")
        for k in FIELDS[2:8]:
            require(a[k] is None or (isinstance(a[k],str) and len(a[k])<=300),"USGS text field domain")
        for k in FIELDS[8:]:
            require(a[k] is None or (type(a[k]) is int and 0<=a[k]<=1000),"USGS source code domain")
        rows.append(a)
    require(sorted(a["objectid"] for a in rows)==ids,"USGS exact page membership")
    return sorted(rows,key=lambda a:a["objectid"])

def select(a,index):
    # Exact source text; do not drop a separate building name, infer aliases,
    # infer a site from an entrance, or join on ZIP/name alone.
    if a["addressbuildingname"] and a["addressbuildingname"].strip():
        return (), "separate_building_name_unresolved"
    key=frs.identity(*(a[k] for k in ("name","address","city","state","zipcode")))
    if key is None:
        return (), "ineligible_or_incomplete_identity"
    matches=tuple(sorted(set(p for p in index.get(key,()) if p[0] in DATASETS)))
    return (matches,"candidate") if matches else ((),"no_exact_institutional_candidate")

def acquire(index, fetch=get):
    before=schema(fetch("",{"f":"json"}))
    ids=membership(fetch)
    h=hashlib.sha256()
    rows=[]; pairs=[]; counts=Counter(); states=Counter(); point_codes=Counter()
    for i in range(0,len(ids),BATCH):
        for a in read_page(fetch,ids[i:i+BATCH]):
            h.update(encode(a)+b"\n")
            st=(a["state"] or "").strip().upper()
            states[st if st in frs.STATES else "missing_or_unrecognized"]+=1
            point_codes[str(a["pointlocationtype"]) if a["pointlocationtype"] is not None else "missing"]+=1
            hits, disposition=select(a,index); counts[disposition]+=1
            if hits:
                rows.append((a["objectid"],st,a["pointlocationtype"],a["admintype"]))
                pairs.extend((a["objectid"],*key) for key in hits)
    require(membership(fetch)==ids and schema(fetch("",{"f":"json"}))==before,"USGS source changed during read")
    require(sum(counts.values())==sum(states.values())==sum(point_codes.values())==len(ids)
            and counts["candidate"]==len(rows),"USGS source reconciliation")
    meta={"url":URL,"schema":before,"query":WHERE,"selected_fields":list(FIELDS),
          "source_feature_count":len(ids),"object_id_membership_sha256":digest(ids),
          "selected_attributes_sha256":h.hexdigest(),"geometry_requested":False}
    profile={"source_feature_count":len(ids),"source_dispositions":dict(counts),
             "state_counts":dict(states),"point_location_code_counts":dict(point_codes)}
    return rows,pairs,meta,profile

def summarize(rows,pairs):
    states={r[0]:r[1] for r in rows}
    require(len(states)==len(rows)>0 and all(type(r[0]) is int and r[0]>0 and r[1] in frs.STATES
            and all(v is None or type(v) is int and 0<=v<=1000 for v in r[2:]) for r in rows),
            "USGS retained feature domain")
    require(len(pairs)==len(set(pairs)) and {r[0] for r in pairs}==set(states) and
            all(d in DATASETS and st==states[i] and re.fullmatch(r"[A-Za-z0-9]{6}",c) for i,d,st,c in pairs),
            "USGS provider candidate domain")
    by_id=Counter(r[0] for r in pairs); by_provider=Counter(r[1:] for r in pairs)
    return {"stored_rows":len(rows),"candidate_pair_rows":len(pairs),
            "distinct_candidate_provider_keys":len(by_provider),
            "ambiguous_source_features":sum(n>1 for n in by_id.values()),
            "source_features_per_provider_histogram":dict(Counter(by_provider.values())),
            "point_location_code_counts_retained":dict(Counter(str(r[2]) if r[2] is not None else "missing" for r in rows)),
            "confirmed_property_links":0,"confirmed_building_links":0,"confirmed_campus_links":0,
            "raw_names_addresses_coordinates_retained":0,"public_promotion":False,
            "scope":"USGS mapped inpatient building/complex feature observations, not a unique building count. ObjectID scoped to this response edition; exact institutional text matches are unconfirmed candidates. Codes are source literals, not current ownership or coordinate precision. No geometry requested."}

def project(rows,pairs,path):
    summary=summarize(rows,pairs)
    require(not path.exists(),"USGS projection exists")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE structures(objectid INTEGER PRIMARY KEY,reported_state TEXT NOT NULL,point_location_type INTEGER,admin_type INTEGER)")
        db.execute("CREATE TABLE provider_candidates(objectid INTEGER,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(objectid,dataset,provider_state,ccn))")
        db.executemany("INSERT INTO structures VALUES(?,?,?,?)",rows)
        db.executemany("INSERT INTO provider_candidates VALUES(?,?,?,?)",pairs)
        db.commit();check_integrity(db)
    return summary

def recover(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}==
                {"structures","provider_candidates"},"USGS restore tables")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(structures)"))==
                ("objectid","reported_state","point_location_type","admin_type"),"USGS restore fields")
        rows=db.execute("SELECT * FROM structures ORDER BY objectid").fetchall()
        pairs=db.execute("SELECT * FROM provider_candidates ORDER BY 1,2,3,4").fetchall()
        actual=summarize(rows,pairs)
        require(json.loads(encode(actual))=={k:summary[k] for k in actual},"USGS recovered summary")
    return len(rows),len(pairs)

def run(store,national,root):
    from scripts import azure_source_archive as storage,azure_verified_extension as ext
    index,pins,_=frs.load_directory()
    rows,pairs,meta,profile=acquire(index)
    identity={"source":meta,"directory_pins":pins,"projector_version":1,"documentation":DOC}
    publisher={"kind":"usgs_hospital_structure_candidate_projection","identity":identity,
               "sha256":digest(identity),"retrieved_at":datetime.now(timezone.utc).isoformat()}
    path=root/"projection.sqlite3"
    summary=json.loads(encode({**project(rows,pairs,path),**profile}))
    rec=storage.existing(store,KEY,publisher["sha256"])
    if rec:
        require(rec["summary"]==summary and rec["publisher"]["identity"]==identity,"USGS archive receipt drift")
    else:
        audit={"publisher":publisher,"summary":summary,"projection_sha256":sha(path),
               "projection_bytes":path.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,publisher,path,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"]
            and audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"USGS recovered receipt")
    n,m=recover(restored/"projection.sqlite3",summary)
    ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_rows":n,
            "restored_candidate_pairs":m,"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    import azure_national_archive as a
    from scripts import azure_source_archive as storage,azure_verified_extension as ext
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    require(not args.receipt.exists(),"USGS receipt exists")
    a.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="usgs-structures-") as tmp:
            result=run(store,national,Path(tmp))
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("FACILITYSIGNAL_USGS_STRUCTURES_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as exc:
        print("FACILITYSIGNAL_USGS_STRUCTURES_FAILED",json.dumps({"type":type(exc).__name__,
             "http_status":getattr(exc,"code",None),
             "detail":str(exc) if type(exc) is ValueError and str(exc).startswith("USGS ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
