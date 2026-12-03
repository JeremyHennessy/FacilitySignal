"""Extend the verified existing Blob delivery release with one held-field-safe ASC factual pack.

Reuse the prior eighteen immutable ZIPs exactly. No publisher calls, no new namespace,
no public deployment, no modification of earlier release receipts or pointers.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile

from scripts import regulatory_blob_delivery as d

PIN=d.ROOT/"research/cms_hospital_catalog_blob_delivery_receipt_20261202.json"
PRIOR="fa72182fee252039d35ab01442c736ec70cc6ecb87cc3c7aa179527a6357084e"
PRIOR_RECEIPT="974ca4bcc4539f9da67e3ced131524eb3bb6f5e33b172a047f6da17e8f833fca"


def prior_index(store):
    p=d.decode(PIN.read_bytes())
    d.require(p["release"]==PRIOR and p["receipt_sha256"]==PRIOR_RECEIPT
              and p["independent_artifact_byte_rehash"] is True and p["independent_receipt_shared_field_parity"] is True and p["public_promotion"] is False,
              "prior receipt pin")
    prefix=d.PREFIX+"/"+PRIOR
    rec,h,_=d.read_small(store,prefix+"/complete.json",PRIOR_RECEIPT)
    idx,checksum,head=d.read_small(store,prefix+"/files/index.json",PRIOR)
    d.validate_index(idx)
    d.validate_receipt(rec,PRIOR,d.records(idx,{"path":"index.json","bytes":head["bytes"],"sha256":checksum}))
    d.require(h==PRIOR_RECEIPT and set(idx["packs"])==set(d.eighteen_specs())
              and idx["source_observations"]==3996601 and idx["shards"]==3202,"prior delivery identity")
    return idx


def extend(store,candidate,stage):
    old=prior_index(store)
    stage.mkdir(mode=0o700)
    for name,item in sorted(old["packs"].items()):
        f=item["archive"]
        d.fetch_verified(store,d.PREFIX+"/"+PRIOR+"/files/"+f["path"],f,stage/f["path"])
    packs=dict(old["packs"])
    for path,name in ((candidate,d.ASC_FACTUAL_NAME),):
        q=d.qualification(path,name)
        f=d.pack(path,name,stage/(name+".zip"))
        packs[name]={"archive":f,"qualification":q}
    index={**old,"packs":packs,
           "source_observations":old["source_observations"]+5786,
           "shards":old["shards"]+54}
    d.validate_index(index)
    raw=d.a.encode(index)
    (stage/"index.json").write_bytes(raw)
    return index,d.digest(raw)


def compare(old,new):
    d.validate_index(old);d.validate_index(new)
    d.require(set(old["packs"])==set(d.eighteen_specs()) and set(new["packs"])==set(d.nineteen_specs())
              and all(new["packs"][k]==v for k,v in old["packs"].items())
              and new["source_observations"]==old["source_observations"]+5786
              and new["shards"]==old["shards"]+54,"prior pack preservation")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--publish",type=Path);g.add_argument("--restore")
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    try:
        d.require(not args.output.exists() and not args.receipt.exists()
                  and not args.output.resolve().is_relative_to(d.ROOT)
                  and not args.receipt.resolve().is_relative_to(d.ROOT),"isolated output")
        run,commit=d.a.run_key(os.environ);os.umask(0o077)
        store=d.RegulatoryAzure(os.environ)
        try:
            store.private()
            old=prior_index(store)
            if args.publish:
                with tempfile.TemporaryDirectory(prefix="hospital-asc-factual-delivery-") as temp:
                    stage=Path(temp)/"stage"
                    idx,release=extend(store,args.publish,stage)
                    compare(old,idx)
                    result=d.publish(store,stage,idx,release,args.output,run,commit)
            else:
                result=d.restore(store,args.restore,args.output)
            idx=d.decode((args.output/"regulatory-release-index.json").read_bytes())
            compare(old,idx)
            d.require(d.digest(d.a.encode(idx))==result["release"],"restored release")
            result.update(prior_release=PRIOR,prior_eighteen_zip_hashes_unchanged=True,
                          asc_manifest_sha256=d.ASC_FACTUAL_SPEC[0],asc_source_rows=5786,asc_dataset_count=1,
                          publisher_downloads=0)
            with args.receipt.open("xb") as out:out.write(d.a.encode(result))
            print("CMS_ASC_FACTUAL_BLOB_DELIVERY",json.dumps({k:v for k,v in result.items() if k!="receipt"},sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,"ASC factual delivery qualification stopped; no release acceptance.\n")

if __name__=="__main__":main()
