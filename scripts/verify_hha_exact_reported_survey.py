"""Check the HHA survey-link selector against an exact admitted Pages artifact."""
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import json
import re
import subprocess
import tarfile

PIN = "5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243"
SOURCE = "6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56"
PREFIX = "web/cms-qcor-hha-factual/"
HOME = Path(__file__).resolve().parents[1]
WORKER = r"""
const fs=require("node:fs");
const src=fs.readFileSync(process.argv[1],"utf8");
const definitions=src.match(/^function fiscalDate.*$/m)?.[0]+"\n"+
     src.slice(src.indexOf("const hhaSurveyRoot="),src.indexOf("const hhaSurveyFields="))+
     src.match(/^const hhaSurveyAuthorities=.*$/m)?.[0]+"\n"+
     src.slice(src.indexOf("const hhaSurveyRefKeys="),src.indexOf("function renderHhaSurveyRows("));
const input=JSON.parse(fs.readFileSync(0,"utf8"));
const choose=new Function("rows",definitions+"return rows.map(x=>{const t=hhaSurveyRowRef(x);"+
     "if(!t)return null;for(const k of hhaSurveyRefKeys){const bad={...t,[k]:t[k]+'x'};"+
     "if(hhaSurveyRefMatches(x,bad))throw Error('accept changed key');}"+
     "if(hhaSurveyRef(new URLSearchParams([...Object.entries(t),['event','duplicate']]))!==null)throw Error('accept duplicate');"+
     "if(!hhaSurveyRefMatches(x,t))throw Error('round-trip failed');"+
     "return hhaSurveyRefKeys.map(k=>t[k]);});");
process.stdout.write(JSON.stringify(choose(input)));
"""
def independent_key(x):
    if x[27] is not True or x[11] != "qualified":
        return None
    if x[25] not in {"posted_ao_hha_factual_review_candidate","posted_sa_factual_review_candidate"}:
        raise ValueError("unexpected admitted candidate authority")
    if not re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*",x[10]) or len(x[10]) > 64:
        raise ValueError("unexpected qualifying event")
    return [x[1],x[4],x[10],x[9],x[6],SOURCE]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("pages_tar",type=Path)
    p.add_argument("--product",type=Path,default=HOME/"product/product.js")
    a=p.parse_args()
    groups=defaultdict(list)
    raw_scope=candidates=0
    with tarfile.open(a.pages_tar) as archive:
        members={m.name.removeprefix("./"):m for m in archive.getmembers()}
        def fetch(name,pin):
            raw=archive.extractfile(members[PREFIX+name]).read()
            assert sha256(raw).hexdigest()==pin,name
            return json.loads(raw)
        manifest=fetch("manifest.json",PIN)
        for state,entry in sorted(manifest["shards"].items()):
            o=fetch("shards/"+state+".json",entry["sha256"])
            assert o["source_sha256"]==SOURCE and o["state"]==state and len(o["rows"])==entry["rows"]
            rows=o["rows"]
            check = subprocess.run(["node","-e",WORKER,str(a.product)],input=json.dumps(rows),
                                   capture_output=True,text=True,check=True)
            actual=json.loads(check.stdout)
            expected=[independent_key(x) for x in rows]
            assert actual==expected,state
            raw_scope+=len(rows)
            for x,k in zip(rows,expected):
                if k is not None:
                    candidates+=1
                    groups[tuple(k)].append(x[0])
    assert (raw_scope,candidates,len(groups))==(134770,118557,25398)
    selected=("MI","239074","63897-H1","2024-08-01","State Agency",SOURCE)
    assert groups[selected]==list(range(56276,56284))
    print(json.dumps({"source":"FS-032","shards":len(manifest["shards"]),"rows":raw_scope,
          "directory_candidate_rows_with_exact_key":candidates,"reported_groups":len(groups),
          "multirow_groups":sum(len(x)>1 for x in groups.values()),
          "rejecting_mutations_per_matched_row":7,"mi_fixture_row_ordinals":groups[selected]},indent=2))
if __name__=="__main__":
    main()
