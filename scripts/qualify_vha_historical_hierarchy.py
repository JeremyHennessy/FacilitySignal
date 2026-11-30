"""Bounded 2018 VAST administrative station relationship screen; aggregate output only."""
import hashlib
import json
import re
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime,timezone

LAYER="https://gisportal.hrsa.gov/server/rest/services/HealthCareFacilities/VHAFacilities_FS/MapServer/0"
FIELDS=("OBJECTID","VHA_STA_NO","VHA_PAR_STA_NO","VHA_EXTRDATE")
EXTRACT=1538190001000
MAX=5000
def require(ok,msg):
    if not ok: raise ValueError(msg)
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): raise ValueError("unexpected publisher redirect")
def fetch(query=None):
    url=LAYER+("/query" if query else "")+"?"+urllib.parse.urlencode({"f":"json",**(query or {})})
    req=urllib.request.Request(url,headers={"Accept":"application/json","Accept-Encoding":"identity","User-Agent":"FacilitySignal institutional research"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=45) as res:
        require(res.status==200 and res.geturl()==url and res.headers.get_content_type() in ("application/json","text/plain","text/json"),"publisher transport")
        raw=res.read(2_000_001)
    require(0<len(raw)<=2_000_000,"bounded response")
    obj=json.loads(raw);require(isinstance(obj,dict) and "error" not in obj,"publisher response error")
    return obj,hashlib.sha256(raw).hexdigest()
def schema(m):
    require(m.get("id")==0 and m.get("name")=="Veterans Health Administration Health Care Facilities","layer identity")
    fields=m["fields"];d={f["name"]:f["type"] for f in fields}
    require(len(d)==len(fields) and all(d.get(k)==v for k,v in zip(FIELDS,("esriFieldTypeOID","esriFieldTypeString","esriFieldTypeString","esriFieldTypeDate"))),"source schema")
    return d
def analyze(rows):
    ids=set();stations=Counter();parents=Counter();links=[];counts=Counter()
    for a in rows:
        require(set(a)==set(FIELDS),"exact projected row schema")
        oid,station,parent,date=(a[f] for f in FIELDS)
        require(type(oid) is int and oid not in ids and date==EXTRACT,"unique row id and exact historical edition")
        ids.add(oid)
        if not isinstance(station,str) or not re.fullmatch(r"[0-9A-Z]{3}(?:[0-9A-Z]{2}){0,2}",station):
            counts["invalid_or_missing_station"]+=1;continue
        stations[station]+=1;counts["valid_station_rows"]+=1
        counts["station_length_"+str(len(station))]+=1
        if not isinstance(parent,str) or not re.fullmatch(r"[0-9A-Z]{3}(?:[0-9A-Z]{2}){0,2}",parent):
            counts["invalid_or_missing_parent"]+=1;continue
        parents[parent]+=1;links.append((station,parent))
    for s,p in links:
        if s==p: counts["reported_self_parent"]+=1
        elif stations[p]==0: counts["reported_parent_absent"]+=1
        elif stations[p]>1 or stations[s]>1: counts["reported_parent_or_child_ambiguous"]+=1
        else: counts["unique_reported_parent_key_present"]+=1
        if len(s)>3:
            counts["reported_parent_equals_three_character_prefix" if p==s[:3] else "reported_parent_differs_from_three_character_prefix"]+=1
    require(sum(counts[k] for k in ("reported_self_parent","reported_parent_absent","reported_parent_or_child_ambiguous","unique_reported_parent_key_present","invalid_or_missing_parent"))==counts["valid_station_rows"],"parent disposition parity")
    require(counts["valid_station_rows"]+counts["invalid_or_missing_station"]==len(rows),"row parity")
    return {"rows":len(rows),"distinct_valid_station_keys":len(stations),"repeated_station_keys":sum(n>1 for n in stations.values()),"dispositions":dict(counts),"confirmed_physical_links":0,"retained_rows":0}
def read_ids():
    d,h=fetch({"where":"1=1","returnIdsOnly":"true"})
    ids=d.get("objectIds")
    require(isinstance(ids,list) and 0<len(ids)<=MAX and all(type(x) is int for x in ids) and len(set(ids))==len(ids),"bounded unique object ids")
    return sorted(ids),h
def main():
    m,h=fetch();contract=schema(m)
    c,ch=fetch({"where":"1=1","returnCountOnly":"true"})
    ids,ih=read_ids();require(c.get("count")==len(ids),"count and ID parity")
    rows=[];hashes=[]
    for i in range(0,len(ids),100):
        block=ids[i:i+100]
        d,digest=fetch({"objectIds":",".join(map(str,block)),"outFields":",".join(FIELDS),"returnGeometry":"false"})
        require(not d.get("exceededTransferLimit") and isinstance(d.get("features"),list),"complete attribute batch")
        require(all(set(x)=={"attributes"} for x in d["features"]),"geometry or unexpected payload")
        batch=[x["attributes"] for x in d["features"]]
        require(sorted(x["OBJECTID"] for x in batch)==block,"batch id parity")
        rows.extend(batch);hashes.append(digest)
    ids2,_=read_ids();m2,h2=fetch();c2,_=fetch({"where":"1=1","returnCountOnly":"true"})
    require(ids2==ids and h2==h and schema(m2)==contract and c2.get("count")==len(ids),"source metadata or membership changed")
    result=analyze(rows)
    print("VHA_HISTORICAL_HIERARCHY_VERIFIED "+json.dumps({**result,"status":"PASS","extract_utc":datetime.fromtimestamp(EXTRACT/1000,timezone.utc).isoformat(),"source_url":LAYER,"metadata_sha256":h,"count_sha256":ch,"ids_sha256":ih,"batch_sha256":hashes,"field_count":len(contract),"publisher_downloads":len(hashes),"archive_writes":0,"public_promotion":False,"rights":"source-specific retention and commercial reuse not established"},sort_keys=True),flush=True)
if __name__=="__main__":
    try:main()
    except Exception as e:
        print("VHA_HISTORICAL_HIERARCHY_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if isinstance(e,ValueError) else "",flush=True)
        raise SystemExit(1) from None
