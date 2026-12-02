"""Build a compact, reversible literal CMS patient-experience/reference candidate.

Restore only exact source archives; no publisher retrieval or public deployment.
Five distinct grains remain separate. No phone values/presence or patient records.
String interning is lossless and independently reverses to the archived projection hash.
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

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/"research/cms_hospital_reference_hcahps_receipts_20261202.json"
SCOPE="Publisher aggregate HCAHPS hospital, state, national, and CMS reference rows. Not individual patient reviews, unique survey respondents, current quality, clinical risk, compliance, or physical properties. Survey counts recur across measures; never sum across rows. Dates and footnotes are original literals. Hospital telephone field omitted under existing policy."
MAX_SHARD=8*1024*1024
MAX_TOTAL=128*1024*1024

def proof():
    p=delivery.decode(PROOF.read_bytes())
    require(p["source_edition"]==h.RELEASE and p["workflow_run"]==46905958752 and p["exact_archive_readback_receipts_equal"] is True and p["receipt_zip_hashes_verified"] is True and p["publisher_downloads_readback"]==0 and p["independent_sqlite_reconciliation"] is True and p["public_promotion"] is False and set(p["datasets"])==set(h.SPECS),"source receipt proof")
    for k,v in p["datasets"].items():
        key,ident,fields,n,grain=h.scope(k)
        require((n is None or v["rows"]==n) and v["columns"]==len(fields) and v["rows"]>0 and all(re.fullmatch(r"[a-f0-9]{64}",v[f]) is not None for f in ("source","literal","db","audit","archive_sha256","readback_sha256")),"source pins")
    return p["datasets"]

def public_fields(which):
    return [x for x in h.inventory(which) if x["field"]!="Telephone Number"]

def metadata(which,p):
    _,ident,fields,n,grain=h.scope(which)
    return {"dataset_id":ident,"source_sha256":p["source"],"edition":h.RELEASE,"source_url":"https://data.cms.gov/provider-data/dataset/"+ident,"grain":grain,
            "fields":[{k:f[k] for k in ("ordinal","field","grain","type","unit","definition_basis","measurement_period","missingness","dictionary")} for f in public_fields(which)],
            "withheld_fields":["Telephone Number"] if which=="hospital" else []}

class Shard:
    def __init__(self):
        self.lookup={};self.dictionary=[];self.rows=[]
    def add(self,ordinal,values):
        row=[ordinal]
        for v in values:
            require(isinstance(v,str),"public literal")
            if v not in self.lookup:
                self.lookup[v]=len(self.dictionary);self.dictionary.append(v)
            row.append(self.lookup[v])
        self.rows.append(row)
    def data(self,which,group,source):
        return {"format_version":1,"dataset":which,"group":group,"source_sha256":source,"dictionary":self.dictionary,"rows":self.rows}

def encode_shard(data):
    # Lossless canonical compact JSON. Whitespace is not part of any source literal.
    return (json.dumps(data,sort_keys=True,ensure_ascii=True,separators=(",",":"))+"\n").encode("ascii")

def group_key(which,values):
    return values[4].strip().upper() if which=="hospital" else "all"

def project(which,rows,keys):
    groups={}
    for row in rows:
        values=h.validate_row(which,row,keys)
        group=group_key(which,values)
        if which=="hospital":
            require(row[2]==1 and row[5]=="one_exact_ccn_state_candidate" and re.fullmatch(r"[A-Z]{2}",group) is not None,"exact archived hospital association and presence")
            values=values[:7]+values[8:]
        groups.setdefault(group,Shard()).add(row[0],values)
    return groups

def reverse(which,data,keys):
    dictionary=data["dictionary"];rows=data["rows"]
    require(type(dictionary) is list and all(type(v) is str for v in dictionary) and len(set(dictionary))==len(dictionary) and type(rows) is list and rows,"dictionary and rows")
    n=len(public_fields(which));used=set();previous=0
    for row in rows:
        require(type(row) is list and len(row)==n+1 and type(row[0]) is int and row[0]>previous and all(type(i) is int and 0<=i<len(dictionary) for i in row[1:]),"compact literal row")
        previous=row[0];used.update(row[1:]);v=[dictionary[i] for i in row[1:]]
        require(group_key(which,v[:7]+[None]+v[7:] if which=="hospital" else v)==data["group"],"shard grouping")
        if which=="hospital":v.insert(7,None)
        ccn,st,status=h.association(which,v,keys)
        if which=="hospital":require(status=="one_exact_ccn_state_candidate","exact candidate link")
        yield (row[0],h.canonical(v),1 if which=="hospital" else None,ccn,st,status)
    require(len(used)==len(dictionary),"unused dictionary literal")

def summary(which,iterables,keys,p):
    r=h.Reconciliation(which,keys)
    for row in heapq.merge(*iterables,key=lambda x:x[0]):r.add(row)
    s=r.summary(p["rows"],which!="hospital")
    require(s["projected_rows_sha256"]==p["literal"] and s["source_columns"]==p["columns"] and s["distinct_exact_directory_candidates"]==p["providers"] and s["exact_literal_columns"]==len(public_fields(which)),"exact literal and association parity")
    require(s["association_states"]==({"one_exact_ccn_state_candidate":p["rows"]} if which=="hospital" else {"not_provider_grain":p["rows"]}),"grain reconciliation")
    if which=="hospital":require(s["field_value_states"]["Telephone Number"]=={"present":p["rows"]},"private presence proof")
    return {"rows":p["rows"],"public_fields":len(public_fields(which)),"literal_sha256":p["literal"],"distinct_exact_directory_candidates":p["providers"],"association_states":s["association_states"],"field_value_states":{k:v for k,v in s["field_value_states"].items() if k!="Telephone Number"},"period_counts":s["period_counts"],"distinct_measure_literals":s["distinct_measure_literals"]}

def offline_keys():
    path=ROOT/h.h.DIRECTORY
    require(sha(path)==h.h.DIRECTORY_SHA,"exact directory")
    keys={(v["ccn"],v["state"]) for v in json.loads(path.read_bytes())["records"]}
    require(len(keys)==h.h.COUNT,"directory population")
    return keys

def verify_pack(root,pins,keys):
    require(root.is_dir() and not root.is_symlink() and {v.name for v in root.iterdir()}=={"manifest.json","shards"},"pack boundary")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"pack paths")
    m=delivery.decode(mp.read_bytes())
    require(set(m)=={"format_version","scope","sources","shards","summary"} and m["format_version"]==1 and m["scope"]==SCOPE and m["sources"]=={k:metadata(k,p) for k,p in pins.items()} and set(m["summary"])==set(pins) and type(m["shards"]) is dict and {v.name for v in sd.iterdir()}=={v+".json" for v in m["shards"]},"manifest")
    groups=defaultdict(list);total=0
    for name,p in m["shards"].items():
        require(re.fullmatch(r"(?:hospital-[A-Z]{2}|(?:state|national|dates|footnote)-all)",name) is not None and set(p)=={"bytes","sha256","rows","dataset","group"} and name==p["dataset"]+"-"+p["group"] and p["dataset"] in pins and type(p["bytes"]) is int and 0<p["bytes"]<=MAX_SHARD,"shard metadata")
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
        with tempfile.TemporaryDirectory(prefix="cms-hcahps-candidate-") as td:
            root=Path(td)
            print("CMS_HCAHPS_PHASE",which,"restore",flush=True)
            rec=h.restore(store,national,which,p["source"],root,keys if which=="hospital" else set())
            require(rec["status"]=="COMPLETE" and rec["sha256_readback"] is True and rec["public_promotion"] is False and rec["source_sha256"]==p["source"] and rec["summary"]["projected_rows_sha256"]==p["literal"] and {f["path"]:f["sha256"] for f in rec["files"]}=={"projection.sqlite3":p["db"],"audit.json":p["audit"]},"exact independently read archive")
            print("CMS_HCAHPS_PHASE",which,"project",flush=True)
            with closing(sqlite3.connect((root/"restored.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
                groups=project(which,h.table_read(db),keys)
            for group,s in sorted(groups.items()):
                name=which+"-"+group;path=out/"shards"/(name+".json")
                raw=encode_shard(s.data(which,group,p["source"]))
                if not 0<len(raw)<=MAX_SHARD:
                    print("CMS_HCAHPS_SHARD_BOUND",json.dumps({"dataset":which,"group":group,"bytes":len(raw),"rows":len(s.rows),"limit":MAX_SHARD}),flush=True)
                    raise ValueError("shard size")
                path.write_bytes(raw);m["shards"][name]={"bytes":len(raw),"sha256":sha(path),"rows":len(s.rows),"dataset":which,"group":group}
            print("CMS_HCAHPS_PHASE",which,"reconcile",flush=True)
            m["summary"][which]=summary(which,[reverse(which,s.data(which,g,p["source"]),keys) for g,s in groups.items()],keys,p)
            del groups
    (out/"manifest.json").write_bytes(a.encode(m))
    print("CMS_HCAHPS_PHASE","all","verify",flush=True)
    return verify_pack(out,pins,keys)

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path);p.add_argument("--receipt",type=Path);args=p.parse_args()
    try:
        pins=proof();keys=offline_keys()
        if args.verify:
            require(args.receipt is None,"verify only")
            print("CMS_HOSPITAL_REFERENCE_HCAHPS_CANDIDATE_RECHECK",json.dumps(verify_pack(args.verify,pins,keys),sort_keys=True),flush=True);return
        require(args.receipt and not args.receipt.exists() and not args.build.exists() and not args.receipt.resolve().is_relative_to(ROOT) and not args.build.resolve().is_relative_to(ROOT),"isolated output")
        a.run_key(os.environ);os.umask(0o077);store=h.storage.SourceAzure(os.environ)
        try:
            store.private();national=h.storage.national_manifest(store);require(h.directory_keys(store,national)==keys,"verified directory keys")
            result=build(store,national,args.build,pins,keys);h.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("CMS_HOSPITAL_REFERENCE_HCAHPS_CANDIDATE_BUILD",json.dumps(result,sort_keys=True),flush=True)
    except Exception as error:
        # Report only type and traceback function/line locations; never exception text or source rows.
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        p.exit(1,"CMS patient-experience/reference candidate stopped; "+json.dumps({"type":type(error).__name__,"locations":locations},sort_keys=True)+"; no private values or public promotion.\n")

if __name__=="__main__":main()
