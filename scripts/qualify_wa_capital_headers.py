"""Exact-edition range-only first-row header classification; no data rows emitted."""
import hashlib
import io
import json
import struct
import urllib.error
import xml.etree.ElementTree as ET
import zipfile
import zlib
from scripts import probe_wa_nursing_capital_workbook as p
from scripts import diagnose_wa_capital_dimensions as d

N="{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
MAX_SHARED=131072
MAX_SHARED_XML=262144
EXPECTED_SUFFIX="2055cfb2fe209134feb5edf26cac5fd790ad50069ab98c77fde91dc7b4c555e9"

def member_bytes(reader,m,limit):
    header=reader.read(m.header_offset,30)
    sig,version,flags,method,mt,md,crc,cs,us,nlen,xlen=struct.unpack("<I5H3I2H",header)
    if sig!=0x04034b50 or flags!=m.flag_bits or flags&1 or method!=m.compress_type or method not in (0,8) or not 0<nlen<=d.MAX_EXTRA or nlen+xlen>d.MAX_EXTRA:
        raise p.ContractError("local_header")
    length=min(limit,m.compress_size)
    if length<=0 or nlen+xlen+length>d.SUFFIX:
        raise p.ContractError("member_range_bound")
    raw=reader.read(m.header_offset+30,nlen+xlen+length)
    if raw[:nlen]!=m.filename.encode("ascii"):
        raise p.ContractError("local_name")
    return raw[nlen+xlen:]

def shared_strings(raw,m):
    if len(raw)!=m.compress_size or not 0<m.file_size<=MAX_SHARED_XML:
        raise p.ContractError("shared_string_bound")
    if m.compress_type==0:
        xml=raw
    else:
        z=zlib.decompressobj(-15)
        xml=z.decompress(raw,MAX_SHARED_XML+1)
        if not z.eof or z.unused_data or z.unconsumed_tail:
            raise p.ContractError("shared_string_deflate")
    if len(xml)!=m.file_size or zlib.crc32(xml)!=m.CRC:
        raise p.ContractError("shared_string_integrity")
    root=ET.fromstring(xml)
    if root.tag!=N+"sst" or len(root)>2000:
        raise p.ContractError("shared_string_domain")
    return ["".join(t.text or "" for t in si.iter(N+"t")) for si in root if si.tag==N+"si"]

def classify(prefix,strings):
    parser=ET.XMLPullParser(events=("start","end"))
    # A compressed prefix is intentionally incomplete XML. Only the first nine
    # completed cells of row 1 may contribute; no later cells are emitted.
    parser.feed(prefix)
    cells=[]
    current=None
    for event,el in parser.read_events():
        if event=="start" and el.tag==N+"row":
            if current is not None or el.get("r")!="1":
                break
            current=1
        if event=="end" and el.tag==N+"c" and current==1:
            expected=chr(65+len(cells))+"1"
            if el.get("r")!=expected or el.find(N+"f") is not None:
                raise p.ContractError("header_coordinate_or_formula")
            kind=el.get("t","n")
            v=el.findtext(N+"v")
            if kind=="s" and v is not None and v.isdecimal() and int(v)<len(strings):
                value=strings[int(v)]
            elif kind=="inlineStr":
                value="".join(t.text or "" for t in el.iter(N+"t"))
            else:
                raise p.ContractError("header_type")
            if not 0<len(value)<=512:
                raise p.ContractError("header_value_bound")
            normalized=" ".join(value.casefold().split())
            cells.append({"column":len(cells)+1,"recognized_category":p.label(value),
                          "normalized_sha256":hashlib.sha256(normalized.encode()).hexdigest()})
            if len(cells)==9:
                return cells
    raise p.ContractError("header_prefix_incomplete")

def run():
    reader=d.Reader()
    before=reader.head()
    suffix=reader.read(p.MAX_BYTES-d.SUFFIX,d.SUFFIX)
    if hashlib.sha256(suffix).hexdigest()!=EXPECTED_SUFFIX:
        raise p.ContractError("suffix_digest")
    sheets=d.inventory(suffix,p.MAX_BYTES)
    if len(sheets)!=1:
        raise p.ContractError("sheet_scope")
    sparse=bytearray(p.MAX_BYTES)
    sparse[-len(suffix):]=suffix
    with zipfile.ZipFile(io.BytesIO(sparse)) as z:
        shared=z.getinfo("xl/sharedStrings.xml")
    if not 0<shared.compress_size<=MAX_SHARED-d.MAX_EXTRA:
        raise p.ContractError("shared_string_compressed_bound")
    strings=shared_strings(member_bytes(reader,shared,shared.compress_size),shared)
    m=sheets[0]
    body=member_bytes(reader,m,d.PREFIX)
    xml=body[:d.MAX_XML] if m.compress_type==0 else zlib.decompressobj(-15).decompress(body,d.MAX_XML)
    cells=classify(xml,strings)
    if reader.head()!=before:
        raise p.ContractError("edition_changed")
    return {"status":"PASS_HEADER_CLASSIFICATION_ONLY","headers":cells,
            "recognized":sum(x["recognized_category"] is not None for x in cells),
            "range_requests":reader.ranges,"range_bytes":reader.bytes,
            "full_workbook_downloads":0,"retained_source_rows":0,
            "retained_literal_values":0,"azure_writes":0,"public_promotion":False,
            "confirmed_property_links":0}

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
