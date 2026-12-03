"""Extend the exact verified nineteen-pack release with the final three current CMS catalog packs.

Reuse every prior immutable ZIP and qualification record. No publisher downloads,
new storage namespace, serving-pointer mutation or public promotion.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile

from scripts import regulatory_blob_delivery as d

PRIOR="3048b3c66116862cd54cc53d04d80b2c5adbb3c8fe8119d70a7af476fed73113"
PRIOR_RECEIPT="3cf950bcea4a86ce0077dc92caf9aff24f19d1c90f168ce5dfc19beceac9843e"
PRIOR_PIN=d.ROOT/"research/cms_hospital_asc_factual_blob_delivery_receipt_20261203.json"
CANDIDATE_PIN=d.ROOT/"research/cms_hospital_final_catalog_candidate_receipts_20261203.json"
ADDED_ROWS=123238
ADDED_SHARDS=276

def proof():
    p=d.decode(CANDIDATE_PIN.read_bytes())
    d.require(p["status"]=="PASS" and p["independent_artifact_byte_rehash"] is True
              and p["independent_projection_reconciliation"] is True and p["public_promotion"] is False
              and p["source_observations"]==ADDED_ROWS and p["shards"]==ADDED_SHARDS
              and set(p["packs"])==set(d.FINAL_CANDIDATES),"independent candidate evidence")
    for name,c in p["packs"].items():
        spec=d.twentytwo_specs()[name]
        d.require(c["manifest_sha256"]==spec[0] and c["rows"]==spec[1] and c["shards"]==spec[4]
                  and c["staged_commit"]==d.FINAL_CANDIDATES[name],"exact candidate pins")
    d.require(sum(c["datasets"] for c in p["packs"].values())==12,"complete remaining current catalog scope")
    return p

def prior_index(store):
    p=d.decode(PRIOR_PIN.read_bytes())
    d.require(p["release"]==PRIOR and p["receipt_sha256"]==PRIOR_RECEIPT
              and p["packs"]==19 and p["independent_artifact_byte_rehash"] is True
              and p["independent_receipt_shared_field_parity"] is True and p["independent_prior_zip_map_equality"] is True
              and p["public_promotion"] is False,"exact prior receipt")
    prefix=d.PREFIX+"/"+PRIOR
    rec,h,_=d.read_small(store,prefix+"/complete.json",PRIOR_RECEIPT)
    idx,checksum,head=d.read_small(store,prefix+"/files/index.json",PRIOR)
    d.validate_index(idx)
    d.validate_receipt(rec,PRIOR,d.records(idx,{"path":"index.json","bytes":head["bytes"],"sha256":checksum}))
    d.require(h==PRIOR_RECEIPT and set(idx["packs"])==set(d.nineteen_specs())
              and idx["source_observations"]==4002387 and idx["shards"]==3256,"prior delivery identity")
    return idx

def compare(old,new):
    d.validate_index(old);d.validate_index(new)
    d.require(set(old["packs"])==set(d.nineteen_specs()) and set(new["packs"])==set(d.twentytwo_specs())
              and all(new["packs"][k]==v for k,v in old["packs"].items())
              and new["source_observations"]==old["source_observations"]+ADDED_ROWS
              and new["shards"]==old["shards"]+ADDED_SHARDS,"prior pack preservation")

def extend(store,candidates,stage):
    proof()
    old=prior_index(store)
    d.require(set(candidates)==set(d.FINAL_CANDIDATES),"exact candidate set")
    stage.mkdir(mode=0o700)
    for name,item in sorted(old["packs"].items()):
        f=item["archive"]
        d.fetch_verified(store,d.PREFIX+"/"+PRIOR+"/files/"+f["path"],f,stage/f["path"])
    packs=dict(old["packs"])
    for name,path in sorted(candidates.items()):
        q=d.qualification(path,name)
        f=d.pack(path,name,stage/(name+".zip"))
        packs[name]={"archive":f,"qualification":q}
    index={**old,"packs":packs,"source_observations":old["source_observations"]+ADDED_ROWS,
           "shards":old["shards"]+ADDED_SHARDS}
    compare(old,index)
    raw=d.a.encode(index);(stage/"index.json").write_bytes(raw)
    return index,d.digest(raw)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--publish",nargs=3,type=Path,metavar=("STRUCTURED","VHA","UPDATE"))
    g.add_argument("--restore")
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    try:
        proof()
        d.require(not args.output.exists() and not args.receipt.exists()
                  and not args.output.resolve().is_relative_to(d.ROOT)
                  and not args.receipt.resolve().is_relative_to(d.ROOT),"isolated output")
        run,commit=d.a.run_key(os.environ);os.umask(0o077)
        store=d.RegulatoryAzure(os.environ)
        try:
            store.private();old=prior_index(store)
            if args.publish:
                candidates=dict(zip((d.REMAINING_STRUCTURED_NAME,d.REMAINING_VHA_NAME,d.UPDATE_CELL_NAME),args.publish))
                with tempfile.TemporaryDirectory(prefix="hospital-final-catalog-delivery-") as td:
                    stage=Path(td)/"stage";idx,release=extend(store,candidates,stage)
                    compare(old,idx)
                    result=d.publish(store,stage,idx,release,args.output,run,commit)
            else:
                result=d.restore(store,args.restore,args.output)
            idx=d.decode((args.output/"regulatory-release-index.json").read_bytes())
            compare(old,idx)
            d.require(d.digest(d.a.encode(idx))==result["release"],"restored release")
            result.update(prior_release=PRIOR,prior_nineteen_zip_hashes_unchanged=True,
                          final_catalog_dataset_count=12,final_catalog_source_rows=ADDED_ROWS,
                          final_catalog_shards=ADDED_SHARDS,
                          final_manifest_sha256={k:d.twentytwo_specs()[k][0] for k in d.FINAL_CANDIDATES},
                          publisher_downloads=0)
            with args.receipt.open("xb") as out:out.write(d.a.encode(result))
            print("CMS_FINAL_CATALOG_BLOB_DELIVERY",json.dumps({k:v for k,v in result.items() if k!="receipt"},sort_keys=True),flush=True)
        finally:store.close()
    except Exception as error:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        p.exit(1,"Final catalog delivery qualification stopped; "+json.dumps({"type":type(error).__name__,"locations":locations})+"; no release acceptance.\n")

if __name__=="__main__":main()
