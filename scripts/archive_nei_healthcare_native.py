"""Private FS-180 native 2023 NEI healthcare-sector observation projection.

One exact previously qualified public edition. No person, name, address,
coordinates, agency IDs, FRS/CCN matching, converted amounts, or public rows.
The native reporting period is not semantically qualified; never infer dates.
"""
import argparse,csv,hashlib,io,json,os,re,sqlite3,tempfile,urllib.request,zipfile
from collections import Counter
from contextlib import closing
from decimal import Decimal, InvalidOperation
from pathlib import Path
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts.archive_epa_frs_institutional import EXCLUDED,STATES

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/nei_facility_native_domain_qualification_20261201.json"
KEY="epa-nei-2023-native-healthcare"
URL="https://gaftp.epa.gov/air/nei/2023/data_summaries/eis_report_38234_2023NEI_facility_summary_21jul2026.zip"
DIGEST="b938b10ecb83acfac37ebefc1a4d86b383144ee6f473cd0902d6b0343d6cffcd"
VALIDATORS={"Content-Length":"38731408","ETag":'"24efe90-657326a982007"',"Last-Modified":"Wed, 22 Jul 2026 12:38:28 GMT"}
MEMBERS={"criteria_38234.txt":(367,733,0x001e8042,8),"emis_sum_fac_38234.csv":(38730755,708591111,0x3890de63,8)}
CRITERIA_SHA="42cfb4c4c854db6388e3badaef7d9d59a7f26a1f4701ac04ac3cba9e3ebf5af6"
EXPECTED={"621":7119,"622":35677,"623":5665,"624":2072}
TOTAL=2552662
MAX_SELECTED=60000
FIELDS=("source_ordinal","eis_facility_id","native_naics","reported_postal_abbreviation","native_pollutant_code","native_amount","native_unit","native_period_literal","period_state","numeric_state")
SELECT="SELECT "+",".join(FIELDS)+" FROM observations ORDER BY source_ordinal"
REQUIRED={"eis facility id","primary naics code","postal abbreviation","pollutant code","total emissions","emissions uom","reporting period","company name","site name","address"}
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ValueError("NEI private unexpected redirect")
def pin():
    p=json.loads(PIN.read_text())["result"];m=p["members"][0]
    require(p["sha256"]==DIGEST and p["publisher_url"]==URL and p["validators"]==VALIDATORS and p["rows"]==TOTAL and len(p["members"])==1,"NEI private prior evidence mismatch")
    require(m["member"]=="emis_sum_fac_38234.csv" and m["rows"]==TOTAL and m["semantic_profile"]["sector_62_subsector_counts"]==EXPECTED,"NEI private prior sector scope")
    require(REQUIRED<=set(m["header"]) and len(m["header"])==len(set(m["header"])),"NEI private pinned header")
    return m["header"]
def download():
    opener=urllib.request.build_opener(NoRedirect())
    def req(method):
        return opener.open(urllib.request.Request(URL,method=method,headers={"Accept-Encoding":"identity","User-Agent":"FacilitySignal exact edition private NEI research"}),timeout=90)
    def check(r,head):
        require(r.status==200 and r.geturl()==URL and r.headers.get("Content-Encoding","identity").lower()=="identity","NEI private transport")
        require(all(r.headers.get(k)==v for k,v in VALIDATORS.items() if k!="Content-Length"),"NEI private source drift")
        require(r.headers.get("Content-Length") in ((VALIDATORS["Content-Length"],) if head else (None,VALIDATORS["Content-Length"])),"NEI private declared length")
    with req("HEAD") as r:check(r,True)
    with req("GET") as r:
        check(r,False);raw=r.read(int(VALIDATORS["Content-Length"])+1)
    require(len(raw)==int(VALIDATORS["Content-Length"]) and hashlib.sha256(raw).hexdigest()==DIGEST,"NEI private exact compressed bytes")
    with req("HEAD") as r:check(r,True)
    return raw
def literal(s,limit):
    return isinstance(s,str) and 0<len(s)<=limit and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 ._()/+-]*",s) is not None
def numeric(s):
    if not isinstance(s,str) or len(s)>100 or not re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][+-]?[0-9]{1,3})?",s):return None
    try:
        n=Decimal(s)
        return ("zero" if n==0 else "positive") if n.is_finite() and n>=0 else None
    except InvalidOperation:return None
def validate_selected(row):
    ordinal,eis,naics,state,pollutant,amount,unit,period,ps,ns=row
    require(type(ordinal) is int and ordinal>0 and re.fullmatch(r"[0-9]{1,24}",eis) is not None and re.fullmatch(r"62[1-3][0-9]{3}",naics) is not None,"NEI private selected identity")
    require(state=="" or state in STATES,"NEI private postal domain")
    require(literal(pollutant,100) and numeric(amount)==ns and ns in ("zero","positive") and unit in ("LB","TON"),"NEI private selected measure")
    require((ps=="unqualified_literal" and literal(period,100)) or (ps in ("missing","unqualified_omitted") and period==""),"NEI private period state")
def row_digest(h,row):
    h.update(json.dumps(list(row),ensure_ascii=True,separators=(",",":")).encode()+b"\n")
def make_schema(db):
    db.execute("CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,eis_facility_id TEXT NOT NULL,native_naics TEXT NOT NULL,reported_postal_abbreviation TEXT NOT NULL,native_pollutant_code TEXT NOT NULL,native_amount TEXT NOT NULL,native_unit TEXT NOT NULL,native_period_literal TEXT NOT NULL,period_state TEXT NOT NULL,numeric_state TEXT NOT NULL)")
def summary(rows):
    h=hashlib.sha256();n=0;ids=set();sectors=Counter();units=Counter();periods=Counter();states=Counter();last=0
    for row in rows:
        validate_selected(row);require(row[0]>last,"NEI private source ordinal ordering");last=row[0];n+=1
        require(n<=MAX_SELECTED,"NEI private retained bound")
        ids.add(row[1]);sectors[row[2][:3]]+=1;units[row[6]]+=1;periods[row[8]]+=1;states[row[9]]+=1;row_digest(h,row)
    return {"stored_rows":n,"distinct_native_eis_literals":len(ids),"retained_sector_counts":dict(sectors),"native_unit_counts":dict(units),"period_states":dict(periods),"numeric_states":dict(states),"selected_stream_sha256":h.hexdigest()}
def scan(reader,header,db,expected_total=TOTAL,expected_sectors=EXPECTED):
    require(tuple(next(reader,()))==tuple(header) and REQUIRED<=set(header),"NEI private exact ordered schema")
    idx={k:header.index(k) for k in REQUIRED};dispositions=Counter();sectors=Counter();n=0;selected=0
    for n,values in enumerate(reader,1):
        require(n<=expected_total and len(values)==len(header),"NEI private source row bound/shape")
        get=lambda k:values[idx[k]].strip()
        naics=get("primary naics code")
        if not re.fullmatch(r"62[1-4][0-9]{3}",naics):dispositions["outside_sector_62"]+=1;continue
        sectors[naics[:3]]+=1
        if naics.startswith("624"):dispositions["social_assistance_excluded"]+=1;continue
        if EXCLUDED.search(" ".join(get(k) for k in ("company name","site name","address"))):
            dispositions["sensitive_location_text_excluded"]+=1;continue
        eis,pollutant,amount,unit,period,state=(get(k) for k in ("eis facility id","pollutant code","total emissions","emissions uom","reporting period","postal abbreviation"))
        ns=numeric(amount)
        if not re.fullmatch(r"[0-9]{1,24}",eis) or not literal(pollutant,100) or ns is None or unit not in ("LB","TON"):
            dispositions["unqualified_selected_scalar"]+=1;continue
        ps="missing" if not period else "unqualified_literal" if literal(period,100) else "unqualified_omitted"
        row=(n,eis,naics,state if state in STATES else "",pollutant,amount,unit,period if ps=="unqualified_literal" else "",ps,ns)
        validate_selected(row);selected+=1;require(selected<=MAX_SELECTED,"NEI private retained bound")
        db.execute("INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?)",row);dispositions["retained"]+=1
    require(n==expected_total and dict(sectors)==expected_sectors and sum(dispositions.values())==n,"NEI private reconciliation against prior publisher evidence")
    db.commit();s=summary(db.execute(SELECT));require(s["stored_rows"]==selected and selected>0,"NEI private selected count")
    return {**s,"source_rows_screened":n,"source_sector_62_counts":dict(sectors),"dispositions":dict(dispositions),"confirmed_facility_links":0,"confirmed_property_links":0,"confirmed_risk_or_exposure":0,"public_promotion":False,"scope":"2023 NEI public facility-pollutant source observations, NAICS 621–623 screen. Native EIS ID is not a CMS/FRS or property identity. Native amount/unit preserved without conversion or aggregation; native reporting period unqualified, no interpreted dates or current emissions. No names, addresses, coordinates, agency IDs, or installation claims."}
def project(raw,out):
    header=pin()
    require(not out.exists(),"NEI private output exists")
    with zipfile.ZipFile(io.BytesIO(raw)) as z,closing(sqlite3.connect(out)) as db:
        require({m.filename:(m.compress_size,m.file_size,m.CRC,m.compress_type) for m in z.infolist()}==MEMBERS and len(z.infolist())==2 and all(not m.flag_bits&1 and not m.is_dir() for m in z.infolist()),"NEI private exact ZIP directory")
        criteria=z.read("criteria_38234.txt")
        require(len(criteria)==733 and hashlib.sha256(criteria).hexdigest()==CRITERIA_SHA,"NEI private criteria digest")
        make_schema(db)
        with z.open("emis_sum_fac_38234.csv") as f,io.TextIOWrapper(f,encoding="utf-8-sig",newline="") as stream:
            s=scan(csv.reader(stream,strict=True),header,db)
        check_integrity(db)
    return s
def recover(path,s):
    with closing(readonly(path)) as db:
        check_integrity(db);require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations"},"NEI private recovery schema")
        require(tuple(r[1] for r in db.execute("PRAGMA table_info(observations)"))==FIELDS,"NEI private recovery fields")
        actual=summary(db.execute(SELECT));require(all(s[k]==v for k,v in actual.items()),"NEI private recovery reconciliation")
        return actual["stored_rows"]
def run(store,national,root):
    raw=download();out=root/"projection.sqlite3";s=project(raw,out);del raw
    require(recover(out,s)==s["stored_rows"],"NEI private local recovery")
    identity={"publisher_url":URL,"public_edition_sha256":DIGEST,"validators":VALIDATORS,"inventory_year":2023,"criteria_sha256":CRITERIA_SHA,"header":pin(),"source_scope":"native selected healthcare source observations","projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    meta={"kind":"epa_nei_2023_native_healthcare_projection","sha256":digest,"identity":identity,"documentation":"https://www.epa.gov/air-emissions-inventories/2023-nei-supporting-data-and-summaries","semantic_documentation":"https://gaftp.epa.gov/Air/nei/2023/doc/TSD/where-can-i-obtain-the-2023-nei-data.html"}
    rec=storage.existing(store,KEY,digest)
    if rec:require(rec["publisher"]==meta and rec["summary"]==s,"NEI private prior receipt mismatch")
    else:rec=storage.publish(store,KEY,meta,out,{"publisher":meta,"summary":s,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False},root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for f in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,restored/f["path"])
    audit=json.loads((restored/"audit.json").read_text());db=restored/"projection.sqlite3"
    require(audit["publisher"]==meta and audit["summary"]==s and audit["projection_sha256"]==sha(db),"NEI private recovered audit mismatch")
    count=recover(db,s);ext.unchanged(store,national)
    return {"status":"PASS","receipt":rec,"independent_restore":{"status":"PASS","checksum_files":2,"restored_rows":count,"sqlite_integrity":"passed","public_promotion":False}}
def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"NEI private receipt exists");archive.run_key(os.environ);os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="nei-native-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_NEI_NATIVE_PRIVATE_VERIFIED",json.dumps(result,sort_keys=True))
    except Exception as e:
        print("FACILITYSIGNAL_NEI_NATIVE_PRIVATE_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if isinstance(e,ValueError) and str(e).startswith("NEI private ") else "",flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
