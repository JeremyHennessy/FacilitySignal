"""Append the independently qualified CLIA pack to the exact verified 22-pack release.

Reuse every prior immutable ZIP/qualification. Create-only delivery in the
existing private namespace; no new publisher requests, public promotion or
serving pointer mutation.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile
from scripts import regulatory_blob_delivery as d

PRIOR="242d74c8b082dff275da926d47a376e5d6e5b9d204b01d38229066c8ce0e63bf"
PRIOR_RECEIPT="400254b9b2c3987344b881a4debc2e27f517c61ca6d044fb721802ff8a157f4a"
PRIOR_PIN=d.ROOT/"research/cms_hospital_final_catalog_blob_delivery_receipt_20261203.json"
CANDIDATE_PIN=d.ROOT/"research/qcor_clia_candidate_receipt_20261203.json"
ADDED_ROWS=187643
ADDED_SHARDS=56
ROWS=4313268
SHARDS=3588

def proof():
    p=d.decode(CANDIDATE_PIN.read_bytes())
    d.require(p["status"]=="PASS" and p["independent_artifact_byte_rehash"] is True
              and p["independent_shard_byte_state_row_reconciliation"] is True
              and p["staged_commit"]==d.CLIA_CANDIDATE and p["source_sha256"]==d.CLIA_SOURCE
              and p["manifest_sha256"]==d.CLIA_SPEC[0] and p["source_observations"]==ADDED_ROWS
              and p["shards"]==ADDED_SHARDS and p["shard_bytes"]==38458958
              and p["public_promotion"] is False and p["publisher_downloads"]==p["azure_writes"]==0,
              "exact independently checked candidate proof")
    return p

def prior_index(store):
    p=d.decode(PRIOR_PIN.read_bytes())
    d.require(p["release"]==PRIOR and p["receipt_sha256"]==PRIOR_RECEIPT
              and p["packs"]==22 and p["source_observations"]==4125625 and p["shards"]==3532
              and p["independent_artifact_byte_rehash"] is True
              and p["independent_receipt_shared_field_parity"] is True and p["independent_prior_zip_map_equality"] is True
              and p["public_promotion"] is False,"exact prior receipt")
    prefix=d.PREFIX+"/"+PRIOR
    rec,h,_=d.read_small(store,prefix+"/complete.json",PRIOR_RECEIPT)
    idx,checksum,head=d.read_small(store,prefix+"/files/index.json",PRIOR)
    d.validate_index(idx)
    d.validate_receipt(rec,PRIOR,d.records(idx,{"path":"index.json","bytes":head["bytes"],"sha256":checksum}))
    d.require(h==PRIOR_RECEIPT and set(idx["packs"])==set(d.twentytwo_specs())
              and idx["source_observations"]==4125625 and idx["shards"]==3532,"prior release identity")
    return idx

def compare(old,new):
    d.validate_index(old);d.validate_index(new)
    d.require(set(old["packs"])==set(d.twentytwo_specs()) and set(new["packs"])==set(d.twentythree_specs())
              and all(new["packs"][k]==v for k,v in old["packs"].items())
              and new["source_observations"]==old["source_observations"]+ADDED_ROWS==ROWS
              and new["shards"]==old["shards"]+ADDED_SHARDS==SHARDS,"prior pack preservation")

def extend(store,candidate,stage):
    proof()
    old=prior_index(store)
    q=d.qualification(candidate,d.CLIA_NAME)
    stage.mkdir(mode=0o700)
    for name,item in sorted(old["packs"].items()):
        f=item["archive"]
        d.fetch_verified(store,d.PREFIX+"/"+PRIOR+"/files/"+f["path"],f,stage/f["path"])
    packs=dict(old["packs"])
    f=d.pack(candidate,d.CLIA_NAME,stage/(d.CLIA_NAME+".zip"))
    packs[d.CLIA_NAME]={"archive":f,"qualification":q}
    idx={**old,"packs":packs,"source_observations":old["source_observations"]+ADDED_ROWS,
         "shards":old["shards"]+ADDED_SHARDS}
    compare(old,idx)
    raw=d.a.encode(idx);(stage/"index.json").write_bytes(raw)
    return idx,d.digest(raw)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--publish",type=Path);g.add_argument("--restore")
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
                with tempfile.TemporaryDirectory(prefix="clia-delivery-") as td:
                    stage=Path(td)/"stage";idx,release=extend(store,args.publish,stage)
                    compare(old,idx)
                    result=d.publish(store,stage,idx,release,args.output,run,commit)
            else:
                result=d.restore(store,args.restore,args.output)
            idx=d.decode((args.output/"regulatory-release-index.json").read_bytes())
            compare(old,idx)
            d.require(d.digest(d.a.encode(idx))==result["release"],"restored release")
            result.update(prior_release=PRIOR,prior_twentytwo_zip_hashes_unchanged=True,
                          clia_source_rows=ADDED_ROWS,clia_shards=ADDED_SHARDS,
                          clia_manifest_sha256=d.CLIA_SPEC[0],clia_source_sha256=d.CLIA_SOURCE,
                          publisher_downloads=0)
            with args.receipt.open("xb") as out:out.write(d.a.encode(result))
            print("QCOR_CLIA_BLOB_DELIVERY",json.dumps({k:v for k,v in result.items() if k!="receipt"},sort_keys=True),flush=True)
        finally:store.close()
    except Exception as error:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        p.exit(1,"CLIA delivery qualification stopped; "+json.dumps({"type":type(error).__name__,"locations":locations})+"; no release acceptance.\n")

if __name__=="__main__":main()
