"""Private derived geographic candidates for the complete eligible hospital cohort.

Reuses the independently verified FS-080 pilot, with exact directory release,
bounded batches and aggregate controls. Not a new source-facility census or a
property identity match. No coordinates, addresses, names or block IDs stored.
"""
import argparse
import csv
import io
import json
import math
import os
import re
import sqlite3
import tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
from datetime import datetime, timezone
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import qualify_census_hospital_geography as pilot

KEY="census-hospital-range-geography-candidates"
BATCH=600
COLUMNS=["source_ordinal","provider_state","provider_ccn","match_indicator","match_type","candidate_county_fips","candidate_tract_geoid"]
PILOT=pilot.ROOT/"research/census_hospital_geography_pilot_20261130.json"

def cohort(records):
    counts=Counter()
    picks={}
    keys=set()
    for r in sorted(records,key=lambda x:(x["state"],x["ccn"])):
        disposition=pilot.eligible(r);counts[disposition]+=1
        if disposition!="eligible":continue
        key=(r["state"],r["ccn"])
        require(key not in keys and bool(re.fullmatch(r"[A-Za-z0-9]{6}",r["ccn"])),"Census cohort source identity")
        keys.add(key)
        picks[str(len(picks)+1)]=r
    require(len(picks)>0 and len(picks)<=pilot.PACK_COUNT and sum(counts.values())==len(records),
            "Census cohort disposition reconciliation")
    return picks,dict(counts)

def projection(raw,picks):
    control=pilot.audit(raw,picks)
    results=[];qualified=0
    for r in csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True):
        provider=picks[r[0]];state=provider["state"]
        county=tract=None
        indicator=r[2];kind=r[3] if indicator=="Match" else None
        if indicator=="Match" and kind=="Exact":
            try:lon,lat=map(float,r[5].split(","))
            except (ValueError,TypeError):lon=lat=float("nan")
            # Mirror the already qualified aggregate control, including its
            # state/ZIP, exact range, coordinate, line/side and geography gates.
            if (math.isfinite(lon) and math.isfinite(lat) and -180<=lon<=180 and -90<=lat<=90 and
                r[8]==pilot.FIPS[state] and re.fullmatch(r"\d{3}",r[9]) and
                re.fullmatch(r"\d{6}",r[10]) and re.fullmatch(r"\d{4}",r[11]) and
                r[4] and re.fullmatch(r"\d+",r[6]) and r[7] in ("L","R") and
                re.search(r",\s*"+re.escape(state)+r",\s*"+re.escape(provider["zip"][:5])+r"(?:-\d{4})?\s*$",r[4],re.I)):
                county=r[8]+r[9];tract=county+r[10];qualified+=1
        results.append([int(r[0]),state,provider["ccn"],indicator,kind,county,tract])
    require(qualified==control["exact_range_candidates"] and len(results)==len(picks),
            "Census projected/aggregate candidate parity")
    return results,control

def summarize(records,expected):
    require(len(records)==len(expected)>0,"Census projected count")
    keys=set();states=Counter();candidate_count=0;county_counts=Counter()
    for ordinal,state,ccn,indicator,kind,county,tract in records:
        key=str(ordinal)
        require(key in expected and key not in keys and (state,ccn)==
                (expected[key]["state"],expected[key]["ccn"]),"Census projected source-key parity")
        keys.add(key)
        require(indicator in ("Match","No_Match","Tie") and
                (kind in ("Exact","Non_Exact") if indicator=="Match" else kind is None),"Census projected match domain")
        require((county is None)==(tract is None),"Census projected geography pair")
        if county is not None:
            require(indicator=="Match" and kind=="Exact" and re.fullmatch(r"\d{5}",county) and
                    county[:2]==pilot.FIPS[state] and re.fullmatch(r"\d{11}",tract) and tract.startswith(county),
                    "Census projected geography scope")
            candidate_count+=1;county_counts[county]+=1;states["exact_range_candidate"]+=1
        else:states["unresolved_"+indicator+(("_"+kind) if kind else "")]+=1
    require(keys==set(expected),"Census projected full membership")
    return {"stored_candidate_rows":len(records),"attempted_provider_rows":len(records),
            "range_geography_candidates":candidate_count,"unresolved_provider_rows":len(records)-candidate_count,
            "candidate_counties":len(county_counts),"outcomes":dict(states),"retained_columns":COLUMNS,
            "attributes_sha256":pilot.hash_bytes(pilot.canonical(sorted(records))),
            "qualified_building_links":0,"canonical_property_links":0,"public_promotion":False,
            "precise_coordinates_retained":False,"street_addresses_retained":False,
            "scope":"Derived county/tract candidates from exact Census TIGER address-range matches, source state and ZIP corroborated. All eligible attempted source records retained including unresolved outcomes, not distinct buildings. No property exposure, county of actual facility operation, parcel or building identity verified."}

def project(records,expected,path):
    require(not path.exists(),"Census projection exists")
    summary=summarize(records,expected)
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE geography_candidates (source_ordinal INTEGER PRIMARY KEY,provider_state TEXT NOT NULL,provider_ccn TEXT NOT NULL,match_indicator TEXT NOT NULL,match_type TEXT,candidate_county_fips TEXT,candidate_tract_geoid TEXT,UNIQUE(provider_state,provider_ccn))")
        db.executemany("INSERT INTO geography_candidates VALUES (?,?,?,?,?,?,?)",records)
        db.execute("CREATE INDEX geography_county ON geography_candidates(candidate_county_fips)")
        db.commit();check_integrity(db)
    return summary

def verify_projection(path,expected,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require([r[1] for r in db.execute("PRAGMA table_info(geography_candidates)")]==COLUMNS,
                "Census restored schema")
        rows=[list(r) for r in db.execute("SELECT * FROM geography_candidates ORDER BY source_ordinal")]
        require(summarize(rows,expected)==summary,"Census restored projection mismatch")
    return len(rows)

def collect():
    source,source_pin=pilot.load_pack()
    proof=json.loads(PILOT.read_text())["receipt"]
    require(proof["status"]=="PASS" and proof["directory_sha256"]==source_pin and
            proof["summary"]["submitted_rows"]==153 and proof["summary"]["exact_range_candidates"]==119,
            "Census pilot evidence mismatch")
    picks,counts=cohort(source)
    require(counts==proof["selection_dispositions"] and len(picks)==5202,"Census eligible cohort drift")
    meta=pilot.metadata()
    require(meta==proof["benchmark_vintage"],"Census benchmark/vintage changed from pilot")
    all_rows=[];batch_receipts=[];outcomes=Counter()
    keys=list(picks)
    for start in range(0,len(keys),BATCH):
        subset={k:picks[k] for k in keys[start:start+BATCH]}
        raw,request_hash=pilot.batch(subset,meta)
        rows,summary=projection(raw,subset)
        all_rows.extend(rows)
        outcomes.update(summary["match_states"])
        batch_receipts.append({"ordinal_start":start+1,"ordinal_end":start+len(subset),
                               "request_csv_sha256":request_hash,"response_sha256":pilot.hash_bytes(raw),
                               "response_bytes":len(raw),"summary":summary})
        del raw
    require(pilot.metadata()==meta,"Census benchmark/vintage changed during full acquisition")
    summary=summarize(all_rows,picks)
    require(sum(outcomes.values())==len(picks) and outcomes["exact_range_state_zip_corroborated"]==summary["range_geography_candidates"],
            "Census full aggregate reconciliation")
    identity={"directory_release":pilot.PACK_RELEASE,"directory_sha256":source_pin,"benchmark_vintage":meta,
              "attributes_sha256":summary["attributes_sha256"],"projector_version":1,
              "selection":"complete_eligible_50_states_dc"}
    publisher={"kind":"derived_census_hospital_range_geography","identity":identity,
               "sha256":pilot.hash_bytes(pilot.canonical(identity)),"documentation":pilot.DOC,
               "directory_git_blob":pilot.PACK_BLOB,"selection_dispositions":counts,
               "batch_receipts":batch_receipts,"retrieved_at":datetime.now(timezone.utc).isoformat()}
    return all_rows,picks,publisher

def run(store,national,root):
    rows,picks,source=collect()
    out=root/"projection.sqlite3";summary=project(rows,picks,out)
    rec=storage.existing(store,KEY,source["sha256"])
    if rec:
        require(rec["summary"]==summary and rec["publisher"]["identity"]==source["identity"],"Census existing receipt drift")
    else:
        audit={"publisher":source,"summary":summary,"projection_sha256":sha(out),
               "projection_bytes":out.stat().st_size,"reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and
            audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"Census restored receipt mismatch")
    n=verify_projection(restored/"projection.sqlite3",picks,summary)
    ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_candidate_rows":n,
             "checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"Census receipt exists")
    archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="census-hospital-range-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_CENSUS_FULL_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_CENSUS_FULL_FAILED",json.dumps({"type":type(e).__name__,
               "http_status":getattr(e,"code",None),
               "detail":str(e) if isinstance(e,ValueError) and str(e).startswith("Census ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()

if __name__=="__main__":main()
