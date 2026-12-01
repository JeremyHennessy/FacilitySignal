"""FS-180 public facility-pollutant summary, bounded structural qualification.
No private input, no row values retained or published; no retries or redirects.
"""
import csv, hashlib, io, json, stat, urllib.request, zipfile
from pathlib import PurePosixPath

URL="https://gaftp.epa.gov/air/nei/2023/data_summaries/eis_report_38234_2023NEI_facility_summary_21jul2026.zip"
MAX_BYTES=40*1024*1024
MAX_EXPANDED=512*1024*1024
MAX_ROWS=8_000_000
# Actual bounded directory proof: workflow 46577065915, job 142402102951.
EDITION_VALIDATORS={"ETag":'"24efe90-657326a982007"',"Last-Modified":"Wed, 22 Jul 2026 12:38:28 GMT","Content-Length":"38731408"}
EDITION_MEMBERS={"criteria_38234.txt":(367,733,0x001e8042,8),"emis_sum_fac_38234.csv":(38730755,708591111,0x3890de63,8)}

def require(ok, message):
    if not ok: raise ValueError(message)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("NEI unexpected redirect")

def inspect(raw, expected=None):
    require(0<len(raw)<=MAX_BYTES,"NEI compressed size")
    result=[]; metadata=[]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members=z.infolist()
        require(0<len(members)<=16 and len({m.filename for m in members})==len(members),"NEI member count")
        if expected is None:
            require(sum(m.file_size for m in members)<=MAX_EXPANDED,"NEI expanded size")
        else:
            require({m.filename:(m.compress_size,m.file_size,m.CRC,m.compress_type) for m in members}==expected,"NEI exact edition directory drift")
            require(sum(m.file_size for m in members)==sum(v[1] for v in expected.values()),"NEI exact expanded size")
        for m in members:
            p=PurePosixPath(m.filename)
            require(not p.is_absolute() and ".." not in p.parts and "\\" not in m.filename and not stat.S_ISLNK(m.external_attr>>16) and not m.flag_bits&1,"NEI member safety")
            require(not m.is_dir(),"NEI directory member forbidden")
            if expected is not None and m.filename=="criteria_38234.txt":
                require(m.file_size<=1024,"NEI criteria bound")
                with z.open(m) as criteria:
                    payload=criteria.read(1025)
                require(len(payload)==m.file_size,"NEI criteria size")
                metadata.append({"member":m.filename,"bytes":len(payload),"sha256":hashlib.sha256(payload).hexdigest(),"zip_crc32":format(m.CRC,"08x")})
                continue
            require(p.suffix.lower()==".csv","NEI unexpected member type")
            with z.open(m) as binary,io.TextIOWrapper(binary,encoding="utf-8-sig",newline="") as stream:
                reader=csv.reader(stream,strict=True)
                header=next(reader,[])
                require(0<len(header)<=128 and all(h and len(h)<=128 and h.isprintable() for h in header) and len(set(header))==len(header),"NEI header")
                count=0
                missing=[0]*len(header)
                for row in reader:
                    require(len(row)==len(header),"NEI row width")
                    count+=1
                    require(count<=MAX_ROWS,"NEI row bound")
                    for i,v in enumerate(row):
                        if not v.strip(): missing[i]+=1
                require(count>0,"NEI empty CSV")
                result.append({"member":m.filename,"uncompressed_bytes":m.file_size,"rows":count,"header":header,"blank_cells_by_column":missing,"zip_crc32":format(m.CRC,"08x")})
    require(sum(x["rows"] for x in result)<=MAX_ROWS,"NEI total row bound")
    return {"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"members":result,"metadata_members":metadata,"rows":sum(x["rows"] for x in result),"retained_rows":0,"azure_writes":0,"public_promotion":False}

def fetch():
    opener=urllib.request.build_opener(NoRedirect())
    def request(method):
        return opener.open(urllib.request.Request(URL,method=method,headers={"Accept-Encoding":"identity","User-Agent":"FacilitySignal bounded public NEI qualification"}),timeout=90)
    def validators(response):
        require(response.status==200 and response.geturl()==URL,"NEI transport")
        require(response.headers.get("Content-Encoding","identity")=="identity","NEI encoding")
        return {k:response.headers.get(k) for k in ("ETag","Last-Modified","Content-Length")}
    with request("HEAD") as response: before=validators(response)
    require(before["ETag"] or before["Last-Modified"],"NEI edition validators unavailable")
    require(before["Content-Length"] and before["Content-Length"].isdigit() and 0<int(before["Content-Length"])<=MAX_BYTES,"NEI declared size")
    require(before==EDITION_VALIDATORS,"NEI exact diagnosed edition changed")
    with request("GET") as response:
        during=validators(response)
        require(all(during[k]==before[k] for k in ("ETag","Last-Modified")),"NEI GET edition drift")
        require(during["Content-Length"] in (None,before["Content-Length"]),"NEI GET length drift")
        raw=response.read(MAX_BYTES+1)
    with request("HEAD") as response: after=validators(response)
    require(before==after and len(raw)==int(before["Content-Length"]),"NEI source stability")
    return {**inspect(raw,EDITION_MEMBERS),"publisher_url":URL,"validators":before,"status":"STRUCTURAL_PASS","semantic_qualification":"pending","reuse_review":"pending"}

if __name__=="__main__":
    print("FACILITYSIGNAL_NEI_FACILITY_QUALIFICATION",json.dumps(fetch(),sort_keys=True))
