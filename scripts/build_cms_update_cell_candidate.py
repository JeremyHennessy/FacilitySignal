"""Restore exact CMS Data Updates; qualify metadata cells without relaxing guards.

Preserve every source ordinal and exact permitted metadata literal. JSON null
explicitly denotes a withheld cell, unlike a publisher's blank string. The
narrative field remains completely withheld. No publisher requests, Azure
writes, source row logging, public deployment, or inferred facility links.
"""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require, readonly, sha
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts import build_cms_held_factual_candidate as held_candidate
from scripts import profile_cms_update_metadata_guard as guard
from scripts import qualify_cms_hospital_held_fields as held
from scripts import regulatory_blob_delivery as delivery

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "research/cms_update_metadata_guard_receipt_20261203.json"
PIN_BLOB = "821ad5f16bab6050e793d169f05079815f7f6bea"
DATASET = held.UPDATES
SHARD = "update-metadata-all"
LIMIT = 8 * 1024 * 1024
SCOPE = ("Publisher update register; every original ordinal retained. Exact qualified "
         "metadata literals only. JSON null means withheld by existing field guard; "
         "empty text is an original publisher blank. Narrative is entirely withheld. "
         "No facility attribution, inspection, current compliance or public promotion.")

def proof():
    raw=PIN.read_bytes()
    require(hashlib.sha1(b"blob "+str(len(raw)).encode("ascii")+b"\0"+raw).hexdigest()==PIN_BLOB,"exact guard evidence Git blob")
    g=delivery.decode(raw);p=held_candidate.proof("updates")
    require(g["format_version"]==1 and g["status"]=="PASS" and g["workflow_run"]==47115877442
            and g["independent_artifact_byte_rehash"] is True and g["source_sha256"]==p["source"]
            and g["private_literal_sha256"]==p["literal"] and g["projection_sha256"]==p["db"]
            and g["rows"]==p["rows"]==1305 and g["hold_lifted"] is False
            and g["candidate_guard_changed"] is False and g["public_promotion"] is False
            and g["publisher_downloads"]==g["azure_writes"]==0
            and g["field_guard_counts"]=={"location":{"pass":1287,"fail":18},"filename":{"pass":1233,"fail":72},"date":{"pass":1305,"fail":0}}
            and g["whole_guard_counts"]=={"pass":1215,"fail":90},"guard and source provenance")
    return p,g

def safe_cell(index,value):
    require(type(index) is int and 0<=index<3 and type(value) is str,"metadata cell shape")
    test=list(guard.SAFE);test[index]=value
    return guard.accepted(test)

def project_row(row):
    values=h.validate_row(DATASET,row,set())
    withheld=h.scope(DATASET)[2].index(held_candidate.FAMILIES["updates"][1])
    source=values[:withheld]+values[withheld+1:]
    require(len(source)==3,"metadata fields")
    public=[v if safe_cell(i,v) else None for i,v in enumerate(source)]
    require(guard.accepted(source)==all(v is not None for v in public),"whole guard parity")
    return [row[0],*public]

def fields(p):
    return held_candidate.metadata("updates",p)["fields"]

def metadata(p):
    src=held_candidate.metadata("updates",p)
    src["withheld_reason"]="Narrative entirely withheld. Individual metadata cells withheld where the unchanged guard fails; null is not publisher missingness."
    return src

def summarize(rows,p,g):
    counts={k:Counter({"pass":0,"fail":0}) for k in guard.FIELD_NAMES}
    joint=Counter({"pass":0,"fail":0});blanks=Counter();digest=hashlib.sha256()
    require(type(rows) is list and len(rows)==p["rows"],"metadata population")
    for ordinal,row in enumerate(rows,1):
        require(type(row) is list and len(row)==4 and type(row[0]) is int and row[0]==ordinal,"exact source ordinal")
        for i,(k,v) in enumerate(zip(guard.FIELD_NAMES,row[1:])):
            require(v is None or type(v) is str and safe_cell(i,v),"qualified public cell")
            counts[k]["fail" if v is None else "pass"]+=1
            if v=="":blanks[k]+=1
        joint["pass" if all(v is not None for v in row[1:]) else "fail"]+=1
        digest.update((h.canonical(row)+"\n").encode("ascii"))
    require({k:dict(v) for k,v in counts.items()}==g["field_guard_counts"] and dict(joint)==g["whole_guard_counts"],"exact field and whole guard populations")
    return {"rows":len(rows),"public_fields":3,"public_projection_sha256":digest.hexdigest(),
            "field_guard_counts":{k:dict(v) for k,v in counts.items()},
            "whole_guard_counts":dict(joint),"published_blank_counts":{k:blanks[k] for k in guard.FIELD_NAMES},
            "withheld_narrative_rows":len(rows),"confirmed_facility_links":0}

def verify_pack(root,p,g):
    require(root.is_dir() and not root.is_symlink() and {x.name for x in root.iterdir()}=={"manifest.json","shards"},"pack boundary")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"manifest path")
    require({x.name for x in sd.iterdir()}=={SHARD+".json"},"shard inventory")
    m=delivery.decode(mp.read_bytes())
    require(set(m)=={"format_version","scope","sources","summary","shards"} and m["format_version"]==1 and m["scope"]==SCOPE
            and m["sources"]=={DATASET:metadata(p)} and set(m["summary"])=={DATASET} and set(m["shards"])=={SHARD},"manifest contract")
    path=sd/(SHARD+".json");pin=m["shards"][SHARD]
    require(set(pin)=={"bytes","sha256","rows","dataset","group"} and pin["rows"]==p["rows"] and pin["dataset"]==DATASET and pin["group"]=="all"
            and path.is_file() and not path.is_symlink() and 0<path.stat().st_size==pin["bytes"]<=LIMIT and sha(path)==pin["sha256"],"shard bytes")
    d=delivery.decode(path.read_bytes())
    require(set(d)=={"format_version","dataset","group","source_sha256","rows"} and d["format_version"]==1 and d["dataset"]==DATASET and d["group"]=="all" and d["source_sha256"]==p["source"],"shard contract")
    q=summarize(d["rows"],p,g);require(m["summary"]=={DATASET:q},"projection digest and summary")
    return {"status":"PASS","dataset":DATASET,"source_sha256":p["source"],"private_literal_sha256":p["literal"],"manifest_sha256":sha(mp),
            "public_projection_sha256":q["public_projection_sha256"],"source_rows":p["rows"],"shards":1,"shard_bytes":pin["bytes"],
            "summary":q,"publisher_downloads":0,"azure_writes":0,"hold_lifted":False,"candidate_guard_changed":False,"public_promotion":False}

def build(store,national,out,p,g):
    require(not out.exists() and not out.is_symlink(),"fresh output")
    with tempfile.TemporaryDirectory(prefix="cms-update-cells-") as td:
        root=Path(td);rec=h.restore(store,national,DATASET,p["source"],root,set())
        require(rec["summary"]["projected_rows_sha256"]==p["literal"] and {f["path"]:f["sha256"] for f in rec["files"]}=={"projection.sqlite3":p["db"],"audit.json":p["audit"]},"exact retained archive")
        dbpath=root/"restored.sqlite3"
        with closing(readonly(dbpath)) as db:
            rows=[project_row(row) for row in h.table_read(db)]
        require(sha(dbpath)==p["db"],"unchanged private archive")
    q=summarize(rows,p,g)
    out.mkdir(mode=0o700);(out/"shards").mkdir(mode=0o700)
    path=out/"shards"/(SHARD+".json")
    path.write_bytes(a.encode({"format_version":1,"dataset":DATASET,"group":"all","source_sha256":p["source"],"rows":rows}))
    m={"format_version":1,"scope":SCOPE,"sources":{DATASET:metadata(p)},"summary":{DATASET:q},
       "shards":{SHARD:{"bytes":path.stat().st_size,"sha256":sha(path),"rows":p["rows"],"dataset":DATASET,"group":"all"}}}
    (out/"manifest.json").write_bytes(a.encode(m))
    result=verify_pack(out,p,g);require(result["public_projection_sha256"]==q["public_projection_sha256"],"archive projection parity")
    return result

def main():
    cli=argparse.ArgumentParser(description=__doc__)
    g=cli.add_mutually_exclusive_group(required=True);g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path)
    cli.add_argument("--receipt",type=Path,required=True);args=cli.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh external receipt")
        p,g=proof()
        if args.verify:result=verify_pack(args.verify,p,g)
        else:
            require(not args.build.resolve().is_relative_to(ROOT),"isolated output")
            a.run_key(os.environ);os.umask(0o077);store=h.storage.SourceAzure(os.environ)
            try:
                store.private();national=h.storage.national_manifest(store);result=build(store,national,args.build,p,g);h.ext.unchanged(store,national)
            finally:store.close()
        with args.receipt.open("xb") as out:out.write(a.encode(result))
        print("CMS_UPDATE_CELL_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)
    except Exception as error:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        cli.exit(1,"CMS update cell candidate stopped; "+json.dumps({"type":type(error).__name__,"locations":locations})+"; no source literals emitted.\n")

if __name__=="__main__":main()
