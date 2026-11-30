"""Read-only exact county membership reconciliation for separately pinned geography archives.

Aggregate evidence only: no provider-level join file, FEMA score or property claim.
"""
import argparse
import json
import os
import re
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
import azure_national_archive as archive
from build_combined import require, readonly, check_integrity
from scripts import audit_azure_archive_inventory as audit, azure_verified_extension as ext, azure_source_archive as storage

CENSUS="census-hospital-range-geography-candidates"
FEMA="fema-nri-county-context"

def reconcile(census,fema):
    require(len(census)>0 and len(fema)>0,"empty geography input")
    require(all(isinstance(x,str) and re.fullmatch(r"[0-9]{5}",x) for x in fema)
            and len(set(fema))==len(fema),"FEMA county key domain")
    county_set=set(fema);seen=set();states=Counter();matched=set();missing=set()
    for ordinal,state,ccn,indicator,kind,county,tract in census:
        require(type(ordinal) is int and ordinal>0 and (state,ccn) not in seen,"duplicate provider outcome")
        seen.add((state,ccn))
        require((county is None)==(tract is None),"geography pair")
        if county is None:
            states["unresolved_geography"]+=1
            continue
        require(indicator=="Match" and kind=="Exact" and isinstance(county,str) and
                re.fullmatch(r"[0-9]{5}",county) and isinstance(tract,str) and
                re.fullmatch(r"[0-9]{11}",tract) and tract.startswith(county),"candidate domain")
        if county in county_set:
            states["candidate_county_present_in_fema"]+=1;matched.add(county)
        else:
            states["candidate_county_absent_from_fema"]+=1;missing.add(county)
    keys=("unresolved_geography","candidate_county_present_in_fema","candidate_county_absent_from_fema")
    result={k:states[k] for k in keys}
    require(sum(result.values())==len(census),"membership partition")
    return {"hospital_source_outcomes":len(census),"fema_county_records":len(fema),
            "dispositions":result,"distinct_matched_counties":len(matched),
            "distinct_unmatched_candidate_counties":len(missing),"qualified_building_links":0,
            "property_risk_attributions":0,"retained_provider_join_rows":0,"public_promotion":False,
            "scope":"Exact membership of corroborated Census address-range county candidates in pinned FEMA county projection only. Not facility location, exposure, hazard score attribution, loss estimate or property identity."}

def recover(store,national,pin,root):
    name=storage.prefix_for(pin["key"],pin["source_sha256"])+"/complete.json"
    receipt,digest,head=ext.read_small(store,name)
    audit.source_matches(receipt,pin,national)
    root.mkdir(mode=0o700)
    for f in receipt["files"]:
        ext.fetch_verified(store,receipt["payload_prefix"]+"/"+f["path"],f,root/f["path"])
    require(ext.read_small(store,name,digest)[2]==head,"receipt changed")
    return receipt,root/"projection.sqlite3"

def run(store,root):
    ledger=json.loads(audit.LEDGER.read_text());audit.totals(ledger)
    pins={k:[p for p in ledger["receipts"] if p["key"]==k] for k in (CENSUS,FEMA)}
    require(all(len(p)==1 for p in pins.values()),"exact geographic source versions required")
    national=ext.national_manifest(store)
    c,cp=recover(store,national,pins[CENSUS][0],root/"census")
    f,fp=recover(store,national,pins[FEMA][0],root/"fema")
    with closing(readonly(cp)) as db:
        check_integrity(db)
        rows=db.execute("SELECT source_ordinal,provider_state,provider_ccn,match_indicator,match_type,candidate_county_fips,candidate_tract_geoid FROM geography_candidates ORDER BY source_ordinal").fetchall()
    with closing(readonly(fp)) as db:
        check_integrity(db)
        counties=[r[0] for r in db.execute("SELECT fips FROM counties ORDER BY fips")]
    result=reconcile(rows,counties)
    d=result["dispositions"];s=c["summary"]
    require(result["hospital_source_outcomes"]==s["stored_candidate_rows"] and
            d["unresolved_geography"]==s["unresolved_provider_rows"] and
            d["candidate_county_present_in_fema"]+d["candidate_county_absent_from_fema"]==s["range_geography_candidates"] and
            result["distinct_matched_counties"]+result["distinct_unmatched_candidate_counties"]==s["candidate_counties"] and
            result["fema_county_records"]==f["summary"]["county_fips_count"],"archive summary parity")
    ext.unchanged(store,national)
    return {"status":"PASS","input_pins":{k:p[0]["source_sha256"] for k,p in pins.items()},
            "sha256_recovered_payloads":4,"writes":0,**result}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"receipt exists");archive.run_key(os.environ)
    store=audit.ReadOnlyAzure(os.environ)
    try:
        with tempfile.TemporaryDirectory(prefix="county-membership-") as root:result=run(store,Path(root))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_COUNTY_MEMBERSHIP_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    finally:store.close()
if __name__=="__main__":main()
