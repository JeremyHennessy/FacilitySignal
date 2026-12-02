"""Extend the verified existing Blob delivery release with one hospital factual pack.

Reuse the prior twelve immutable ZIPs exactly. No publisher calls, no new namespace,
no public deployment, no modification of earlier release receipts or pointers.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile

from scripts import regulatory_blob_delivery as d

PIN=d.ROOT/"research/cms_hospital_hcahps_blob_delivery_receipt_20261202.json"
PRIOR="6858b25046806513d4b8020dfd2e93c9554bfee33032db838f10b5b27330a436"
PRIOR_RECEIPT="43cede72aa1f98ded63cd148188c5691cb8c684962b789865292c17884b4ede1"


def prior_index(store):
    p=d.decode(PIN.read_bytes())
    d.require(p["release"]==PRIOR and p["receipt_sha256"]==PRIOR_RECEIPT
              and p["independent_restore"]["status"]=="PASS" and p["public_promotion"] is False,
              "prior receipt pin")
    prefix=d.PREFIX+"/"+PRIOR
    rec,h,_=d.read_small(store,prefix+"/complete.json",PRIOR_RECEIPT)
    idx,checksum,head=d.read_small(store,prefix+"/files/index.json",PRIOR)
    d.validate_index(idx)
    d.validate_receipt(rec,PRIOR,d.records(idx,{"path":"index.json","bytes":head["bytes"],"sha256":checksum}))
    d.require(h==PRIOR_RECEIPT and set(idx["packs"])==set(d.twelve_specs())
              and idx["source_observations"]==3144739 and idx["shards"]==1960,"prior delivery identity")
    return idx


def extend(store,candidate,stage):
    old=prior_index(store)
    stage.mkdir(mode=0o700)
    for name,item in sorted(old["packs"].items()):
        f=item["archive"]
        d.fetch_verified(store,d.PREFIX+"/"+PRIOR+"/files/"+f["path"],f,stage/f["path"])
    q=d.qualification(candidate,d.CLINICAL_NAME)
    f=d.pack(candidate,d.CLINICAL_NAME,stage/(d.CLINICAL_NAME+".zip"))
    index={**old,"packs":{**old["packs"],d.CLINICAL_NAME:{"archive":f,"qualification":q}},
           "source_observations":old["source_observations"]+q["source_observations"],
           "shards":old["shards"]+q["shards"]}
    d.validate_index(index)
    raw=d.a.encode(index)
    (stage/"index.json").write_bytes(raw)
    return index,d.digest(raw)


def compare(old,new):
    d.validate_index(old);d.validate_index(new)
    d.require(set(old["packs"])==set(d.twelve_specs()) and set(new["packs"])==set(d.thirteen_specs())
              and all(new["packs"][k]==v for k,v in old["packs"].items())
              and new["source_observations"]==old["source_observations"]+511180
              and new["shards"]==old["shards"]+290,"prior pack preservation")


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
                with tempfile.TemporaryDirectory(prefix="hospital-clinical-delivery-") as temp:
                    stage=Path(temp)/"stage"
                    idx,release=extend(store,args.publish,stage)
                    compare(old,idx)
                    result=d.publish(store,stage,idx,release,args.output,run,commit)
            else:
                result=d.restore(store,args.restore,args.output)
            idx=d.decode((args.output/"regulatory-release-index.json").read_bytes())
            compare(old,idx)
            d.require(d.digest(d.a.encode(idx))==result["release"],"restored release")
            result.update(prior_release=PRIOR,prior_twelve_zip_hashes_unchanged=True,
                          clinical_manifest_sha256=d.CLINICAL_SPEC[0],
                          clinical_source_rows=511180,clinical_dataset_count=15,
                          publisher_downloads=0)
            with args.receipt.open("xb") as out:out.write(d.a.encode(result))
            print("CMS_HOSPITAL_GENERAL_BLOB_DELIVERY",json.dumps({k:v for k,v in result.items() if k!="receipt"},sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,"Hospital clinical delivery qualification stopped; no release acceptance.\n")

if __name__=="__main__":main()
