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

# These are bounded candidate label grammars, not a claim that any label occurs.
# WAC 388-96-915/916 and DSHS's 2026 cost-report listing distinguish
# allowable area and renovation-adjusted age from physical measurements.
# Keep raw, allowable, adjusted and per-bed values separate.
import re
NATIVE_LABELS = {
    "institution_name_candidate": r"(?:nursing (?:facility|home)|facility|provider)(?: name| legal name| dba| \(name\))?",
    "medicaid_vendor_candidate": r"(?:medicaid )?vendor(?: number| no\.?| id| #| num)?",
    "cost_report_year_candidate": r"(?:cost report|reporting|calendar|rate) year|(?:cost report|rate) (?:period|date|effective date)",
    "licensed_beds_candidate": r"(?:number of |total |# of )?licensed beds|licensed bed (?:count|capacity)",
    "bed_count_unspecified_candidate": r"(?:number of |total |# of )?beds|bed count",
    "facility_age_unspecified_candidate": r"(?:average |actual |current |prior |previous )?(?:facility |building )?age(?: \(years\)| years| \(yrs\)| yrs)?",
    "reimbursement_adjusted_age_candidate": r"(?:adjusted|depreciated|weighted average|renovation-adjusted|new adjusted|final adjusted) (?:facility |building )?age(?: \(years\)| years| \(yrs\)| yrs)?",
    "reported_area_candidate": r"(?:reported|actual|gross|total) (?:facility |building )?(?:square footage|square feet|sq\.? ft\.?|sqft|sf)",
    "allowable_area_candidate": r"(?:allowable|adjusted|eligible|reimbursable) (?:facility |building )?(?:square footage|square feet|sq\.? ft\.?|sqft|sf)",
    "unallowable_area_candidate": r"(?:unallowable|nonallowable|non-allowable|excluded) (?:facility |building )?(?:square footage|square feet|sq\.? ft\.?|sqft|sf)",
    "area_unspecified_candidate": r"(?:facility |building )?(?:square footage|square feet|sq\.? ft\.?|sqft|sf)",
    "area_per_bed_candidate": r"(?:allowable |adjusted |reported |actual )?(?:square footage|square feet|sq\.? ft\.?|sqft|sf) (?:per|/) (?:licensed )?bed",
    "renovation_cost_candidate": r"(?:total |allowable |reported )?(?:renovation|remodel|replacement) (?:cost|costs|amount)(?: \(\$\))?",
    "replacement_bed_equivalent_candidate": r"(?:new )?(?:replacement bed equivalents|equivalent replacement beds|equivalent number of new replacement beds)",
}
def native_label(value):
    norm = " ".join(value.casefold().split())
    matches = [key for key, pattern in NATIVE_LABELS.items() if re.fullmatch(pattern, norm)]
    if len(matches) > 1:
        raise p.ContractError("ambiguous_native_label")
    return matches[0] if matches else None

# Closed, non-identifying field-domain diagnostics. Never return source tokens
# outside this fixed vocabulary, order, literal digits, or hashes of unknown text.
HEADER_DOMAIN_TOKENS = frozenset("""
    adjusted adj age ages average avg weighted renovation renovations remodel
    capital cost costs facility facilities fac nursing home name provider
    vendor medicaid number no num id license licensed beds bed capacity
    square sq footage feet foot ft sf sqft total gross actual allowable
    unallowable nonallowable excluded exclusion exclusions reimbursable
    eligible reported per prior previous new old current final effective date
    year years yr yrs fy cy report reporting rate rates replacement equivalent
    equivalents depreciation depreciated construction built original base
    acres area building bldg calculated calculation calc fiscal calendar
    dshs nf reimbursement formula max maximum minimum limit factor
""".split())

def header_domain(value):
    tokens = re.findall(r"[a-z]+|[0-9]+", value.casefold())
    return {
        "known_tokens": sorted(set(tokens) & HEADER_DOMAIN_TOKENS),
        "unknown_token_count": sum(t not in HEADER_DOMAIN_TOKENS and not t.isdecimal() for t in tokens),
        "numeric_token_count": sum(t.isdecimal() for t in tokens),
        "has_slash": "/" in value,
        "has_parentheses": "(" in value or ")" in value,
        "has_percent": "%" in value,
    }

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
            recognized=p.label(value)
            candidate=native_label(value)
            cell={"column":len(cells)+1,"recognized_category":recognized,"native_candidate_category":candidate}
            if recognized is None and candidate is None:
                cell["unclassified_domain"]=header_domain(value)
            cells.append(cell)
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
            "native_candidates":sum(x["native_candidate_category"] is not None for x in cells),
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
