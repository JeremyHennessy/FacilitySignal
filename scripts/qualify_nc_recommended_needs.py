"""Bounded qualification of NC's DRAFT 2027 SMFP recommended need tables.
No names, individual identifiers, raw PDF or row artifact retained. This is a
proposed planning need, never an authorization, installation or purchasing intent.
"""
import hashlib
import io
import json
import re
import urllib.request
from collections import Counter
from datetime import datetime
from scripts.qualify_nc_licensure_workbooks import NoRedirect

URL="https://info.ncdhhs.gov/dhsr/mfp/pdf/2027/01_RecommendedNeeds2027SMFP%20CON%20Schedule.pdf"
CATALOG="https://info.ncdhhs.gov/dhsr/mfp/needdeterminations.html"
MAX=2*1024*1024
HEADER=("Type","Service Area","Chapter","Table","Need Determination","Certificate of Need Application Due Date","Certificate of Need Beginning Review Date")
ESRD_HEADER=("County","Facility Identification Number","Provider Number","Facility","Facility Station Need Determination")
# Aggregate controls independently transcribed from publisher table screenshots.
# Each value is (chapter, table, source rows, recommended units). Do not sum unlike units.
CONTRACT={
    "Acute Care Beds":("5","5B",8,456),
    "Nursing Home Beds":("9","9D",2,50),
    "Adult Care Home Beds":("10","10D",2,40),
    "Hospice Inpatient Beds":("12","12H",3,11),
    "Fixed Cardiac Cath":("14","14A 3",3,3),
    "Shared Fixed Cardiac Cath":("14","14A 4",1,1),
    "Linear Accelerator":("14","14C 4",5,5),
    "Fixed MRI Scanner":("14","14E 4",5,5),
    "Fixed PET Scanner":("14","14F 3",4,5),
    "Mobile PET Scanner":("14","14F 4",1,1),
}
def require(ok,message):
    if not ok:
        raise ValueError(message)
def clean(value):
    return " ".join(value.split()) if isinstance(value,str) else ""
def row_values(row):
    return tuple(clean(x) for x in row)
def positive(s):
    require(re.fullmatch(r"[1-9][0-9]{0,3}",s) is not None,"NC need quantity domain")
    return int(s)
def draft_date(s):
    try:
        result=datetime.strptime(s,"%B %d, %Y").date()
    except ValueError:
        raise ValueError("NC need date domain") from None
    require(result.year==2027,"NC need planning year")
    return result
def area_table(table):
    require(table and row_values(table[0])==HEADER,"NC need area header")
    counts=Counter(); quantities=Counter(); seen=set(); due_month=Counter(); crossrefs=0
    for raw in table[1:]:
        row=row_values(raw)
        require(len(row)==7,"NC need area row shape")
        typ,area,chapter,table_id,n,due,review=row
        if typ=="ESRD Facility Station Needs":
            require(row==("ESRD Facility Station Needs","See next table","9","8D","","",""),"NC need ESRD reference")
            crossrefs+=1;continue
        require(typ in CONTRACT and area and len(area)<=100,"NC need area domain")
        require((chapter,table_id)==CONTRACT[typ][:2],"NC need chapter/table contract")
        require((typ,area) not in seen,"NC need duplicate area/type")
        seen.add((typ,area))
        d,e=draft_date(due),draft_date(review)
        require(d<e and e.day==1,"NC need review sequence")
        counts[typ]+=1;quantities[typ]+=positive(n);due_month[str(d.month).zfill(2)]+=1
    require(crossrefs==1,"NC need one ESRD reference")
    return counts,quantities,due_month

def dialysis_tables(tables):
    seen_fid=set();seen_provider=set();county_counts=Counter();total=0;footer=None
    rows_per_page=[]
    for idx,table in enumerate(tables):
        require(table and row_values(table[0])==ESRD_HEADER,"NC need dialysis header")
        nrows=0
        for raw in table[1:]:
            row=row_values(raw)
            require(len(row)==5,"NC need dialysis row shape")
            merged=" ".join(x for x in row if x)
            m=re.fullmatch(r"Total ([0-9]+) Facilities ([0-9]+)",merged)
            if m:
                require(idx==len(tables)-1 and footer is None,"NC need dialysis footer location")
                footer=(int(m[1]),int(m[2]));continue
            require(footer is None,"NC need row after footer")
            county,fid,provider,facility,n=row
            require(county and len(county)<=100 and facility and len(facility)<=500,"NC need institutional row domain")
            require(re.fullmatch(r"[0-9]{6}",fid) and re.fullmatch(r"34-[0-9]{4}",provider),"NC need native identity domain")
            require(fid not in seen_fid and provider not in seen_provider,"NC need duplicate native identifier")
            seen_fid.add(fid);seen_provider.add(provider)
            county_counts[county]+=1;total+=positive(n);nrows+=1
        rows_per_page.append(nrows)
    require(footer==(len(seen_fid),total),"NC need dialysis publisher footer reconciliation")
    return {"source_rows":len(seen_fid),"distinct_fid_literals":len(seen_fid),"distinct_provider_number_literals":len(seen_provider),"distinct_county_literals":len(county_counts),"recommended_dialysis_stations":total,"rows_per_page":rows_per_page}

def profile(raw):
    import pdfplumber
    require(0<len(raw)<=MAX and raw.startswith(b"%PDF-"),"NC need PDF boundary")
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        require(len(pdf.pages)==3,"NC need page count")
        tables=[]
        for page in pdf.pages:
            require(0<page.width<2000 and 0<page.height<2000 and len(page.chars)<20000,"NC need page bound")
            found=page.extract_tables()
            require(len(found)==1 and len(found[0])<=100,"NC need table shape")
            tables.append(found[0])
    counts,quantities,months=area_table(tables[0])
    require({k:(counts[k],quantities[k]) for k in counts}=={k:v[2:] for k,v in CONTRACT.items()},"NC need independent area totals")
    dialysis=dialysis_tables(tables[1:])
    require(dialysis["source_rows"]==62 and dialysis["recommended_dialysis_stations"]==433 and dialysis["rows_per_page"]==[47,15],"NC need independent dialysis totals")
    return {"status":"PASS","source_sha256":hashlib.sha256(raw).hexdigest(),"source_bytes":len(raw),"pages":3,
            "area_recommendation_rows":sum(counts.values()),"area_recommendations_by_type":dict(sorted(counts.items())),
            "recommended_units_by_type":dict(sorted(quantities.items())),"application_due_month_counts":dict(sorted(months.items())),
            "dialysis":dialysis,"planning_year":2027,"publication_state":"draft_recommended_not_governor_approved",
            "source_rows_retained":0,"raw_pdf_retained":False,"azure_writes":0,"public_promotion":False,
            "scope":"Published draft need determinations; area/type and dialysis facility recommendation grains distinct. No facility identity equivalence, project approval, current capacity, installed equipment or commercial intent."}

def download():
    opener=urllib.request.build_opener(NoRedirect())
    def request(method):
        return opener.open(urllib.request.Request(URL,method=method,headers={"Accept-Encoding":"identity","User-Agent":"FacilitySignal NC planning source qualification"}),timeout=40)
    def validators(response):
        require(response.status==200 and response.geturl()==URL and response.headers.get("Content-Encoding","identity")=="identity","NC need transport")
        result={k:response.headers.get(k) for k in ("ETag","Last-Modified")}
        require(any(result.values()),"NC need edition validators absent")
        return result
    def head():
        with request("HEAD") as response:
            v=validators(response);n=response.headers.get("Content-Length","")
            require(n.isdigit() and 0<int(n)<=MAX,"NC need declared size")
            return v,int(n)
    before,size=head()
    with request("GET") as response:
        require(validators(response)==before and response.headers.get("Content-Length") in (None,str(size)),"NC need GET edition changed")
        raw=response.read(size+1)
    require(len(raw)==size and head()==(before,size),"NC need bytes or edition drift")
    return raw,before

def main():
    try:
        raw,validators=download()
        result=profile(raw)
        result.update({"url":URL,"catalog":CATALOG,"validators":validators})
        print("FACILITYSIGNAL_NC_RECOMMENDED_NEEDS_QUALIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_NC_RECOMMENDED_NEEDS_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if type(e) is ValueError and str(e).startswith("NC need ") else "",flush=True)
        raise SystemExit(1) from None
if __name__=="__main__":main()
