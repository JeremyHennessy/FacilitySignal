"""FS-107, official Iowa Data Hub source contract screen; no retained permit rows."""
import csv
import hashlib
import io
import json
import re
import zipfile
import urllib.request
from urllib.parse import urlsplit, parse_qs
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

def export_location(original, location):
    p=urlsplit(location)
    leaf="columns.json" if original==COLUMNS else "rows.csv" if original==CSV else None
    if not leaf or p.scheme!="https" or p.netloc!="storage.googleapis.com" or p.fragment or p.path!="/iowa-datahub-prod/iowa-datahub-exports/datasets/630/"+leaf:
        return False
    q=parse_qs(p.query)
    return all(k in q for k in ("X-Goog-Algorithm","X-Goog-Credential","X-Goog-Date","X-Goog-Expires","X-Goog-SignedHeaders","X-Goog-Signature")) and q["X-Goog-Algorithm"]==["GOOG4-RSA-SHA256"]

class PublisherRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        # The public publisher's documented export endpoint supplies a temporary
        # signed GCS attachment. Only its exact Iowa dataset path may be followed.
        # Never persist or log the signed query, nor follow additional redirects.
        require(req.full_url in (COLUMNS,CSV) and export_location(req.full_url,newurl),"Iowa unexpected redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def get(url,allowed,limit):
    req=urllib.request.Request(url,headers={"User-Agent":"FacilitySignal public source qualification","Accept":", ".join(allowed),"Accept-Encoding":"identity"})
    with urllib.request.build_opener(PublisherRedirect()).open(req,timeout=90) as res:
        require(res.status==200 and (res.geturl()==url or export_location(url,res.geturl())) and res.headers.get("Content-Encoding","identity").lower()=="identity","Iowa response identity")
        media=res.headers.get_content_type()
        require(re.fullmatch(r"[a-z0-9.+-]+/[a-z0-9.+-]+",media) is not None,"Iowa media token")
        print("FACILITYSIGNAL_IA_TRANSPORT "+json.dumps({"endpoint":"columns" if url==COLUMNS else "rows","media_type":media,"attachment":res.headers.get("Content-Disposition","").lower().startswith("attachment"),"official_export_redirect":res.geturl()!=url},sort_keys=True),flush=True)
        require(media in allowed,"Iowa unexpected media")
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

def unwrap_export(raw):
    # The official rows.csv endpoint serves an attachment with application/zip.
    # Read one bounded CSV member in memory; never extract paths or retain raw rows.
    if not raw.startswith(b"PK\x03\x04"):
        return raw,False
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=z.infolist()
        require(1<=len(members)<=3,"Iowa ZIP member count")
        require(all(not m.is_dir() and "/" not in m.filename and "\\" not in m.filename and not (m.flag_bits&1) and m.file_size<=MAX_BYTES for m in members),"Iowa ZIP unsafe member")
        csv_members=[m for m in members if re.fullmatch(r"[A-Za-z0-9 _.-]+\.csv",m.filename,re.I)]
        require(len(csv_members)==1,"Iowa ZIP CSV member count")
        require(all(m==csv_members[0] or re.fullmatch(r"[A-Za-z0-9 _.-]+\.(json|txt)",m.filename,re.I) for m in members),"Iowa ZIP unexpected member")
        with z.open(csv_members[0]) as handle:
            payload=handle.read(MAX_BYTES+1)
        require(0<len(payload)<=MAX_BYTES and len(payload)==csv_members[0].file_size,"Iowa ZIP CSV size")
        return payload,True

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
    print("FACILITYSIGNAL_IA_COUNT_CHECK "+json.dumps({"expected_catalog_rows":EXPECTED_ROWS,"observed_export_rows":n,"source_sha256":hashlib.sha256(raw).hexdigest()},sort_keys=True),flush=True)
    require(n==EXPECTED_ROWS,"Iowa catalog count differs")
    return {"rows":n,"header":header,"field_nonblank_counts":dict(zip(header,counts)),"source_sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"retained_source_rows":0}

def main():
    raw=get(COLUMNS,["application/json"],1_000_000)
    schema=schema_contract(raw)
    # Publish schema metadata only before attempting full data transfer.
    print("FACILITYSIGNAL_IA_ELEVATOR_SCHEMA "+json.dumps(schema,sort_keys=True),flush=True)
    export=get(CSV,["text/csv","application/csv","application/octet-stream","text/plain","application/zip"],MAX_BYTES)
    data,wrapped=unwrap_export(export)
    result={**screen(data,schema),"export_sha256":hashlib.sha256(export).hexdigest(),"export_bytes":len(export),"zip_wrapped":wrapped}
    require(get(COLUMNS,["application/json"],1_000_000)==raw,"Iowa column contract changed during read")
    print("FACILITYSIGNAL_IA_ELEVATOR_VERIFIED "+json.dumps({**result,"status":"PASS","metadata_sha256":hashlib.sha256(raw).hexdigest(),"publisher_url":LANDING,"license":LICENSE,"grain":"installation or alteration permit observations, not unique equipment or operating permit/inspection status","public_promotion":False},sort_keys=True),flush=True)

if __name__=="__main__":
    try:main()
    except Exception as exc:
        print("FACILITYSIGNAL_IA_ELEVATOR_FAILED",type(exc).__name__,getattr(exc,"code",None),str(exc) if type(exc) is ValueError and str(exc).startswith("Iowa ") else "",flush=True)
        raise SystemExit(1) from None
