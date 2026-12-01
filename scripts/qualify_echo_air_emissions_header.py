"""Bounded publisher-only ECHO air emissions ZIP directory and header probe.

No member extraction, retained data rows, private inputs, identifier logging,
Azure access, full-source fallback, or retry. A header pass is not row qualification.
"""
import csv, hashlib, io, json, re, struct, unittest, urllib.request, zipfile, zlib
from pathlib import PurePosixPath

URL = "https://echo.epa.gov/files/echodownloads/POLL_RPT_COMBINED_EMISSIONS.zip"
DIRECTORY_CAP = 65557
PREFIX_CAP = 65536
HEADER_CAP = 32768
MAX_ARCHIVE = 256 * 1024 * 1024
FIELDS = ("REPORTING_YEAR", "REGISTRY_ID", "PGM_SYS_ACRNM", "PGM_SYS_ID",
          "POLLUTANT_NAME", "ANNUAL_EMISSION", "UNIT_OF_MEASURE", "NEI_TYPE", "NEI_HAP_VOC_FLAG")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def parse_directory(raw, start, total):
    require(len(raw) == total - start and len(raw) <= DIRECTORY_CAP, "directory suffix bound")
    offsets = [i for i in range(max(0, len(raw)-DIRECTORY_CAP), len(raw)-21)
               if raw[i:i+4] == b"PK\x05\x06" and i+22+struct.unpack_from("<H", raw, i+20)[0] == len(raw)]
    require(len(offsets)==1, "missing or ambiguous classic ZIP directory")
    i=offsets[0]
    _, disk, cd_disk, on_disk, count, size, offset, _ = struct.unpack_from("<4s4H2IH", raw, i)
    require(disk==cd_disk==0 and on_disk==count and 0<count<=16, "unsupported multidisk or ZIP64 archive")
    require(offset>=start and offset+size==start+i, "directory outside bounded suffix")
    pos=offset-start
    end=pos+size
    entries=[]
    for _ in range(count):
        require(pos+46<=end, "truncated central directory")
        sig,_,_,flags,method,_,_,crc,compressed,expanded,nlen,xlen,clen,mdisk,_,external,local=struct.unpack_from("<4s6H3I5H2I",raw,pos)
        require(sig==b"PK\x01\x02" and mdisk==0 and not flags&1 and compressed!=0xffffffff and expanded!=0xffffffff and local!=0xffffffff,"unsupported directory member")
        require(0<nlen<=512 and pos+46+nlen+xlen+clen<=end and local+30<=offset and compressed<=total,"invalid directory member bounds")
        name=raw[pos+46:pos+46+nlen].decode("utf-8" if flags&2048 else "cp437")
        path=PurePosixPath(name)
        require(name.isprintable() and not path.is_absolute() and ".." not in path.parts and "\\" not in name,"unsafe member name")
        require((external>>16)&0o170000 != 0o120000,"symbolic link member")
        entries.append({"member":name,"compression_method":method,"flags":flags,"crc32":f"{crc:08x}",
                        "compressed_bytes":compressed,"declared_expanded_bytes":expanded,"local_offset":local})
        pos+=46+nlen+xlen+clen
    require(pos==end and len({m["member"] for m in entries})==count,"directory membership mismatch")
    return entries,offset

def header_from_prefix(raw, member):
    require(len(raw)>=30 and len(raw)<=PREFIX_CAP,"local prefix bound")
    sig,_,flags,method,_,_,crc,csize,usize,nlen,xlen=struct.unpack_from("<4s5H3I2H",raw)
    require(sig==b"PK\x03\x04" and flags==member["flags"] and method==member["compression_method"],"local header identity")
    require(0<nlen<=512 and 30+nlen+xlen<len(raw),"local header outside prefix")
    name=raw[30:30+nlen].decode("utf-8" if flags&2048 else "cp437")
    require(name==member["member"],"local/central name mismatch")
    if not flags&8:
        require(csize==member["compressed_bytes"] and usize==member["declared_expanded_bytes"] and f"{crc:08x}"==member["crc32"],"local/central sizes or CRC drift")
    payload=raw[30+nlen+xlen:30+nlen+xlen+member["compressed_bytes"]]
    if method==8:
        data=zlib.decompressobj(-15).decompress(payload,HEADER_CAP)
    elif method==0:
        data=payload[:HEADER_CAP]
    else:
        raise ValueError("unsupported compression method")
    require(b"\n" in data,"CSV header outside decoded prefix")
    line=data.split(b"\n",1)[0].rstrip(b"\r")
    fields=tuple(next(csv.reader([line.decode("utf-8-sig")],strict=True)))
    require(len(fields)==len(set(fields)) and set(fields)==set(FIELDS),"publisher header drift")
    return fields

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("redirect not approved")

def probe():
    opener=urllib.request.build_opener(NoRedirect())
    def request(method,headers=None):
        req=urllib.request.Request(URL,method=method,headers={"Accept-Encoding":"identity","User-Agent":"FacilitySignal bounded public ECHO emissions source qualification",**(headers or {})})
        return opener.open(req,timeout=45)
    def validators(response):
        require(response.geturl()==URL and response.headers.get("Content-Encoding","identity")=="identity","publisher transport identity")
        return {key:response.headers.get(key) for key in ("ETag","Last-Modified")}
    def head():
        with request("HEAD") as response:
            require(response.status==200,"publisher HEAD status")
            v=validators(response)
            n=response.headers.get("Content-Length","")
            require(any(v.values()) and n.isdigit() and DIRECTORY_CAP<int(n)<=MAX_ARCHIVE,"archive declared size or validators outside bound")
            require("bytes" in [x.strip().lower() for x in response.headers.get("Accept-Ranges","").split(",")],"publisher range capability not advertised")
            return v,int(n)
    before,total=head()
    def get_range(start,end,cap):
        require(0<=start<=end<total and end-start+1<=cap,"request range outside bound")
        with request("GET",{"Range":f"bytes={start}-{end}"}) as response:
            require(response.status==206,"publisher range not honored; body not read")
            require(validators(response)==before and response.headers.get("Content-Range")==f"bytes {start}-{end}/{total}","range edition identity")
            require(response.headers.get("Content-Length") in (None,str(end-start+1)),"range declared length")
            data=response.read(cap+1)
        require(len(data)==end-start+1,"range byte count")
        return data
    start=total-DIRECTORY_CAP
    suffix=get_range(start,total-1,DIRECTORY_CAP)
    entries,central_offset=parse_directory(suffix,start,total)
    csv_members=[m for m in entries if PurePosixPath(m["member"]).suffix.lower()==".csv"]
    require(len(csv_members)==1,"expected exactly one documented CSV member; review directory")
    member=csv_members[0]
    local=member["local_offset"]
    prefix=get_range(local,min(local+PREFIX_CAP-1,central_offset-1),PREFIX_CAP)
    fields=header_from_prefix(prefix,member)
    require(head()==(before,total),"publisher edition drift")
    return {"status":"DIRECTORY_HEADER_PASS","publisher_url":URL,"validators":before,
            "compressed_archive_declared_bytes":total,"members":entries,
            "declared_total_expanded_bytes":sum(m["declared_expanded_bytes"] for m in entries),
            "suffix_bytes":len(suffix),"prefix_bytes":len(prefix),
            "suffix_sha256":hashlib.sha256(suffix).hexdigest(),
            "prefix_sha256":hashlib.sha256(prefix).hexdigest(),
            "header_fields":list(fields),"source_rows_qualified":0,"retained_rows":0,
            "azure_writes":0,"public_promotion":False,
            "scope":"Bounded directory and CSV header evidence only; no full source checksum, data-row or linkage qualification."}

class Fixture(unittest.TestCase):
    def archive(self, name="emissions.csv", header=FIELDS):
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w",zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(name,",".join(header)+"\n2023,synthetic,synthetic,synthetic,synthetic,1,LB,CAP,\n")
        return stream.getvalue()
    def test_header_and_directory(self):
        data=self.archive()
        members,offset=parse_directory(data,0,len(data))
        self.assertEqual(header_from_prefix(data[:offset],members[0]),FIELDS)
        self.assertEqual(len(members),1)
    def test_duplicate_header_rejected(self):
        data=self.archive(header=FIELDS[:-1]+(FIELDS[0],))
        members,offset=parse_directory(data,0,len(data))
        with self.assertRaisesRegex(ValueError,"header drift"):
            header_from_prefix(data[:offset],members[0])
    def test_unsafe_name_rejected(self):
        data=self.archive("../emissions.csv")
        with self.assertRaisesRegex(ValueError,"unsafe member"):
            parse_directory(data,0,len(data))
    def test_truncated_directory_rejected(self):
        with self.assertRaises(ValueError):
            parse_directory(b"PK",0,2)
    def test_local_central_identity(self):
        data=self.archive()
        members,offset=parse_directory(data,0,len(data))
        members[0]["member"]="other.csv"
        with self.assertRaisesRegex(ValueError,"name mismatch"):
            header_from_prefix(data[:offset],members[0])

if __name__=="__main__":
    print("FACILITYSIGNAL_ECHO_AIR_EMISSIONS_HEADER",json.dumps(probe(),sort_keys=True))
