"""Build compact, reversible CMS hospital payment/performance candidate.

Restore the fifteen independently pinned source archives only. No new publisher
downloads or live publication. Distinguish exact CCN/state matches, unmatched
provider rows, CCN-only precision rows, and aggregate benchmark grains.
Telephone literals/presence are never emitted in candidate shards.
"""

import argparse
from collections import defaultdict
from contextlib import closing
import heapq
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
import azure_national_archive as a
from build_combined import require,sha
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts import regulatory_blob_delivery as delivery
from scripts.cms_hospital_payment_specs import PAYMENT_SPECS, LIMIT
from scripts.build_cms_hospital_reference_hcahps_candidate import Shard, encode_shard, offline_keys

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/"research/cms_hospital_payment_candidate_receipt_pins_20261202.json"
PROOF_SHA="55d6c00ce8f0f2a903a1cc018914a979279402ee6cee6d1a6ccb40dff3cbb159"
SCOPE=LIMIT+" All permitted source-native literals preserved; telephone withheld."
MAX_SHARD=8*1024*1024
MAX_TOTAL=128*1024*1024

def proof():
    require(sha(PROOF)==PROOF_SHA,"exact independently reconciled receipt pins")
    p=delivery.decode(PROOF.read_bytes())
    fields=["key","dataset_id","rows","columns","public_fields","providers","reported_provider_keys","association_states","source","literal","db","audit","archive","archive_sha256","readback","readback_sha256","phone_presence_states"]
    require(p["format_version"]==1 and p["source_edition"]==h.RELEASE and p["workflow_run"]==46925608426 and p["archive_main"]=="6af51f300d972a7425cc968dc46fd962e5906be2" and p["fields"]==fields,"source receipt contract")
    require(type(p["rows"]) is list and len(p["rows"])==15 and all(type(v) is list and len(v)==len(fields) for v in p["rows"]),"receipt shape")
    pins={v[0]:dict(zip(fields[1:],v[1:])) for v in p["rows"]}
    require(set(pins)==set(PAYMENT_SPECS) and sum(v["rows"] for v in pins.values())==41408 and sum(v["public_fields"] for v in pins.values())==304,"payment scope")
    for k,v in pins.items():
        key,ident,cols,n,grain=h.scope(k)
        require((n is None or v["rows"]==n) and v["dataset_id"]==ident and v["columns"]==len(cols) and v["rows"]>0 and v["public_fields"]==len(public_fields(k)) and all(re.fullmatch(r"[a-f0-9]{64}",v[f]) is not None for f in ("source","literal","db","audit","archive_sha256","readback_sha256")),"source pins")
        require(sum(v["association_states"].values())==v["rows"] and 0<=v["providers"]<=v["reported_provider_keys"]<=v["rows"],"pinned association counts")
        require(v["phone_presence_states"]==({"present":v["rows"]} if h.phone_index(k) is not None else None),"private uniform presence proof")
    return pins

def public_fields(which):
    return [x for x in h.inventory(which) if x["field"]!="Telephone Number"]

def metadata(which,p):
    _,ident,fields,n,grain=h.scope(which)
    return {"dataset_id":ident,"source_sha256":p["source"],"edition":h.RELEASE,"source_url":"https://data.cms.gov/provider-data/dataset/"+ident,"grain":grain,
            "fields":[{k:f[k] for k in ("ordinal","field","grain","type","unit","definition_basis","measurement_period","missingness","dictionary")} for f in public_fields(which)],
            "withheld_fields":["Telephone Number"] if h.phone_index(which) is not None else []}

def group_key(which,values,keys):
    ccn,st,status=h.association(which,values,keys)
    if status=="not_provider_grain":return "all"
    if status=="reported_ccn_only_no_state":return "ccn-only"
    require(status in ("one_exact_ccn_state_candidate","no_exact_ccn_state_candidate") and st is not None and re.fullmatch(r"[A-Z]{2}",st) is not None,"qualified reported provider key")
    return ("matched-" if status=="one_exact_ccn_state_candidate" else "unmatched-")+st

def project(which,rows,keys):
    groups={}
    pi=h.phone_index(which)
    for row in rows:
        values=h.validate_row(which,row,keys)
        group=group_key(which,values,keys)
        if pi is not None:
            require(row[2]==1,"uniform private presence proof")
            values=values[:pi]+values[pi+1:]
        groups.setdefault(group,Shard()).add(row[0],values)
    return groups

def reverse(which,data,keys):
    dictionary=data["dictionary"];rows=data["rows"]
    require(type(dictionary) is list and all(type(v) is str for v in dictionary) and len(set(dictionary))==len(dictionary) and type(rows) is list and rows,"dictionary and rows")
    n=len(public_fields(which));pi=h.phone_index(which);used=set();previous=0
    for row in rows:
        require(type(row) is list and len(row)==n+1 and type(row[0]) is int and row[0]>previous and all(type(i) is int and 0<=i<len(dictionary) for i in row[1:]),"compact literal row")
        previous=row[0];used.update(row[1:]);v=[dictionary[i] for i in row[1:]]
        if pi is not None:v.insert(pi,None)
        require(group_key(which,v,keys)==data["group"],"association shard grouping")
        ccn,st,status=h.association(which,v,keys)
        yield (row[0],h.canonical(v),1 if pi is not None else None,ccn,st,status)
    require(len(used)==len(dictionary),"unused dictionary literal")

def summary(which,iterables,keys,p):
    r=h.Reconciliation(which,keys)
    for row in heapq.merge(*iterables,key=lambda x:x[0]):r.add(row)
    s=r.summary(p["rows"],h.phone_index(which) is None)
    require(s["projected_rows_sha256"]==p["literal"] and s["source_columns"]==p["columns"] and s["distinct_exact_directory_candidates"]==p["providers"] and s["exact_literal_columns"]==p["public_fields"]==len(public_fields(which)),"exact literal and association parity")
    require(s["association_states"]==p["association_states"] and s["distinct_reported_provider_keys"]==p["reported_provider_keys"],"exact association state counts")
    if h.phone_index(which) is not None:require(s["field_value_states"]["Telephone Number"]==p["phone_presence_states"],"private presence proof")
    return {"rows":p["rows"],"public_fields":len(public_fields(which)),"literal_sha256":p["literal"],"distinct_exact_directory_candidates":p["providers"],"distinct_reported_provider_keys":p["reported_provider_keys"],"association_states":s["association_states"],"field_value_states":{k:v for k,v in s["field_value_states"].items() if k!="Telephone Number"},"period_counts":s["period_counts"],"named_period_counts":s["named_period_counts"],"fiscal_year_literals":s["fiscal_year_literals"],"distinct_measure_literals":s["distinct_measure_literals"]}

def verify_pack(root,pins,keys):
    require(root.is_dir() and not root.is_symlink() and {v.name for v in root.iterdir()}=={"manifest.json","shards"},"pack boundary")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"pack paths")
    m=delivery.decode(mp.read_bytes())
    require(set(m)=={"format_version","scope","sources","shards","summary"} and m["format_version"]==1 and m["scope"]==SCOPE and m["sources"]=={k:metadata(k,p) for k,p in pins.items()} and set(m["summary"])==set(pins) and type(m["shards"]) is dict and {v.name for v in sd.iterdir()}=={v+".json" for v in m["shards"]},"manifest")
    groups=defaultdict(list);total=0
    for name,p in m["shards"].items():
        require(re.fullmatch(r"payment-(?:mspb-(?:hospital|precision|state|national)|hrrp|hac|vbp-(?:total|efficiency|clinical|safety|engagement|table[1-4]))-(?:matched-[A-Z]{2}|unmatched-[A-Z]{2}|ccn-only|all)",name) is not None and set(p)=={"bytes","sha256","rows","dataset","group"} and name==p["dataset"]+"-"+p["group"] and p["dataset"] in pins and type(p["bytes"]) is int and 0<p["bytes"]<=MAX_SHARD,"shard metadata")
        path=sd/(name+".json");require(path.is_file() and not path.is_symlink() and path.stat().st_size==p["bytes"] and sha(path)==p["sha256"],"shard hash")
        d=delivery.decode(path.read_bytes());require(set(d)=={"format_version","dataset","group","source_sha256","dictionary","rows"} and d["format_version"]==1 and d["dataset"]==p["dataset"] and d["group"]==p["group"] and d["source_sha256"]==pins[p["dataset"]]["source"] and len(d["rows"])==p["rows"],"shard contract")
        groups[p["dataset"]].append(reverse(p["dataset"],d,keys));total+=p["bytes"]
    require(set(groups)==set(pins) and total<=MAX_TOTAL,"candidate population and bound")
    summaries={k:summary(k,groups[k],keys,p) for k,p in pins.items()}
    require(summaries==m["summary"],"manifest summary")
    return {"status":"PASS","manifest_sha256":sha(mp),"source_rows":sum(p["rows"] for p in pins.values()),"shards":len(m["shards"]),"shard_bytes":total,"summary":summaries,"publisher_downloads":0,"azure_writes":0,"public_app_deployed":False}

def build(store,national,out,pins,keys):
    require(not out.exists() and not out.is_symlink(),"fresh output")
    out.mkdir(mode=0o700);(out/"shards").mkdir(mode=0o700)
    m={"format_version":1,"scope":SCOPE,"sources":{k:metadata(k,p) for k,p in pins.items()},"shards":{},"summary":{}}
    for which,p in sorted(pins.items()):
        with tempfile.TemporaryDirectory(prefix="cms-payment-candidate-") as td:
            root=Path(td)
            print("CMS_PAYMENT_PHASE",which,"restore",flush=True)
            rec=h.restore(store,national,which,p["source"],root,keys if h.provider_grain(which) else set())
            require(rec["status"]=="COMPLETE" and rec["sha256_readback"] is True and rec["public_promotion"] is False and rec["source_sha256"]==p["source"] and rec["summary"]["projected_rows_sha256"]==p["literal"] and {f["path"]:f["sha256"] for f in rec["files"]}=={"projection.sqlite3":p["db"],"audit.json":p["audit"]},"exact independently read archive")
            print("CMS_PAYMENT_PHASE",which,"project",flush=True)
            with closing(sqlite3.connect((root/"restored.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
                groups=project(which,h.table_read(db),keys)
            for group,s in sorted(groups.items()):
                name=which+"-"+group;path=out/"shards"/(name+".json")
                raw=encode_shard(s.data(which,group,p["source"]))
                if not 0<len(raw)<=MAX_SHARD:
                    print("CMS_PAYMENT_SHARD_BOUND",json.dumps({"dataset":which,"group":group,"bytes":len(raw),"rows":len(s.rows),"limit":MAX_SHARD}),flush=True)
                    raise ValueError("shard size")
                path.write_bytes(raw);m["shards"][name]={"bytes":len(raw),"sha256":sha(path),"rows":len(s.rows),"dataset":which,"group":group}
            print("CMS_PAYMENT_PHASE",which,"reconcile",flush=True)
            m["summary"][which]=summary(which,[reverse(which,s.data(which,g,p["source"]),keys) for g,s in groups.items()],keys,p)
            del groups
    (out/"manifest.json").write_bytes(a.encode(m))
    print("CMS_PAYMENT_PHASE","all","verify",flush=True)
    return verify_pack(out,pins,keys)

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path);p.add_argument("--receipt",type=Path);args=p.parse_args()
    try:
        pins=proof();keys=offline_keys()
        if args.verify:
            require(args.receipt is None,"verify only")
            print("CMS_HOSPITAL_PAYMENT_CANDIDATE_RECHECK",json.dumps(verify_pack(args.verify,pins,keys),sort_keys=True),flush=True);return
        require(args.receipt and not args.receipt.exists() and not args.build.exists() and not args.receipt.resolve().is_relative_to(ROOT) and not args.build.resolve().is_relative_to(ROOT),"isolated output")
        a.run_key(os.environ);os.umask(0o077);store=h.storage.SourceAzure(os.environ)
        try:
            store.private();national=h.storage.national_manifest(store);require(h.directory_keys(store,national)==keys,"verified directory keys")
            result=build(store,national,args.build,pins,keys);h.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("CMS_HOSPITAL_PAYMENT_CANDIDATE_BUILD",json.dumps(result,sort_keys=True),flush=True)
    except Exception as error:
        # Report only type and traceback function/line locations; never exception text or source rows.
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        p.exit(1,"CMS payment candidate stopped; "+json.dumps({"type":type(error).__name__,"locations":locations},sort_keys=True)+"; no private values or public promotion.\n")

if __name__=="__main__":main()
