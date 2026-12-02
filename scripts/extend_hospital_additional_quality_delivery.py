"""Extend the verified existing Blob delivery release with two hospital factual packs.

Reuse the prior fifteen immutable ZIPs exactly. No publisher calls, no new namespace,
no public deployment, no modification of earlier release receipts or pointers.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile

from scripts import regulatory_blob_delivery as d

PIN=d.ROOT/"research/cms_hospital_payment_blob_delivery_receipt_20261202.json"
PRIOR="079195004f5581d838d07dac51c0b31900ede28afee47ec20984c26e6841ed80"
PRIOR_RECEIPT="bf8ed122095cb803c78e60f120bdf287dde4922a1858d5c1fb2aa75861f3b631"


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
    d.require(h==PRIOR_RECEIPT and set(idx["packs"])==set(d.fifteen_specs())
              and idx["source_observations"]==3961197 and idx["shards"]==2868,"prior delivery identity")
    return idx


def extend(store,candidate,supplemental,stage):
    old=prior_index(store)
    stage.mkdir(mode=0o700)
    for name,item in sorted(old["packs"].items()):
        f=item["archive"]
        d.fetch_verified(store,d.PREFIX+"/"+PRIOR+"/files/"+f["path"],f,stage/f["path"])
    packs=dict(old["packs"])
    for path,name in ((candidate,d.PCH_NAME),(supplemental,d.SUPPLEMENTAL_NAME)):
        q=d.qualification(path,name)
        f=d.pack(path,name,stage/(name+".zip"))
        packs[name]={"archive":f,"qualification":q}
    index={**old,"packs":packs,
           "source_observations":old["source_observations"]+6392+27494,
           "shards":old["shards"]+45+233}
    d.validate_index(index)
    raw=d.a.encode(index)
    (stage/"index.json").write_bytes(raw)
    return index,d.digest(raw)


def compare(old,new):
    d.validate_index(old);d.validate_index(new)
    d.require(set(old["packs"])==set(d.fifteen_specs()) and set(new["packs"])==set(d.seventeen_specs())
              and all(new["packs"][k]==v for k,v in old["packs"].items())
              and new["source_observations"]==old["source_observations"]+33886
              and new["shards"]==old["shards"]+278,"prior pack preservation")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--publish",type=Path);g.add_argument("--restore")
    p.add_argument("--supplemental",type=Path)
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    try:
        d.require((args.publish is not None)==(args.supplemental is not None),"both qualified candidates required for publication")
        d.require(not args.output.exists() and not args.receipt.exists()
                  and not args.output.resolve().is_relative_to(d.ROOT)
                  and not args.receipt.resolve().is_relative_to(d.ROOT),"isolated output")
        run,commit=d.a.run_key(os.environ);os.umask(0o077)
        store=d.RegulatoryAzure(os.environ)
        try:
            store.private()
            old=prior_index(store)
            if args.publish:
                with tempfile.TemporaryDirectory(prefix="hospital-additional-quality-delivery-") as temp:
                    stage=Path(temp)/"stage"
                    idx,release=extend(store,args.publish,args.supplemental,stage)
                    compare(old,idx)
                    result=d.publish(store,stage,idx,release,args.output,run,commit)
            else:
                result=d.restore(store,args.restore,args.output)
            idx=d.decode((args.output/"regulatory-release-index.json").read_bytes())
            compare(old,idx)
            d.require(d.digest(d.a.encode(idx))==result["release"],"restored release")
            result.update(prior_release=PRIOR,prior_fifteen_zip_hashes_unchanged=True,
                          pch_manifest_sha256=d.PCH_SPEC[0],supplemental_manifest_sha256=d.SUPPLEMENTAL_SPEC[0],
                          pch_source_rows=6392,supplemental_source_rows=27494,additional_dataset_count=18,
                          publisher_downloads=0)
            with args.receipt.open("xb") as out:out.write(d.a.encode(result))
            print("CMS_HOSPITAL_ADDITIONAL_QUALITY_BLOB_DELIVERY",json.dumps({k:v for k,v in result.items() if k!="receipt"},sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,"Hospital additional quality delivery qualification stopped; no release acceptance.\n")

if __name__=="__main__":main()
