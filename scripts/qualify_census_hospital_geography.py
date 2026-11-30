"""FS-080: bounded, deterministic hospital-address range geocoding pilot.

Only already-public institutional street/city/state/ZIP values are sent to
the official Census Bureau batch endpoint. No names, provider keys, contacts,
customer data or protected/nonstreet sites are submitted. No returned
coordinates/addresses or facility-level results leave temporary memory.
"""
import argparse
import csv
import hashlib
import io
import json
import math
import re
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone
from build_combined import require

ROOT=Path(__file__).resolve().parents[1]
PACK=ROOT/"web/public-directory/hospital.json"
PACK_BLOB="b0f0c73946064b5cb754912f685d2fcf975fb02b"
PACK_RELEASE="2026-11-12"
PACK_COUNT=5435
BASE="https://geocoding.geo.census.gov/geocoder/"
DOC=BASE+"Geocoding_Services_API.html"
BENCHMARK="Public_AR_Current"
VINTAGE="Current_Current"
FIPS=dict(x.split(":") for x in ("AL:01 AK:02 AZ:04 AR:05 CA:06 CO:08 CT:09 DE:10 DC:11 FL:12 GA:13 HI:15 ID:16 IL:17 IN:18 IA:19 KS:20 KY:21 LA:22 ME:23 MD:24 MA:25 MI:26 MN:27 MS:28 MO:29 MT:30 NE:31 NV:32 NH:33 NJ:34 NM:35 NY:36 NC:37 ND:38 OH:39 OK:40 OR:41 PA:42 RI:44 SC:45 SD:46 TN:47 TX:48 UT:49 VT:50 VA:51 WA:53 WV:54 WI:55 WY:56").split())
EXCLUDED=re.compile(r"\b(?:military|air force|army|naval|navy|joint base|correctional|detention|prison|shelter|confidential|protected location|safe house|domestic violence)\b", re.I)
N=3
MAX_RESPONSE=1_000_000

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("unexpected Census redirect")

def hash_bytes(raw):return hashlib.sha256(raw).hexdigest()

def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def load_pack():
    raw=PACK.read_bytes()
    git_blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
    require(git_blob==PACK_BLOB,"hospital directory pin changed")
    value=json.loads(raw)
    require(value["source"]=="hospital" and value["release"]==PACK_RELEASE and
            value["row_count"]==len(value["records"])==PACK_COUNT,"hospital directory release scope")
    return value["records"],hash_bytes(raw)

def eligible(row):
    require(set(("ccn","name","address","city","state","zip"))<=set(row),"hospital input shape")
    require(all(isinstance(row[k],str) for k in ("ccn","name","address","city","state","zip")),"hospital input type")
    if row["state"] not in FIPS:return "outside_50_states_dc"
    if EXCLUDED.search(row["name"]+" "+row["address"]):return "protected_or_restricted_category"
    if not re.match(r"^\s*\d+\s+\S",row["address"]) or not row["city"].strip() or not re.fullmatch(r"\d{5}(?:-\d{4})?",row["zip"]):
        return "incomplete_or_nonstreet"
    if any(len(row[k])>100 or any(ord(c)<32 for c in row[k]) for k in ("address","city","state","zip")):
        return "unsupported_input_shape"
    return "eligible"

def select(records):
    counters=Counter()
    by_state={}
    for r in sorted(records,key=lambda x:(x["state"],x["ccn"])):
        state=eligible(r);counters[state]+=1
        if state=="eligible":by_state.setdefault(r["state"],[]).append(r)
    require(set(by_state)==set(FIPS) and all(len(v)>=N for v in by_state.values()),"pilot state coverage unavailable")
    picks=[r for st in sorted(by_state) for r in by_state[st][:N]]
    require(len(picks)==N*len(FIPS),"pilot selection count")
    # Send opaque per-run ordinal IDs, not CCNs or names.
    return {str(i):r for i,r in enumerate(picks,1)},dict(counters)

def request(path,params=None,body=None,content_type=None):
    require(path in {"benchmarks","vintages","geographies/addressbatch"},"Census endpoint scope")
    url=BASE+path+("?" + urllib.parse.urlencode(params) if params else "")
    headers={"User-Agent":"FacilitySignal institutional data research/1.0","Accept-Encoding":"identity"}
    if content_type:headers["Content-Type"]=content_type
    req=urllib.request.Request(url,data=body,headers=headers)
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=180 if body else 45) as res:
        require(res.geturl()==url and res.status==200 and res.headers.get("Content-Encoding","identity").lower()=="identity",
                "Census transport scope")
        raw=res.read(MAX_RESPONSE+1)
    require(0<len(raw)<=MAX_RESPONSE,"Census response bound")
    return raw

def metadata():
    braw=request("benchmarks",{"format":"json"})
    matches=[x for x in json.loads(braw)["benchmarks"] if x.get("benchmarkName")==BENCHMARK]
    require(len(matches)==1,"Census benchmark scope")
    bid=str(matches[0]["id"]);require(bool(re.fullmatch(r"\d{1,6}",bid)),"Census benchmark id")
    vraw=request("vintages",{"benchmark":bid,"format":"json"})
    matches_v=[x for x in json.loads(vraw)["vintages"] if x.get("vintageName")==VINTAGE]
    require(len(matches_v)==1,"Census vintage scope")
    vid=str(matches_v[0]["id"]);require(bool(re.fullmatch(r"\d{1,6}",vid)),"Census vintage id")
    return {"benchmark":BENCHMARK,"benchmark_id":bid,"vintage":VINTAGE,"vintage_id":vid,
            "benchmark_contract_sha256":hash_bytes(canonical(matches[0])),
            "vintage_contract_sha256":hash_bytes(canonical(matches_v[0]))}

def batch(picks,meta):
    buf=io.StringIO(newline="")
    writer=csv.writer(buf)
    for i,r in picks.items():writer.writerow([i,r["address"],r["city"],r["state"],r["zip"]])
    raw=buf.getvalue().encode("utf-8")
    require(len(raw)<100_000,"pilot request bound")
    boundary="FacilitySignal-"+uuid.uuid4().hex
    parts=[]
    for k,v in (("benchmark",meta["benchmark_id"]),("vintage",meta["vintage_id"])):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
    parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"addressFile\"; filename=\"institutional.csv\"\r\nContent-Type: text/csv\r\n\r\n".encode()+raw+b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode())
    return request("geographies/addressbatch",body=b"".join(parts),content_type="multipart/form-data; boundary="+boundary),hash_bytes(raw)

def audit(raw,picks):
    observed=set();states=Counter();types=Counter();qualified=0;per_state=Counter()
    for row in csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True):
        require(3<=len(row)<=12 and row[0] in picks and row[0] not in observed,"Census output membership or width")
        key=row[0];observed.add(key);source=picks[key];state=source["state"]
        if row[2] in ("No_Match","Tie"):
            require(all(v=="" for v in row[3:]),"Census nonmatch unexpected values")
            states[row[2]]+=1;continue
        require(row[2]=="Match" and len(row)==12,"Census match output contract")
        kind=row[3]
        require(kind in ("Exact","Non_Exact"),"Census match type")
        types[kind]+=1
        if kind!="Exact":
            states["nonexact_not_qualified"]+=1;continue
        coords=row[5].split(",")
        try:lon,lat=map(float,coords)
        except (ValueError,TypeError):states["coordinate_review"]+=1;continue
        if not (math.isfinite(lon) and math.isfinite(lat) and -180<=lon<=180 and -90<=lat<=90):
            states["coordinate_review"]+=1;continue
        if row[8]!=FIPS[state] or not re.fullmatch(r"\d{3}",row[9]) or not re.fullmatch(r"\d{6}",row[10]) or not re.fullmatch(r"\d{4}",row[11]):
            states["geography_review"]+=1;continue
        if not row[4] or not re.fullmatch(r"\d+",row[6]) or row[7] not in ("L","R"):
            states["match_detail_review"]+=1;continue
        # Require output ZIP and state literal, not just the separate FIPS.
        if not re.search(r",\s*"+re.escape(state)+r",\s*"+re.escape(source["zip"][:5])+r"(?:-\d{4})?\s*$",row[4],re.I):
            states["address_review"]+=1;continue
        qualified+=1;states["exact_range_state_zip_corroborated"]+=1;per_state[state]+=1
    require(observed==set(picks) and sum(states.values())==len(picks),"Census complete response membership")
    return {"submitted_rows":len(picks),"returned_rows":len(observed),"match_states":dict(states),
            "match_types":dict(types),"exact_range_candidates":qualified,
            "represented_jurisdictions":len({r["state"] for r in picks.values()}),
            "jurisdictions_with_exact_range_candidate":len(per_state),
            "qualified_building_links":0,"retained_provider_level_results":0,
            "public_promotion":False,"scope":"Deterministic three eligible source records per state and DC, not representative or full national coverage. Exact means Census address-range match, not an actual physical building or parcel; no property or county link established."}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"pilot receipt exists")
    try:
        records,pin=load_pack()
        picks,counts=select(records)
        before=metadata();response,request_sha=batch(picks,before);after=metadata()
        require(before==after,"Census benchmark/vintage changed")
        summary=audit(response,picks)
        result={"status":"PASS","source":"FS-080","documentation":DOC,"directory_release":PACK_RELEASE,
                "directory_git_blob":PACK_BLOB,"directory_sha256":pin,"directory_input_count":len(records),
                "selection_dispositions":counts,"benchmark_vintage":before,"request_csv_sha256":request_sha,
                "response_sha256":hash_bytes(response),"response_bytes":len(response),"retrieved_at":datetime.now(timezone.utc).isoformat(),
                "summary":summary,"azure_writes":0,"public_promotion":False}
    except Exception as e:
        result={"status":"FAIL","source":"FS-080","error_type":type(e).__name__,"http_status":getattr(e,"code",None),
                "detail":str(e) if isinstance(e,ValueError) and str(e).startswith(("Census ","hospital ","pilot ")) else None,
                "azure_writes":0,"public_promotion":False}
    with a.receipt.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2,sort_keys=True)
    print("FACILITYSIGNAL_CENSUS_PILOT",json.dumps(result,sort_keys=True),flush=True)
    require(result["status"]=="PASS","Census pilot incomplete")

if __name__=="__main__":main()
