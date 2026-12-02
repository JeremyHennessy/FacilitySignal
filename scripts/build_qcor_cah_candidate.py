"""Qualify a field-allowlisted CAH historical enrichment pack from private Blob.

The older reduced edition is preserved and exactly reconciled; the enriched pack
is not an additional population of unique inspections.
"""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require, sha
from scripts import archive_qcor_cah_fields as archive
from scripts import regulatory_blob_delivery as delivery

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_cah_structured_archive_receipt_20261202.json"
FIELDS=list(archive.q.FIELDS)+["directory_association","candidate_directory_state"]
OLD_MANIFEST="4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5"
SCOPE=("Historical CMS QCOR CAH structured survey observations. Every reduced tuple and "
       "source ordinal matches the earlier FS-023 projection. Do not add these editions as "
       "distinct surveys or findings. Memo rows are not deficiency citations. Same CCN/state "
       "hospital directory associations are historical candidates, not confirmed provider or "
       "physical property links. No correction or current compliance inference.")
USE=("Official published CAH 2567 structured factual fields only: CCN, state, event, date, "
     "recognized survey type, tag code/type and derived dispositions. Unknown survey-type "
     "values withheld. No narratives, descriptions, names, addresses, third-party documents "
     "or government endorsement.")
MAX_SHARD=2*1024*1024

def proof():
    p=delivery.decode(PIN.read_bytes());v=p["verification"];s=p["summary"]
    require(p["key"]==archive.KEY and p["source_sha256"]==archive.DIGEST and p["status"]=="COMPLETE"
            and p["sha256_readback"] is True and p["public_promotion"] is False
            and v["run"]==46861324934 and v["archive_job"]==143391211858 and v["readback_job"]==143392274546
            and v["publisher_downloads_archive"]==1 and v["publisher_downloads_readback"]==0
            and v["independent_sqlite_reconciliation"] is True
            and p["publisher"]["projected_rows_sha256"]==archive.PROJECTED
            and s["stored_rows"]==56226 and s["confirmed_provider_links"]==s["confirmed_property_links"]==0
            and s["association_states"]=={"one_exact_ccn_state_candidate":54021,"no_ccn_candidate":2205}
            and s["historical_reduced_comparison"]["same_reduced_ordinal_population"] is True
            and s["historical_reduced_comparison"]["exact_reduced_tuple_multiset_overlap"]==56226
            and s["historical_reduced_comparison"]["same_raw_workbook"] is False,"CAH independent receipt pin")
    return p

def local_prior():
    pack=ROOT/"web/cms-qcor-extension";m=pack/"manifest.json"
    require(sha(m)==OLD_MANIFEST,"prior exact reduced manifest")
    manifest=delivery.decode(m.read_bytes());rows=[]
    for bucket,pin in manifest["shards"].items():
        if not bucket.startswith("FS-023-"):continue
        path=pack/"shards"/(bucket+".json")
        require(path.is_file() and not path.is_symlink() and path.stat().st_size==pin["bytes"]
                and sha(path)==pin["sha256"],"prior CAH shard pin")
        for ccn,record in delivery.decode(path.read_bytes())["records"].items():
            for ordinal,event,day,kind in record["rows"]:rows.append((ordinal,ccn,event,day,kind))
    rows.sort()
    require(len(rows)==56226 and archive.row_digest(rows)==archive.REDUCED,"prior reduced population")
    return rows

def metadata(pin):
    return {"source_id":"FS-023","source_key":archive.KEY,"source_sha256":archive.DIGEST,
            "source_capture":pin["publisher"]["retrieved_at"],"publisher_edition_date":None,
            "source_url":pin["publisher"]["url"],"report_url":pin["publisher"]["report_url"],
            "prior_reduced_source_sha256":pin["publisher"]["prior_workbook_sha256"],
            "prior_reduced_manifest_sha256":OLD_MANIFEST,"archive_run":46861324934,
            "directory_sha256":pin["publisher"]["directory_sha256"],"fields":FIELDS,
            "source_use_scope":USE}

def project(rows,links):
    require(len(rows)==len(links),"association population")
    out=defaultdict(list)
    for row,link in zip(rows,links):
        require(row[0]==link[0] and row[4] in archive.q.STATES,"qualified reported state")
        out[row[4]].append(list(row)+list(link[1:]))
    return dict(out)

def reconcile(packs,prior,directory,q,pin):
    flat=[]
    for state,rows in packs.items():
        require(state in archive.q.STATES and isinstance(rows,list) and rows,"state shard")
        for row in rows:
            require(type(row) is list and len(row)==len(FIELDS) and row[4]==state,"row schema/state")
            flat.append(row)
    flat.sort(key=lambda r:r[0])
    rows=[tuple(r[:-2]) for r in flat];links=[(r[0],*r[-2:]) for r in flat]
    actual=archive.summary(rows,links,q,prior,directory)
    require(actual==pin["summary"],"exact source and candidate parity")
    require(archive.row_digest(rows)==pin["publisher"]["projected_rows_sha256"]
            and archive.row_digest(links)==pin["summary"]["association_rows_sha256"],"exact projection and linkage digest")
    # Full overlap is explicit, not new distinct events.
    return {k:actual[k] for k in ("stored_rows","source_scoped_event_keys","distinct_provider_keys",
            "distinct_reported_ccn_state_contexts","event_keys_with_nonmemo_tags","event_keys_without_nonmemo_tags",
            "row_kinds","reported_state_counts","recognized_survey_types","survey_type_status","recognized_tag_types",
            "association_states","distinct_exact_directory_candidates","survey_date_min","survey_date_max",
            "historical_reduced_comparison","confirmed_provider_links","confirmed_property_links",
            "names_addresses_narratives_retained","correction_fields_present")}

def write_pack(root,packs,summary,meta):
    require(not root.exists() and not root.is_symlink(),"fresh candidate output")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    m={"format_version":1,"source":meta,"scope":SCOPE,"summary":summary,"shards":{}}
    for state,rows in sorted(packs.items()):
        require(state in archive.q.STATES,"state shard")
        data=a.encode({"format_version":1,"source_sha256":meta["source_sha256"],"state":state,"rows":rows})
        require(0<len(data)<=MAX_SHARD,"shard size")
        path=root/"shards"/(state+".json");path.write_bytes(data)
        m["shards"][state]={"bytes":len(data),"sha256":sha(path),"rows":len(rows)}
    (root/"manifest.json").write_bytes(a.encode(m))

def verify_pack(root,prior,directory,q,pin):
    mp=root/"manifest.json";sd=root/"shards"
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}=={"manifest.json","shards"}
            and mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<1024*1024
            and sd.is_dir() and not sd.is_symlink(),"candidate path scope")
    m=delivery.decode(mp.read_bytes())
    require(set(m)=={"format_version","source","scope","summary","shards"} and m["format_version"]==1
            and m["source"]==metadata(pin) and m["scope"]==SCOPE
            and set(m["shards"])==set(pin["summary"]["reported_state_counts"])
            and {p.name for p in sd.iterdir()}=={k+".json" for k in m["shards"]},"manifest membership")
    packs={};total=0
    for state,p in m["shards"].items():
        require(state in archive.q.STATES and set(p)=={"bytes","sha256","rows"},"shard key")
        path=sd/(state+".json")
        require(path.is_file() and not path.is_symlink() and type(p["bytes"]) is int
                and 0<p["bytes"]<=MAX_SHARD and path.stat().st_size==p["bytes"] and sha(path)==p["sha256"],"shard pin")
        v=delivery.decode(path.read_bytes())
        require(set(v)=={"format_version","source_sha256","state","rows"} and v["format_version"]==1
                and v["source_sha256"]==archive.DIGEST and v["state"]==state
                and len(v["rows"])==p["rows"]==pin["summary"]["reported_state_counts"][state],"shard contract")
        packs[state]=v["rows"];total+=p["bytes"]
    summary=reconcile(packs,prior,directory,q,pin)
    require(summary==m["summary"] and total<=64*1024*1024,"manifest summary")
    return {"status":"PASS","manifest_sha256":sha(mp),"source_sha256":archive.DIGEST,
            "source_rows":summary["stored_rows"],"shards":len(packs),"shard_bytes":total,"summary":summary,
            "publisher_downloads":0,"azure_writes":0,"public_app_deployed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path)
    p.add_argument("--receipt",type=Path);args=p.parse_args();stage="preflight"
    try:
        pin=proof();q=archive.proof();directory=archive.old.load_directory();prior=local_prior()
        if args.verify:
            require(args.receipt is None,"verify only")
            print("QCOR_CAH_CANDIDATE_RECHECK",json.dumps(verify_pack(args.verify,prior,directory,q,pin),sort_keys=True),flush=True);return
        require(args.receipt is not None and not args.receipt.exists() and not args.build.exists()
                and not args.receipt.resolve().is_relative_to(ROOT) and not args.build.resolve().is_relative_to(ROOT),"isolated output")
        a.run_key(os.environ);os.umask(0o077);store=archive.storage.SourceAzure(os.environ)
        try:
            national=archive.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cah-public-candidate-") as td:
                root=Path(td);stage="prior_delivery_readback"
                restored_prior=archive.old_rows(root)
                require(restored_prior==prior,"local/restored reduced edition parity")
                stage="private_archive_readback"
                rec=archive.independent(store,national,root,q,prior,directory)
                require(rec=={k:v for k,v in pin.items() if k!="verification"},"pinned archive receipt")
                rows,links=archive.read(root/"restored.sqlite3");stage="structured_projection"
                packs=project(rows,links);summary=reconcile(packs,prior,directory,q,pin)
                write_pack(args.build,packs,summary,metadata(pin))
                result=verify_pack(args.build,prior,directory,q,pin);archive.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("QCOR_CAH_CANDIDATE_BUILD",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"CAH public factual candidate stopped at {stage}; no private values emitted.\n")

if __name__=="__main__":main()
