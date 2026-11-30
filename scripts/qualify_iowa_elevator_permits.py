"""FS-107, official Iowa Data Hub source contract screen; no retained permit rows."""
import csv
import hashlib
import io
import json
import re
import urllib.request
from collections import Counter

COLUMNS="https://idh-be.iowa.gov/api/v1/datasets/630/columns.json"
CSV="https://idh-be.iowa.gov/api/v1/datasets/630/rows.csv"
LANDING="https://data.iowa.gov/catalog/dataset/630"
EXPECTED_ROWS=16387
LICENSE="https://creativecommons.org/licenses/by/4.0/"
MAX_BYTES=15_000_000

def require(ok,message):
    if not ok:
        raise ValueError(message)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("Iowa unexpected redirect")

def get(url,allowed,limit):
    req=urllib.request.Request(url,headers={"User-Agent":"FacilitySignal public source qualification","Accept":", ".join(allowed),"Accept-Encoding":"identity"})
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=90) as res:
        require(res.status==200 and res.geturl()==url and res.headers.get("Content-Encoding","identity").lower()=="identity","Iowa response identity")
        require(res.headers.get_content_type() in allowed,"Iowa unexpected media")
        raw=res.read(limit+1)
        require(0<len(raw)<=limit,"Iowa response size")
        length=res.headers.get("Content-Length")
        require(length is None or int(length)==len(raw),"Iowa response length")
        return raw

def schema_contract(raw):
    doc=json.loads(raw)
    if isinstance(doc,dict):
        lists=[v for k,v in doc.items() if isinstance(v,list)]
        require(len(lists)==1,"Iowa column metadata envelope")
        doc=lists[0]
    require(isinstance(doc,list) and 1<=len(doc)<=100 and all(isinstance(x,dict) for x in doc),"Iowa column metadata shape")
    # Only short schema labels and datatype tokens, not example data or descriptions.
    keys=sorted({k for x in doc for k in x if re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]{0,59}",k)})
    names=[]
    for x in doc:
        entry={}
        for k in keys:
            if k.lower().replace("_","") in {"name","columnname","fieldname","displayname","label","datatype","type","format","field","title"}:
                v=x.get(k)
                if isinstance(v,str) and re.fullmatch(r"[A-Za-z_][A-Za-z_0-9 /().#-]{0,99}",v):
                    entry[k]=v
        require(bool(entry),"Iowa no recognizable column label")
        names.append(entry)
    return {"metadata_keys":keys,"column_metadata":names,"column_count":len(doc)}

def screen(raw,schema):
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig",errors="strict"),newline=""),strict=True)
    header=next(reader)
    require(len(header)==schema["column_count"] and len(header)==len(set(header)) and all(re.fullmatch(r"[A-Za-z_][A-Za-z_0-9 /().#-]{0,99}",v) for v in header),"Iowa CSV header")
    # Require metadata membership before any literal field name is emitted.
    require(all(any(h in x.values() for x in schema["column_metadata"]) for h in header),"Iowa header not documented")
    counts=[0]*len(header); n=0
    for row in reader:
        n+=1
        require(n<=100000 and len(row)==len(header),"Iowa CSV row shape")
        for i,v in enumerate(row):counts[i]+=bool(v.strip())
    require(n==EXPECTED_ROWS,"Iowa catalog count differs")
    return {"rows":n,"header":header,"field_nonblank_counts":dict(zip(header,counts)),"source_sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"retained_source_rows":0}

def main():
    raw=get(COLUMNS,["application/json"],1_000_000)
    schema=schema_contract(raw)
    # Publish schema metadata only before attempting full data transfer.
    print("FACILITYSIGNAL_IA_ELEVATOR_SCHEMA "+json.dumps(schema,sort_keys=True),flush=True)
    data=get(CSV,["text/csv","application/csv","application/octet-stream","text/plain"],MAX_BYTES)
    result=screen(data,schema)
    require(get(COLUMNS,["application/json"],1_000_000)==raw,"Iowa column contract changed during read")
    print("FACILITYSIGNAL_IA_ELEVATOR_VERIFIED "+json.dumps({**result,"status":"PASS","metadata_sha256":hashlib.sha256(raw).hexdigest(),"publisher_url":LANDING,"license":LICENSE,"grain":"installation or alteration permit observations, not unique equipment or operating permit/inspection status","public_promotion":False},sort_keys=True),flush=True)

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("FACILITYSIGNAL_IA_ELEVATOR_FAILED",type(exc).__name__,getattr(exc,"code",None),str(exc) if type(exc) is ValueError and str(exc).startswith("Iowa ") else "",flush=True)
        raise SystemExit(1) from None
