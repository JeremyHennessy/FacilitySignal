"""FS-180 public facility-pollutant summary, bounded structural qualification.
No private input, no row values retained or published; no retries or redirects.
"""
import csv, hashlib, io, json, re, stat, urllib.request, zipfile
from collections import Counter
from decimal import Decimal, InvalidOperation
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

# Exact public structural evidence 46577246154; no new archive writes.
EDITION_SHA256="b938b10ecb83acfac37ebefc1a4d86b383144ee6f473cd0902d6b0343d6cffcd"
SEMANTIC_FIELDS=("eis facility id","program system code","agency facility id","tri facility id","primary naics code","facility source type","reporting period","pollutant code","total emissions","emissions uom")
SAFE_UNITS={"TON","TONS","LB","LBS","POUND","POUNDS","KG","KILOGRAM","KILOGRAMS","G","GRAM","GRAMS","MG","UG","SHORT TON","SHORT TONS","METRIC TON","METRIC TONS","Ton","Tons","Pound","Pounds","tons","pounds","lb","lbs","kg","g"}
class SemanticProfile:
    def __init__(self,header):
        require(all(k in header for k in SEMANTIC_FIELDS),"NEI semantic schema")
        self.idx={k:header.index(k) for k in SEMANTIC_FIELDS}
        self.units=Counter();self.values=Counter();self.periods=Counter()
        self.sectors=Counter();self.health_units=Counter();self.health_values=Counter()
        self.health_eis=set();self.health_ids=Counter();self.health_rows=0;self.rows=0
    def add(self,row):
        get=lambda k:row[self.idx[k]].strip()
        self.rows+=1
        unit=get("emissions uom")
        unit_state=unit if unit in SAFE_UNITS else "missing" if not unit else "other_unqualified_literal"
        self.units[unit_state]+=1
        amount=get("total emissions")
        if not amount: state="missing"
        elif len(amount)>100 or not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?",amount):state="non_numeric_or_unqualified"
        else:
            try:
                n=Decimal(amount)
                state="negative" if n<0 else "zero" if n==0 else "positive"
            except InvalidOperation:state="non_numeric_or_unqualified"
        self.values[state]+=1
        period=get("reporting period")
        self.periods[period if period in {"2023","2023 Annual","Annual","ANNUAL"} else "missing" if not period else "other_unqualified_literal"]+=1
        naics=get("primary naics code")
        if re.fullmatch(r"62[1-4]\d{3}",naics):
            self.health_rows+=1;self.sectors[naics[:3]]+=1
            self.health_units[unit_state]+=1;self.health_values[state]+=1
            eis=get("eis facility id")
            if re.fullmatch(r"\d{1,24}",eis):
                self.health_eis.add(eis)
                require(len(self.health_eis)<=100000,"NEI healthcare EIS bound")
                self.health_ids["numeric_eis_literal_rows"]+=1
            else:self.health_ids["missing_or_unqualified_eis_rows"]+=1
            for k in ("program system code","agency facility id","tri facility id","facility source type","pollutant code"):
                self.health_ids[k+"_present_rows"]+=bool(get(k))
    def result(self):
        require(sum(self.units.values())==sum(self.values.values())==sum(self.periods.values())==self.rows,"NEI semantic count reconciliation")
        require(sum(self.sectors.values())==sum(self.health_units.values())==sum(self.health_values.values())==self.health_rows,"NEI sector count reconciliation")
        return {"rows_profiled":self.rows,"native_unit_counts":dict(self.units),"numeric_value_states":dict(self.values),"reporting_period_states":dict(self.periods),"sector_62_candidate_rows":self.health_rows,"sector_62_subsector_counts":dict(self.sectors),"sector_62_unit_counts":dict(self.health_units),"sector_62_numeric_value_states":dict(self.health_values),"sector_62_distinct_numeric_eis_literals":len(self.health_eis),"sector_62_identifier_presence":dict(self.health_ids),"confirmed_facility_links":0,"scope":"Aggregate native-domain profiling only. NAICS 621-624 is a sector screen (624 social assistance), not proof of healthcare physical site. No emission totals, identity rows, names or addresses retained. Unqualified units never converted."}

def semantic_selftest():
    p=SemanticProfile(SEMANTIC_FIELDS)
    p.add(["001","P","A","","622110","fixture","2023","X","1.5","TON"])
    p.add(["001","P","A","","622110","fixture","2023","X","-1","LB"])
    p.add(["002","","","","624110","","2023","X","","unknown literal"])
    p.add(["003","","","","111110","","2023","X","0","TON"])
    v=p.result()
    require(v["rows_profiled"]==4 and v["sector_62_candidate_rows"]==3 and v["sector_62_distinct_numeric_eis_literals"]==2,"NEI semantic selftest counts")
    require(v["sector_62_numeric_value_states"]=={"positive":1,"negative":1,"missing":1},"NEI semantic selftest numeric")
    require(v["sector_62_unit_counts"]["other_unqualified_literal"]==1 and "001" not in json.dumps(v),"NEI semantic selftest privacy")

def inspect(raw, expected=None, semantic=False):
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
                profile=SemanticProfile(header) if semantic else None
                count=0
                missing=[0]*len(header)
                for row in reader:
                    require(len(row)==len(header),"NEI row width")
                    count+=1
                    require(count<=MAX_ROWS,"NEI row bound")
                    for i,v in enumerate(row):
                        if not v.strip(): missing[i]+=1
                    if profile is not None:profile.add(row)
                require(count>0,"NEI empty CSV")
                result.append({"member":m.filename,"uncompressed_bytes":m.file_size,"rows":count,"header":header,"blank_cells_by_column":missing,"zip_crc32":format(m.CRC,"08x"),**({"semantic_profile":profile.result()} if profile is not None else {})})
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
    require(hashlib.sha256(raw).hexdigest()==EDITION_SHA256,"NEI previously qualified compressed digest drift")
    return {**inspect(raw,EDITION_MEMBERS,semantic=True),"publisher_url":URL,"validators":before,"status":"STRUCTURAL_PASS","semantic_qualification":"aggregate_domain_profile_only","reuse_review":"pending"}

if __name__=="__main__":
    semantic_selftest()
    print("FACILITYSIGNAL_NEI_FACILITY_QUALIFICATION",json.dumps(fetch(),sort_keys=True))
