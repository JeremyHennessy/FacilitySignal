"""Public publisher-only county planning reference; no Azure access or provider linkage."""
import argparse,hashlib,json,re
from pathlib import Path
from scripts import archive_fema_nri_counties as nri
from build_combined import require

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/fema_nri_county_archive_20261130.json"
TERMS="https://www.arcgis.com/sharing/rest/content/items/39485e8035d446a5bff03259508ae355/info/metadata/metadata.xml?format=default&output=html"
ATTRIBUTION="This product uses the Federal Emergency Management Agency’s National Risk Index dataset API or downloadable datasets but is not endorsed by FEMA. The Federal Government or FEMA cannot vouch for the data or analyses derived from these data after the data have been retrieved from the Agency's website(s)."
HAZARDS=[("composite","Overall risk rating"),("AVLN","Avalanche"),("CFLD","Coastal flooding"),("CWAV","Cold wave"),("DRGT","Drought"),("ERQK","Earthquake"),("HAIL","Hail"),("HWAV","Heat wave"),("HRCN","Hurricane"),("ISTM","Ice storm"),("LNDS","Landslide"),("LTNG","Lightning"),("IFLD","Inland flooding"),("SWND","Strong wind"),("TRND","Tornado"),("TSUN","Tsunami"),("VLCN","Volcanic activity"),("WFIR","Wildfire"),("WNTW","Winter weather")]

def encode_reference(rows,source,proof):
    rec=proof["receipt"];s=nri.summarize(rows)
    require(proof["independent_restore"]["status"]=="PASS" and source["identity"]==rec["publisher"]["identity"] and source["sha256"]==rec["source_sha256"] and s==rec["summary"],"public publisher edition parity")
    require(s["stored_rows"]==3232 and s["reported_version_literals"]==["December 2025"],"public reference edition scope")
    fields=["RISK_RATNG"]+[h+"_RISKR" for h in nri.HAZARDS]
    require([x[0] for x in HAZARDS]==["composite"]+nri.HAZARDS,"hazard field order")
    # All rating values are publisher literals; null and empty remain distinct.
    legend=[None]+sorted({r[k] for r in rows for k in fields if r[k] is not None})
    alphabet="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
    require(len(legend)<=len(alphabet) and all(v is None or (isinstance(v,str) and len(v)<=80) for v in legend),"rating literal domain")
    values=[]
    for r in sorted(rows,key=lambda x:x["STCOFIPS"]):
        require(re.fullmatch(r"[A-Z]{2}",r["STATEABBRV"]) and len(r["COUNTY"])<=100,"county label scope")
        values.append([r["STCOFIPS"],r["STATEABBRV"],r["COUNTY"],r["COUNTYTYPE"],"".join(alphabet[legend.index(r[k])] for k in fields)])
    return {"version":1,"scope":"public FEMA county planning ratings only; no facility or property attribution","edition":"December 2025 (v1.20)","source":{"url":nri.LAYER,"catalog":nri.CATALOG,"terms":TERMS,"retrieved_at":source["retrieved_at"],"attributes_sha256":source["identity"]["attributes_sha256"],"attribution":ATTRIBUTION},"hazards":HAZARDS,"rating_alphabet":alphabet[:len(legend)],"rating_literals":legend,"counties":values}

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    require(not args.output.exists(),"public projection already exists")
    rows,source=nri.collect();pack=encode_reference(rows,source,json.loads(PIN.read_text()))
    raw=json.dumps(pack,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()+b"\n"
    args.output.write_bytes(raw)
    print("PUBLIC_COUNTY_REFERENCE",json.dumps({"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"counties":len(pack["counties"]),"hazards":len(pack["hazards"]),"public_publisher_only":True}))
    # Small, explicitly public JSON chunks for exact repository staging.
    for i in range(0,len(raw),6000):print("PUBLIC_COUNTY_CHUNK",json.dumps({"offset":i,"data":raw[i:i+6000].decode("ascii")},ensure_ascii=True,separators=(",",":")))
if __name__=="__main__":main()
