"""Range-only worksheet dimension diagnostics; never retrieve whole workbook or rows."""
import hashlib
import io
import json
import re
import struct
import urllib.error
import urllib.request
import zipfile
import zlib
from pathlib import PurePosixPath
from openpyxl.utils.cell import range_boundaries
from scripts import probe_wa_nursing_capital_workbook as p

SUFFIX=131072
PREFIX=32768
MAX_XML=65536
MAX_EXTRA=4096
SHEET=re.compile(r"xl/worksheets/sheet[1-9][0-9]*\.xml")
DIMENSION=re.compile(rb'<(?:[A-Za-z0-9_]+:)?dimension\b[^>]{0,512}\bref=["\x27]([A-Z]{1,3}[1-9][0-9]{0,6}(?::[A-Z]{1,3}[1-9][0-9]{0,6})?)["\x27][^>]{0,512}>')

class Reader:
    def __init__(self):
        self.opener=urllib.request.build_opener(p.NoRedirect())
        self.bytes=0
        self.ranges=0
    def request(self,method,headers):
        return self.opener.open(urllib.request.Request(p.URL,method=method,headers={"Accept-Encoding":"identity",**headers}),timeout=25)
    def head(self):
        with self.request("HEAD",{}) as resp:
            if resp.geturl()!=p.URL or resp.status!=200 or resp.headers.get_content_type()!="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
                raise p.ContractError("head_contract")
            pin=p.headers_pin(resp.headers)
            p.check_exact_edition(pin)
            return pin
    def read(self,start,length):
        if not 0<=start<p.MAX_BYTES or not 0<length<=SUFFIX or start+length>p.MAX_BYTES or self.ranges>=1+2*p.MAX_SHEETS:
            raise p.ContractError("range_bound")
        end=start+length-1
        with self.request("GET",{"Range":f"bytes={start}-{end}"}) as resp:
            if resp.geturl()!=p.URL or resp.status!=206 or resp.headers.get("Content-Range")!=f"bytes {start}-{end}/{p.MAX_BYTES}" or resp.headers.get("Content-Encoding") not in (None,"identity"):
                raise p.ContractError("range_transport")
            etag=resp.headers.get("ETag")
            modified=resp.headers.get("Last-Modified")
            if not etag or not modified or hashlib.sha256(etag.encode()).hexdigest()!=p.PIN_ETAG_SHA256 or hashlib.sha256(modified.encode()).hexdigest()!=p.PIN_MODIFIED_SHA256:
                raise p.ContractError("range_edition")
            if resp.headers.get("Content-Length") not in (None,str(length)):
                raise p.ContractError("range_length")
            raw=resp.read(length+1)
        if len(raw)!=length:
            raise p.ContractError("range_length")
        self.bytes+=length
        self.ranges+=1
        return raw

def inventory(suffix,total,exact=True):
    if not suffix or len(suffix)>SUFFIX or len(suffix)>total:
        raise p.ContractError("suffix_bound")
    # The prefix is zero-filled locally; zipfile is used ONLY for central metadata,
    # never to open members in this synthetic view.
    sparse=bytearray(total)
    sparse[-len(suffix):]=suffix
    try:
        with zipfile.ZipFile(io.BytesIO(sparse)) as z:
            members=z.infolist()
    except (zipfile.BadZipFile,ValueError):
        raise p.ContractError("central_directory") from None
    paths=[m.filename for m in members]
    if len(set(paths))!=len(paths) or not members or len(members)>300:
        raise p.ContractError("central_inventory")
    if exact and (len(members)!=p.PIN_ARCHIVE_MEMBERS or sum(m.file_size for m in members)!=p.MAX_EXPANDED or sum(m.compress_size for m in members)!=p.PIN_COMPRESSED_MEMBER_BYTES):
        raise p.ContractError("exact_zip_inventory")
    for m in members:
        path=PurePosixPath(m.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in m.filename or m.flag_bits&1 or m.filename.lower().endswith((".bin",".exe",".vba")) or m.filename.startswith("xl/externalLinks/"):
            raise p.ContractError("unsafe_member")
    sheets=sorted((m for m in members if SHEET.fullmatch(m.filename)),key=lambda m:int(re.search(r"sheet(\d+)",m.filename).group(1)))
    if not 1<=len(sheets)<=p.MAX_SHEETS:
        raise p.ContractError("sheet_scope")
    return sheets

def dimension(xml):
    # Only accept a declaration before sheetData. No names or row values emitted.
    boundary=re.search(rb"<(?:[A-Za-z0-9_]+:)?sheetData\b",xml)
    head=xml[:boundary.start()] if boundary else xml
    matches=DIMENSION.findall(head)
    if len(matches)>1:
        raise p.ContractError("duplicate_dimension")
    if not matches:
        if boundary:
            return {"declaration":"absent_before_sheet_data"}
        raise p.ContractError("dimension_prefix_incomplete")
    ref=matches[0].decode("ascii")
    a,b,c,d=range_boundaries(ref)
    if not all(type(x) is int for x in (a,b,c,d)) or not 1<=a<=c<=16384 or not 1<=b<=d<=1048576:
        raise p.ContractError("dimension_domain")
    return {"declaration":"present","min_row":b,"max_row":d,"min_column":a,"max_column":c,
            "original_row_bound_exceeded":d>p.MAX_ROWS,"original_column_bound_exceeded":c>p.MAX_COLS}

def inspect_member(read,m):
    raw=read(m.header_offset,30)
    if len(raw)!=30:
        raise p.ContractError("local_header")
    sig,version,flags,method,mt,md,crc,cs,us,nlen,xlen=struct.unpack("<I5H3I2H",raw)
    if sig!=0x04034b50 or flags!=m.flag_bits or flags&1 or method!=m.compress_type or method not in (0,8) or not 0<nlen<=MAX_EXTRA or nlen+xlen>MAX_EXTRA:
        raise p.ContractError("local_header")
    length=min(PREFIX,m.compress_size)
    if length<=0:
        raise p.ContractError("empty_sheet")
    prefix=read(m.header_offset+30,nlen+xlen+length)
    if prefix[:nlen]!=m.filename.encode("ascii"):
        raise p.ContractError("local_name")
    body=prefix[nlen+xlen:]
    try:
        xml=body[:MAX_XML] if method==0 else zlib.decompressobj(-15).decompress(body,MAX_XML)
    except zlib.error:
        raise p.ContractError("deflate_prefix") from None
    return dimension(xml)

def run():
    reader=Reader()
    before=reader.head()
    suffix=reader.read(p.MAX_BYTES-SUFFIX,SUFFIX)
    sheets=inventory(suffix,p.MAX_BYTES)
    result=[]
    for i,m in enumerate(sheets,1):
        result.append({"ordinal":i,**inspect_member(reader.read,m)})
    if reader.head()!=before:
        raise p.ContractError("edition_changed")
    return {"status":"PASS_DIMENSION_DIAGNOSTIC_ONLY","worksheet_count":len(result),"worksheets":result,
            "range_requests":reader.ranges,"range_bytes":reader.bytes,"full_workbook_downloads":0,
            "suffix_sha256":hashlib.sha256(suffix).hexdigest(),"retained_rows":0,"retained_values":0,
            "azure_writes":0,"confirmed_property_links":0,"public_promotion":False}

def main():
    try:
        print(json.dumps(run(),sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code}))
        return 1
    except Exception as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc,p.ContractError) else "transport_or_parse"}))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
