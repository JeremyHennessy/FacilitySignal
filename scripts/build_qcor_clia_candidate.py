"""Allowlisted CLIA survey delivery candidate, from verified private archive only."""
import argparse,json,os,tempfile
from collections import defaultdict
from pathlib import Path
import azure_national_archive as a
from build_combined import require,sha
from scripts import archive_qcor_clia as archive
from scripts import qualify_qcor_clia_linkage as qual
from scripts import regulatory_blob_delivery as delivery
from scripts import qualify_qcor_opo_linkage as prior_delivery
from scripts import build_cms_certification_regulatory as cert

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_clia_linkage_receipt_20261203.json"
FIELDS=list(archive.COLS)+["association_state","registry_candidate_ordinal"]
SCOPE=("Historical CMS CLIA survey source observations, not current compliance or unique national inspections. "
       "Exact same-state CLIA registry candidates at Q3 2026, not CCNs or confirmed facilities/properties. "
       "Unmatched and mismatched records preserved separately; memo is not a citation.")
USE=("Official QCOR CLIA published factual structured fields and derived states only. No names, "
     "addresses, descriptions, narratives, third-party reports, unpublished findings or endorsement.")
MAX_SHARD=16*1024*1024
MAX_TOTAL=128*1024*1024

def proof():
    p=json.loads(PIN.read_text());v=p["result"]
    require(p["source_commit"]=="6716cc2ea792c95f3d1b21540871504492ceed8c"
            and p["workflow_run"]==47173101795 and p["actual_job"]==144491850558
            and p["artifact"]["independently_rehashed"] is True
            and v["status"]=="LINKAGE_CANDIDATE_QUALIFIED" and v["source_sha256"]==archive.DIGEST
            and v["candidate_rows_sha256"]=="e6c77b2c78e0f8a9596b45ca98ff6b2338a9c559beee6ad3bcb4d7f4b42ecd97"
            and v["association_states"]=={"clia_registry_candidate":187568,"no_clia_registry_candidate":46,"registry_state_mismatch":29}
            and v["source_observations"]==187643 and v["distinct_registry_candidate_ordinals"]==28815
            and v["certification_manifest_sha256"]==qual.CERT_PIN
            and v["confirmed_facility_associations"]==v["confirmed_property_links"]==v["publisher_downloads"]==v["azure_writes"]==v["retained_public_rows"]==0
            and v["public_promotion"] is False,"exact linkage proof")
    return v

def metadata(pin):
    return {"source_id":"FS-021","source_key":archive.KEY,"source_sha256":archive.DIGEST,
            "source_capture":pin["publisher"]["retrieved_at"],"publisher_edition_date":None,
            "source_url":pin["publisher"]["url"],"report_url":pin["publisher"]["report_url"],
            "certification_period":cert.PERIOD,"certification_manifest_sha256":qual.CERT_PIN,
            "registry_source_sha256":cert.SOURCES["clia"][0],"linkage_qualification_run":47173101795,
            "fields":FIELDS,"source_use_scope":USE}

def project(rows,pairs):
    require(len(rows)==len(pairs),"full population")
    out=[]
    for row,(ordinal,status,candidate) in zip(rows,pairs):
        require(row[0]==ordinal and status in {"clia_registry_candidate","no_clia_registry_candidate",
            "registry_state_mismatch","registry_state_unavailable","unqualified_reported_state","conflicting_workbook_state"},
            "association parity")
        if candidate is None:
            require(status!="clia_registry_candidate","candidate missing");target=None
        else:
            require(status=="clia_registry_candidate" and candidate[0]=="clia" and type(candidate[1]) is int and candidate[1]>0,
                    "CLIA namespace");target=candidate[1]
        out.append(list(row)+[status,target])
    return out

def validate(rows,lookup,expected,q,pin):
    require(type(rows) is list and len(rows)==q["qualified_in_memory_rows"]
            and all(type(r) is list and len(r)==len(FIELDS) for r in rows),"population/row width")
    source=[tuple(r[:-2]) for r in rows];s=archive.validate(source,q)
    require(s==pin["summary"] and archive.digest(source)==pin["publisher"]["projected_rows_sha256"],"archive parity")
    pairs,actual=qual.analyze(source,lookup,len(source))
    require(all(actual[k]==expected[k] for k in actual) and archive.digest(pairs)==expected["candidate_rows_sha256"]
            and project(source,pairs)==rows,"exact linkage replay")
    keys=("distinct_clia_identifiers","source_scoped_event_keys","row_kinds","event_keys_with_nonmemo_tags",
          "event_keys_without_nonmemo_tags","reported_state_counts","survey_date_min","survey_date_max")
    return {"source_observations":len(rows),**{k:s[k] for k in keys},"association_states":actual["association_states"],
            "distinct_registry_candidate_ordinals":actual["distinct_registry_candidate_ordinals"],
            "confirmed_facility_associations":0,"confirmed_property_links":0,"names_addresses_narratives_retained":0}

def state_bucket(row):
    require(row[7]=="qualified_postal_code" and row[6] in archive.STATES,"exact state partition")
    return row[6]

def write_pack(root,meta,rows,summary):
    require(not root.exists() and not root.is_symlink(),"fresh output")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    groups=defaultdict(list)
    for row in rows:groups[state_bucket(row)].append(row)
    m={"format_version":1,"source":meta,"scope":SCOPE,"summary":summary,"shards":{}}
    total=0
    for state,records in sorted(groups.items()):
        raw=a.encode({"format_version":1,"source_sha256":meta["source_sha256"],"state":state,"rows":records})
        require(0<len(raw)<=MAX_SHARD,"shard size")
        (root/"shards"/(state+".json")).write_bytes(raw)
        m["shards"][state]={"rows":len(records),"bytes":len(raw),"sha256":delivery.digest(raw)}
        total+=len(raw)
    require(total<=MAX_TOTAL,"pack size")
    (root/"manifest.json").write_bytes(a.encode(m))

def verify_pack(root,meta,lookup,expected,q,pin):
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}=={"manifest.json","shards"},"pack scope")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"manifest scope")
    m=delivery.decode(mp.read_bytes());states=pin["summary"]["reported_state_counts"]
    require(set(m)=={"format_version","source","scope","summary","shards"} and m["format_version"]==1 and m["source"]==meta
            and m["scope"]==SCOPE and set(m["shards"])==set(states) and {p.name for p in sd.iterdir()}=={s+".json" for s in states},"manifest identity")
    rows=[];total=0
    for state,p in sorted(m["shards"].items()):
        require(state in archive.STATES,"state domain")
        f=sd/(state+".json")
        require(f.is_file() and not f.is_symlink() and 0<f.stat().st_size<=MAX_SHARD and set(p)=={"rows","bytes","sha256"}
                and p["bytes"]==f.stat().st_size and p["sha256"]==sha(f) and p["rows"]==states[state],"shard pin")
        s=delivery.decode(f.read_bytes())
        require(set(s)=={"format_version","source_sha256","state","rows"} and s["format_version"]==1
                and s["source_sha256"]==meta["source_sha256"] and s["state"]==state
                and len(s["rows"])==p["rows"] and all(state_bucket(r)==state for r in s["rows"]),"shard parity")
        rows.extend(s["rows"]);total+=p["bytes"]
    require(total<=MAX_TOTAL,"pack size")
    rows.sort(key=lambda r:r[0]);summary=validate(rows,lookup,expected,q,pin)
    require(summary==m["summary"],"manifest summary")
    return {"status":"PASS","manifest_sha256":sha(mp),"source_sha256":meta["source_sha256"],
            "source_rows":len(rows),"shards":len(m["shards"]),"summary":summary,"shard_bytes":total,
            "publisher_downloads":0,"azure_writes":0,"public_app_deployed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path);p.add_argument("--receipt",type=Path)
    args=p.parse_args();stage="preflight"
    try:
        pin=qual.pinned();expected=proof();q=archive.proof();meta=metadata(pin)
        if args.verify:
            require(args.receipt is None,"verify only")
            r=verify_pack(args.verify,meta,qual.RegistryLookup(),expected,q,pin)
            print("QCOR_CLIA_CANDIDATE_RECHECK",json.dumps(r,sort_keys=True),flush=True);return
        require(args.receipt is not None and not args.receipt.exists() and not args.build.exists()
                and not args.build.resolve().is_relative_to(ROOT) and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated outputs")
        a.run_key(os.environ);os.umask(0o077);store=archive.storage.SourceAzure(os.environ)
        try:
            national=archive.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="clia-native-") as tmp:
                root=Path(tmp);stage="private_archive_restore"
                require(archive.independent(store,national,root,q)==pin,"exact private archive")
                rows,summary=archive.read(root/"restored.sqlite3",q);require(summary==pin["summary"],"archive parity")
                stage="verified_registry_restore";d=prior_delivery.pinned_delivery();ds=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    require(delivery.restore(ds,d["release"],restored)==d["independent_restore"],"existing registry release")
                finally:ds.close()
                stage="linkage_replay";lookup=qual.RegistryLookup(pack=restored/"web/cms-certification")
                pairs,actual=qual.analyze(rows,lookup,len(rows))
                require(all(actual[k]==expected[k] for k in actual) and archive.digest(pairs)==expected["candidate_rows_sha256"],"linkage proof")
                stage="qualified_projection";public=project(rows,pairs);summary=validate(public,lookup,expected,q,pin)
                write_pack(args.build,meta,public,summary)
                r=verify_pack(args.build,meta,lookup,expected,q,pin)
                archive.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(r))
        print("QCOR_CLIA_CANDIDATE_BUILD",json.dumps(r,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"CLIA candidate stopped at "+stage+"; no private values emitted.\n")

if __name__=="__main__":main()
