"""FS-179: bounded public FRS ACRES membership joined locally to a pinned FRS projection.
Only registry IDs and counts of explicitly public Y source features are retained.
No private IDs sent to publisher; no location, program ID, person, or risk claim.
"""
import argparse, hashlib, json, os, re, sqlite3, tempfile, urllib.error, urllib.parse, urllib.request
from collections import Counter
from contextlib import closing
from pathlib import Path
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import audit_azure_archive_inventory as inv, archive_epa_frs_institutional as frs

BASE="https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_ACRES/FeatureServer"
ITEM="becec3456e414008ab77b26b640331a8"
PARENT="4032a0df5e24104f17c753cea1deaadd3088c6de93b92de669712551544e780e"
KEY="epa-acres-frs-registry-membership"
WHERE="PUBLIC_IND = 'Y'"
FIELDS=("OBJECTID","REGISTRY_ID","PGM_SYS_ACRNM","PUBLIC_IND")
MAX=100000
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("ACRES redirect forbidden")
def get(path,params):
    url=BASE+path+"?"+urllib.parse.urlencode(params)
    stage=("root_metadata" if path=="" else "layer_metadata" if path=="/0" else
           "count" if params.get("returnCountOnly")=="true" else "object_ids" if params.get("returnIdsOnly")=="true"
           else "object_id_page" if "objectIds" in params else "sample")
    try:
        with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url,headers={"Accept":"application/json","User-Agent":"FacilitySignal bounded public FRS membership research"}),timeout=30) as response:
            require(response.status==200 and response.geturl()==url,"ACRES transport")
            raw=response.read(4*1024*1024+1)
    except urllib.error.HTTPError as exc:
        print("FACILITYSIGNAL_ACRES_HTTP_FAILURE",json.dumps({"stage":stage,"http_status":exc.code,"encoded_url_bytes":len(url.encode()),"batch_size":len(params["objectIds"].split(",")) if "objectIds" in params else 0}),flush=True)
        raise
    require(0<len(raw)<=4*1024*1024,"ACRES response bound")
    obj=json.loads(raw)
    require(isinstance(obj,dict),"ACRES publisher response type")
    if "error" in obj:
        code=obj["error"].get("code") if isinstance(obj["error"],dict) else None
        print("FACILITYSIGNAL_ACRES_API_FAILURE",json.dumps({"stage":stage,"publisher_error_code":code if type(code) is int else None}),flush=True)
        raise ValueError("ACRES publisher response error")
    return obj
def metadata(getter):
    r=getter("",{"f":"json"}); m=getter("/0",{"f":"json"})
    require(r.get("serviceItemId")==ITEM and r.get("tables")==[] and len(r.get("layers",[]))==1 and r["layers"][0].get("id")==0,"ACRES service identity")
    require(m.get("id")==0 and m.get("name")=="FRS_INTERESTS_ACRES" and m.get("objectIdField")=="OBJECTID","ACRES layer identity")
    expected={"OBJECTID":"esriFieldTypeOID","REGISTRY_ID":"esriFieldTypeString","PGM_SYS_ACRNM":"esriFieldTypeString","PUBLIC_IND":"esriFieldTypeString"}
    fields=m.get("fields",[]); names=[f.get("name") for f in fields]
    require(len(names)==len(set(names)) and all(any(f.get("name")==k and f.get("type")==v for f in fields) for k,v in expected.items()),"ACRES schema drift")
    edit=m.get("editingInfo",{})
    require(type(edit.get("lastEditDate")) is int and type(edit.get("dataLastEditDate")) is int,"ACRES edition validators absent")
    size=m.get("maxRecordCount")
    require(type(size) is int and size>0,"ACRES page bound")
    return {"fields":fields,"editing_info":edit,"page_size":min(size,250),"service_item":ITEM}
def membership(getter):
    p={"where":WHERE,"returnGeometry":"false","f":"json"}
    c=getter("/0/query",{**p,"returnCountOnly":"true"})
    n=c.get("count")
    require(type(n) is int and 0<=n<=MAX and "features" not in c and not c.get("exceededTransferLimit"),"ACRES count bound")
    obj=getter("/0/query",{**p,"returnIdsOnly":"true"})
    ids=obj.get("objectIds")
    require(obj.get("objectIdFieldName")=="OBJECTID" and isinstance(ids,list) and len(ids)==n and all(type(i) is int and i>0 for i in ids) and len(set(ids))==n and "features" not in obj and not obj.get("exceededTransferLimit"),"ACRES ID membership")
    return sorted(ids)
def scan(getter,eligible):
    before=metadata(getter); ids=membership(getter); counts=Counter(); dispositions=Counter(); h=hashlib.sha256()
    for i in range(0,len(ids),before["page_size"]):
        batch=ids[i:i+before["page_size"]]
        try:
            obj=getter("/0/query",{"where":WHERE,"objectIds":",".join(map(str,batch)),"outFields":",".join(FIELDS),"returnGeometry":"false","f":"json"})
        except urllib.error.HTTPError as exc:
            print("FACILITYSIGNAL_ACRES_PAGE_FAILURE",json.dumps({"completed_features":i,"batch_size":len(batch),"http_status":exc.code}),flush=True)
            raise
        rows=obj.get("features")
        require(isinstance(rows,list) and len(rows)==len(batch) and not obj.get("exceededTransferLimit"),"ACRES incomplete page")
        seen={}
        for feature in rows:
            require(set(feature)=={"attributes"} and isinstance(feature["attributes"],dict),"ACRES unexpected feature scope")
            a=feature["attributes"]
            require(set(a)==set(FIELDS) and type(a["OBJECTID"]) is int and a["OBJECTID"] not in seen and a["PUBLIC_IND"]=="Y","ACRES attribute contract")
            seen[a["OBJECTID"]]=a
        require(set(seen)==set(batch),"ACRES page membership")
        for oid in batch:
            a=seen[oid]; h.update(json.dumps(a,sort_keys=True,separators=(",",":")).encode()+b"\n")
            rid=a["REGISTRY_ID"]
            if a["PGM_SYS_ACRNM"]!="ACRES":dispositions["other_or_missing_program"]+=1
            elif not isinstance(rid,str) or not re.fullmatch(r"[0-9]{12}",rid):dispositions["invalid_registry_id"]+=1
            elif rid not in eligible:dispositions["outside_pinned_institutional_registry"]+=1
            else:counts[rid]+=1;dispositions["matched_public_program_features"]+=1
    require(membership(getter)==ids and metadata(getter)==before,"ACRES source edition drift")
    require(sum(dispositions.values())==len(ids) and sum(counts.values())==dispositions["matched_public_program_features"],"ACRES count reconciliation")
    return counts,{"public_y_features_screened":len(ids),"dispositions":dict(dispositions),"selected_field_stream_sha256":h.hexdigest(),"metadata":before}
def qualify_sample(getter=get):
    """One small actual publisher sample, no private inputs, no row output."""
    before=metadata(getter)
    result=getter("/0/query",{"where":WHERE,"outFields":",".join(FIELDS),"returnGeometry":"false","orderByFields":"OBJECTID ASC","resultRecordCount":"2","f":"json"})
    rows=result.get("features")
    require(isinstance(rows,list) and len(rows)==2,"ACRES sample cardinality")
    oids=set()
    for feature in rows:
        require(set(feature)=={"attributes"} and isinstance(feature["attributes"],dict),"ACRES sample feature scope")
        a=feature["attributes"]
        require(set(a)==set(FIELDS) and type(a["OBJECTID"]) is int and a["OBJECTID"]>0 and a["OBJECTID"] not in oids and a["PUBLIC_IND"]=="Y","ACRES sample field contract")
        require(isinstance(a["REGISTRY_ID"],str) and re.fullmatch(r"[0-9]{12}",a["REGISTRY_ID"]) and a["PGM_SYS_ACRNM"]=="ACRES","ACRES sample identifier/program contract")
        oids.add(a["OBJECTID"])
    require(metadata(getter)==before,"ACRES sample edition drift")
    return {"status":"PASS","sample_features":len(rows),"selected_fields":list(FIELDS),"explicit_public_literal":"Y","private_inputs":0,"retained_feature_rows":0,"public_promotion":False}
def summarize(rows):
    require(len({k for k,n in rows})==len(rows) and all(re.fullmatch(r"[0-9]{12}",k) and type(n) is int and n>0 for k,n in rows),"ACRES projection domain")
    return {"stored_rows":len(rows),"matched_public_program_features":sum(n for k,n in rows),"confirmed_property_links":0,"confirmed_contamination_or_risk":0,"public_promotion":False,"scope":"Registry-level counts of public Y FRS ACRES interest features; exact parent FRS ID overlap only, not new site, owner, exposure, current status or independent provider confirmation."}
def restore_parent(store,national,root):
    ledger=json.loads(inv.LEDGER.read_text()); inv.totals(ledger)
    pins=[p for p in ledger["receipts"] if p["key"]==frs.KEY and p["source_sha256"]==PARENT]
    require(len(pins)==1,"ACRES exact parent pin missing");pin=pins[0]
    prefix=storage.prefix_for(frs.KEY,PARENT)
    rec,receipt_sha,head=ext.read_small(store,prefix+"/complete.json")
    inv.source_matches(rec,pin,national)
    require({f["path"] for f in pin["files"]}=={"projection.sqlite3","audit.json"},"ACRES parent payload scope")
    parent=root/"parent";parent.mkdir(mode=0o700)
    for f in pin["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,parent/f["path"])
    audit=json.loads((parent/"audit.json").read_text());dbpath=parent/"projection.sqlite3"
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(dbpath),"ACRES parent receipt mismatch")
    frs.recover(dbpath,rec["summary"])
    with closing(readonly(dbpath)) as db: eligible={r[0] for r in db.execute("SELECT registry_id FROM registry")}
    require(len(eligible)==pin["observations"] and ext.read_small(store,prefix+"/complete.json",receipt_sha)[2]==head,"ACRES parent membership drift")
    return eligible,receipt_sha
def run(store,national,root):
    print("FACILITYSIGNAL_ACRES_STAGE parent_restore_start",flush=True)
    eligible,parent_receipt=restore_parent(store,national,root)
    print("FACILITYSIGNAL_ACRES_STAGE parent_restore_pass",flush=True)
    counts,screen=scan(get,eligible);rows=sorted(counts.items());summary={**summarize(rows),"screening":screen,"parent_registry_keys":len(eligible)}
    if not rows:
        ext.unchanged(store,national)
        return {"status":"PASS_NO_MATCH","summary":summary,"archive_written":False}
    identity={"service":BASE,"item":ITEM,"where":WHERE,"fields":FIELDS,"selected_field_stream_sha256":screen["selected_field_stream_sha256"],"metadata":screen["metadata"],"parent_source_sha256":PARENT,"parent_receipt_sha256":parent_receipt,"projector_version":1}
    # JSON-native normalization ensures recovered receipt equality.
    identity=json.loads(json.dumps(identity))
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    source={"kind":"epa_acres_frs_registry_membership","sha256":digest,"identity":identity,"documentation":"https://catalog.data.gov/dataset/epa-facility-registry-service-frs-acres","license":"https://creativecommons.org/publicdomain/zero/1.0/"}
    dbpath=root/"projection.sqlite3"
    with closing(sqlite3.connect(dbpath)) as db:
        db.execute("CREATE TABLE registry_membership(registry_id TEXT PRIMARY KEY,reported_public_feature_rows INTEGER NOT NULL CHECK(reported_public_feature_rows>0))")
        db.executemany("INSERT INTO registry_membership VALUES (?,?)",rows);db.commit();check_integrity(db)
    rec=storage.existing(store,KEY,digest)
    if rec:require(rec["publisher"]==source and rec["summary"]==summary,"ACRES existing receipt mismatch")
    else:rec=storage.publish(store,KEY,source,dbpath,{"publisher":source,"summary":summary,"projection_sha256":sha(dbpath),"projection_bytes":dbpath.stat().st_size,"reuse_review":"pending","public_promotion":False},root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,restored/f["path"])
    audit=json.loads((restored/"audit.json").read_text());rdb=restored/"projection.sqlite3"
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==summary and audit["projection_sha256"]==sha(rdb),"ACRES restore audit mismatch")
    with closing(readonly(rdb)) as db:
        check_integrity(db);require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"registry_membership"},"ACRES restore schema")
        recovered=db.execute("SELECT registry_id,reported_public_feature_rows FROM registry_membership ORDER BY registry_id").fetchall()
    require(recovered==rows and summarize(recovered)==summarize(rows),"ACRES restore row mismatch")
    ext.unchanged(store,national)
    return {"status":"PASS","receipt":rec,"independent_restore":{"status":"PASS","checksum_files":2,"restored_registry_rows":len(rows),"sqlite_integrity":"passed","public_promotion":False}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",required=True,type=Path);a=p.parse_args()
    require(not a.receipt.exists(),"ACRES receipt exists");archive.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="acres-membership-") as d: result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_ACRES_MEMBERSHIP_VERIFIED",json.dumps(result,sort_keys=True))
    except Exception as e:
        print("FACILITYSIGNAL_ACRES_MEMBERSHIP_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if isinstance(e,ValueError) and str(e).startswith("ACRES ") else "",flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
