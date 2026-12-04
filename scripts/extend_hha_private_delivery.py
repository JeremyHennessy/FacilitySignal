"""Append exact qualified HHA factual candidate privately; never promote serving."""
import argparse, json, os, tempfile
from pathlib import Path
from scripts import regulatory_blob_delivery as d
from scripts import build_qcor_hha_native_candidate as candidate

PRIOR="14e2b857885204124db5e2d0b0ed3ec11be6dee8f7d0fda284031448d9bf33f9"
PRIOR_RECEIPT="1fe2a2fa9cdf8e1904889a1b45239760cbe1ac096b5b59a0fb28cfab219fbc93"
PRIOR_PIN=d.ROOT/"research/qcor_hospice_private_delivery_receipt_20261204.json"
PIN=d.ROOT/"research/qcor_hha_native_pack_receipt_20261204.json"
ROWS=4526547
SHARDS=3697

def proof():
    p=d.decode(PIN.read_bytes());q=p["result"]
    d.require(p["source_commit"]=="b8bf49150aa7d04e96d0d69845197690ff57c5a3"
              and p["workflow_run"]==47237679171 and p["job_id"]==144721421312
              and p["artifact"]=={"id":15789613622,"bytes":1881,"sha256":"1e9bb2e2f0ef94260770898f6518417d1be0605f5244bab53819bb588810ce47","independently_rehashed":True}
              and q["status"]=="HHA_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED"
              and q["manifest_sha256"]==d.HHA_FACTUAL_SPEC[0]
              and q["source_observations"]==q["summary"]["source_observations"]==134770
              and q["source_sha256"]==candidate.prior.DIGEST
              and q["summary"]["projected_rows_sha256"]=="d0e6b615d9e9183f166d95d34730460454ae78192483cd3e04e58aeb1088fbfa"
              and q["shards"]==55 and q["shard_bytes"]==80735603
              and q["projected_fields"]==list(candidate.FIELDS) and q["scope"]==candidate.SCOPE
              and q["publisher_downloads"]==q["azure_writes"]==q["retained_public_rows"]==0
              and q["public_promotion"] is False and q["row_artifacts_uploaded"] is False,
              "exact independently qualified HHA native candidate")
    return q

def qualify_pack(root):
    q=proof()
    d.members_on_disk(root,d.HHA_FACTUAL_NAME)
    m=d.decode((root/"manifest.json").read_bytes());meta=m["source"]
    d.require(meta["publication_status"]=="CANDIDATE_NOT_APPROVED"
              and meta["source_sha256"]==q["source_sha256"] and meta["fields"]==list(candidate.FIELDS)
              and meta["scope"]==candidate.SCOPE and m["summary"]==q["summary"],"exact private metadata")
    rows=[]
    for state,pin in sorted(m["shards"].items()):
        part=d.decode((root/"shards"/(state+".json")).read_bytes())
        d.require(part["state"]==state and len(part["rows"])==pin["rows"],"state population")
        rows.extend(part["rows"])
    rows.sort(key=lambda r:r[0])
    d.require(candidate.verify_pack(root,meta,rows)==q,"full trusted receipt equality")
    detail={**q["summary"],"source_sha256":q["source_sha256"],"projected_fields":q["projected_fields"],
            "shard_bytes":q["shard_bytes"],"publication_status":"CANDIDATE_NOT_APPROVED",
            "candidate_manifest_sha256":q["manifest_sha256"],
            "candidate_build_commit":"b8bf49150aa7d04e96d0d69845197690ff57c5a3",
            "grain":candidate.SCOPE}
    return {"manifest_sha256":q["manifest_sha256"],"source_observations":134770,"shards":55,"summary":detail}

def prior_index(store):
    p=d.decode(PRIOR_PIN.read_bytes())
    d.require(p["release"]==PRIOR and p["receipt_sha256"]==PRIOR_RECEIPT and p["packs"]==24
              and p["source_observations"]==4391777 and p["shards"]==3642
              and all(p[k] is True for k in ("independent_artifact_byte_rehash","independent_prior_zip_map_equality",
                    "independent_nested_receipt_hash","independent_receipt_shared_field_parity"))
              and p["public_promotion"] is False,"exact prior independent release")
    prefix=d.PREFIX+"/"+PRIOR
    rec,h,_=d.read_small(store,prefix+"/complete.json",PRIOR_RECEIPT)
    idx,checksum,head=d.read_small(store,prefix+"/files/index.json",PRIOR)
    d.validate_index(idx)
    d.validate_receipt(rec,PRIOR,d.records(idx,{"path":"index.json","bytes":head["bytes"],"sha256":checksum}))
    d.require(h==PRIOR_RECEIPT and set(idx["packs"])==set(d.twentyfour_private_specs())
              and idx["source_observations"]==4391777 and idx["shards"]==3642
              and idx["packs"][d.HOSPICE_NAME]["archive"]==p["hospice_archive"],"prior release identity")
    return idx

def compare(old,new):
    d.validate_index(old);d.validate_index(new)
    d.require(set(old["packs"])==set(d.twentyfour_private_specs()) and set(new["packs"])==set(d.twentyfive_private_specs())
              and all(new["packs"][k]==v for k,v in old["packs"].items())
              and new["source_observations"]==old["source_observations"]+134770==ROWS
              and new["shards"]==old["shards"]+55==SHARDS,"exact prior 24 pack equality")

def extend(store,pack,stage):
    old=prior_index(store);q=d.qualification(pack,d.HHA_FACTUAL_NAME)
    stage.mkdir(mode=0o700)
    for name,item in sorted(old["packs"].items()):
        f=item["archive"]
        d.fetch_verified(store,d.PREFIX+"/"+PRIOR+"/files/"+f["path"],f,stage/f["path"])
    packs=dict(old["packs"])
    f=d.pack(pack,d.HHA_FACTUAL_NAME,stage/(d.HHA_FACTUAL_NAME+".zip"))
    packs[d.HHA_FACTUAL_NAME]={"archive":f,"qualification":q}
    idx={**old,"packs":packs,"source_observations":ROWS,"shards":SHARDS}
    compare(old,idx)
    raw=d.a.encode(idx);(stage/"index.json").write_bytes(raw)
    return idx,d.digest(raw)

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--publish",action="store_true");g.add_argument("--restore")
    p.add_argument("--receipt",type=Path,required=True);p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        q=proof()
        d.require(not args.output.exists() and not args.receipt.exists()
                  and not args.output.resolve().is_relative_to(d.ROOT)
                  and not args.receipt.resolve().is_relative_to(d.ROOT),"isolated output")
        run,commit=d.a.run_key(os.environ);os.umask(0o077)
        store=d.RegulatoryAzure(os.environ)
        try:
            store.private();old=prior_index(store)
            if args.publish:
                with tempfile.TemporaryDirectory(prefix="hha-private-delivery-") as td:
                    root=Path(td);stage="exact_source_replay";pack,actual=candidate.build(root)
                    d.require(actual==q,"exact trusted candidate replay")
                    stage="prepare_immutable_append";staged=root/"stage";idx,release=extend(store,pack,staged)
                    stage="private_archive_and_restore";result=d.publish(store,staged,idx,release,args.output,run,commit)
            else:
                stage="independent_restore";result=d.restore(store,args.restore,args.output)
            idx=d.decode((args.output/"regulatory-release-index.json").read_bytes())
            compare(old,idx)
            d.require(d.digest(d.a.encode(idx))==result["release"],"restored release identity")
            result.update(prior_release=PRIOR,prior_twentyfour_zip_hashes_unchanged=True,
                          hha_source_rows=134770,hha_shards=55,hha_manifest_sha256=d.HHA_FACTUAL_SPEC[0],
                          hha_source_sha256=q["source_sha256"],publication_status="CANDIDATE_NOT_APPROVED",publisher_downloads=0)
            with args.receipt.open("xb") as f:f.write(d.a.encode(result))
            print("QCOR_HHA_PRIVATE_DELIVERY",json.dumps({k:v for k,v in result.items() if k!="receipt"},sort_keys=True),flush=True)
        finally:store.close()
    except Exception as e:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(e.__traceback__)[-8:]]
        p.exit(1,"HHA private delivery stopped; "+json.dumps({"stage":stage,"type":type(e).__name__,"locations":locations})+"; no public approval or source rows emitted.\n")

if __name__=="__main__":main()
