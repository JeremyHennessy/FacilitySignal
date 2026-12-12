"""Offline CMS original indicator candidate; never publishes or changes current packs."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from zipfile import ZipFile

import facilitysignal as legacy
from scripts import build_cms_nursing_regulatory as projection
from scripts.verify_nursing_archive_members import require, verify

ROOT=Path(__file__).resolve().parents[1]
PACK=ROOT/"web/cms-nursing-regulatory"
PIN="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
LITERALS=["Inspection Cycle","Standard Deficiency","Complaint Deficiency","Infection Control Inspection Deficiency","Citation under IDR","Citation under IIDR"]
def sha(raw):return hashlib.sha256(raw).hexdigest()

def checked_literals(row):
    cycle, *flags=(row[x] for x in LITERALS)
    require(cycle in ('1','2','3') and all(x in ('Y','N') for x in flags),
            "original indicator or cycle outside qualified literal domain")
    return (cycle,*flags)

def save_offline_candidate(path, pack, payloads, summaries):
    require(not path.exists() and not path.is_symlink(), "candidate destination already exists")
    require(not path.resolve().is_relative_to(ROOT), "private candidate must be outside the repository")
    path.mkdir(mode=0o700)
    (path/"shards").mkdir(mode=0o700)
    inventory={}
    for bucket, rows in sorted(payloads.items()):
        shard={"format_version":1,"edition":pack["release"],"bucket":bucket,"records":rows}
        raw=projection.encode(shard)
        require(0<len(raw)<=2*1024*1024, "indicator shard size")
        f=path/"shards"/(bucket+".json")
        f.write_bytes(raw)
        require(f.read_bytes()==raw, "candidate shard readback")
        inventory[bucket]={"sha256":sha(raw),"bytes":len(raw),"providers":len(rows),
                           "rows":{source:sum(len(v[source]) for v in rows.values()) for source in summaries}}
    require(set(inventory)==set(pack["shards"]), "candidate shard set")
    require(sum(a["bytes"] for a in inventory.values())<=32*1024*1024, "indicator pack size")
    for s,x in summaries.items():
        require(sum(a["rows"][s] for a in inventory.values())==x["rows"]["verified_positional_rows"], "candidate rows")
    out={"format_version":1,"edition":pack["release"],"base_pack_sha256":PIN,
         "directory_sha256":pack["directory_sha256"],"original_fields":["source_ordinal",*LITERALS],
         "published":False,"scope":"Private offline candidate. CMS reported source indicators, not event identities or present status.",
         "sources":summaries,"shards":inventory}
    raw=projection.encode(out)
    (path/"manifest.json").write_bytes(raw)
    return {"manifest_sha256":sha(raw),"total_shard_bytes":sum(x["bytes"] for x in inventory.values()),"shards":len(inventory)}

def run(archive_path, output=None):
    lock=json.loads((ROOT/"research/snapshot_release_20261125.json").read_text())
    profiles=json.loads((ROOT/"research/care_compare_citations_raw_field_profiles_20261126.json").read_text())
    manifest_raw=(PACK/"manifest.json").read_bytes()
    require(sha(manifest_raw)==PIN, "archive-to-current projection mismatch")
    pack=json.loads(manifest_raw)
    d=(ROOT/"web/public-directory/nursing.json").read_bytes()
    require(sha(d)==pack["directory_sha256"], "archive-to-current projection mismatch")
    allow={x["ccn"]:x["state"] for x in json.loads(d)["records"]}
    require(len(allow)==pack["provider_records"], "archive-to-current projection mismatch")
    summaries={}; payloads=defaultdict(dict) if output is not None else None
    with ZipFile(archive_path) as z:
        proof=verify(z,lock,profiles,require_manifest=True)
        for source,dataset in projection.history.CITATIONS.items():
            src=proof["sources"][dataset]
            require(pack["sources"][source]["source_sha256"]==src["sha256"], "archive-to-current projection mismatch")
            index=defaultdict(list); raw_hashes=set()
            with z.open(src["publisher_manifest_member"]["member"]) as f, io.TextIOWrapper(f,encoding="utf-8-sig",newline="") as t:
                for ordinal,row in enumerate(csv.DictReader(t,strict=True),1):
                    cleaned={legacy.clean_key(k):v.strip() for k,v in row.items()}
                    converted=legacy.normalize_finding(dataset,cleaned)
                    _,h,ccn,_,state,*values=converted
                    require(allow[ccn]==state and h not in raw_hashes, "archive-to-current projection mismatch")
                    raw_hashes.add(h)
                    projected=tuple(projection.citation_row(source,*values))
                    literals=checked_literals(row)
                    index[ccn].append((-date.fromisoformat(values[0]).toordinal(),h,ordinal,projected,literals))
            counts=Counter(); bridge=hashlib.sha256(); supported=set()
            for bucket,meta in sorted(pack["shards"].items()):
                raw=(PACK/"shards"/f"{bucket}.json").read_bytes()
                require(len(raw)==meta["bytes"] and sha(raw)==meta["sha256"], "archive-to-current projection mismatch")
                body=json.loads(raw);assert body["bucket"]==bucket and body["release"]==pack["release"]
                for ccn,current in sorted(body["records"].items()):
                    require(ccn not in supported and projection.bucket(ccn,allow[ccn])==bucket, "archive-to-current projection mismatch")
                    supported.add(ccn)
                    originals=sorted(index.get(ccn,[]))
                    observed=current[source]
                    require(len(originals)==len(observed), "archive-to-current projection mismatch")
                    groups=defaultdict(list)
                    for slot,((_,h,ordinal,row,literals),obs) in enumerate(zip(originals,observed)):
                        require(list(row)==obs, "archive-to-current projection mismatch")
                        counts["verified_positional_rows"]+=1
                        if payloads is not None:
                            payloads[bucket].setdefault(ccn,{}).setdefault(source,[]).append([ordinal,*literals])
                        groups[row].append(literals)
                        bridge.update(json.dumps([ccn,allow[ccn],slot,ordinal,h],separators=(",",":")).encode()+b"\n")
                    if payloads is not None:
                        payloads[bucket].setdefault(ccn,{}).setdefault(source,[])
                    for signatures in groups.values():
                        if len(signatures)>1:
                            counts["duplicate_normalized_groups"]+=1
                            counts["duplicate_normalized_rows"]+=len(signatures)
                            if len(set(signatures))>1:
                                counts["groups_with_different_priority_literals"]+=1
                                counts["rows_in_groups_with_different_priority_literals"]+=len(signatures)
            require(supported==set(allow) and counts["verified_positional_rows"]==src["rows"]==len(raw_hashes), "archive-to-current projection mismatch")
            summaries[source]={"rows":dict(counts),"bridge_digest":bridge.hexdigest(),"source_sha256":src["sha256"]}
    result={"mode":"source_ordinal_read_only_no_admission","pack_sha256":PIN,"shards_verified":len(pack["shards"]),"families":summaries}
    if output is not None:
        result["offline_candidate"]=save_offline_candidate(output,pack,payloads,summaries)
    return result
if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("archive",type=Path)
    parser.add_argument("--private-output",type=Path);args=parser.parse_args()
    print(json.dumps(run(args.archive,args.private_output),indent=2,sort_keys=True))
