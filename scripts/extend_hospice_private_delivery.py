"""Append the exact qualified hospice candidate to existing private delivery.

Only private create-only delivery/readback. Never modify Pages selectors, public
mirrors, national pointers or existing releases; no raw source or narrative output.
"""
import argparse, json, os, tempfile
from pathlib import Path
from scripts import regulatory_blob_delivery as d
from scripts import build_qcor_hospice_native_candidate as candidate

PRIOR="63096e0aa8400afe6356c5cd3725c51b22bce55fc38206ccecc988fbe3c949b2"
PRIOR_RECEIPT="568177182b4b627ee7287d6920e0045988769cf337d28a673819d39ea5195f20"
PRIOR_PIN=d.ROOT/"research/qcor_clia_blob_delivery_receipt_20261203.json"
PIN=d.ROOT/"research/qcor_hospice_native_pack_receipt_20261204.json"
ROWS=4391777
SHARDS=3642

def proof():
    p=d.decode(PIN.read_bytes());q=p["result"]
    d.require(p["source_commit"]=="bff99327efa7768b615c11ab80e0ebee07f5f511"
              and p["workflow_run"]==47229183947 and p["job_id"]==144691605388
              and p["artifact"]=={"id":15784917411,"bytes":1822,"sha256":"3b9c759fb874e2e01d7586120ceef314e29b1267007f9ab50058ecdfdbb50055","independently_rehashed":True}
              and q["status"]=="NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED"
              and q["manifest_sha256"]==d.HOSPICE_SPEC[0] and q["eligible_observations"]==78509
              and q["source_observations"]==89041 and q["held_observations"]==10532
              and q["source_sha256"]==candidate.assoc.enriched.DIGEST
              and q["summary"]["projected_rows_sha256"]=="7ffc719f8f366910a7dbf0cf98a12962a10ac643b5962e118e39d5eae2d88864"
              and q["summary"]["source_observations"]==78509 and q["shards"]==54
              and q["shard_bytes"]==50397820 and q["projected_fields"]==list(candidate.FIELDS)
              and q["publisher_downloads"]==q["azure_writes"]==q["retained_public_rows"]==0
              and q["public_promotion"] is False and q["row_artifacts_uploaded"] is False,
              "independent actual candidate pin")
    return q

def qualify_pack(root):
    """Exact manifest, every shard byte, ordered full row digest and field states."""
    q=proof();meta=candidate.metadata(candidate.proof())
    d.members_on_disk(root,d.HOSPICE_NAME)
    m=d.decode((root/"manifest.json").read_bytes())
    d.require(m["source"]==meta and meta["publication_status"]=="CANDIDATE_NOT_APPROVED"
              and m["summary"]==q["summary"],"private candidate metadata")
    rows=[]
    for state,pin in sorted(m["shards"].items()):
        part=d.decode((root/"shards"/(state+".json")).read_bytes())
        d.require(part["state"]==state and len(part["rows"])==pin["rows"],"state population")
        rows.extend(part["rows"])
    rows.sort(key=lambda r:r[0])
    d.require(len(rows)==len({r[0] for r in rows})==78509 and all(type(r[0]) is int and 2<=r[0]<=89042 for r in rows),
              "eligible unique original ordinals")
    check=candidate.verify_pack(root,meta,rows)
    d.require(check==q,"entire trusted native candidate receipt equality")
    detail={"source_sha256":q["source_sha256"],"original_source_observations":89041,
            "held_observations":10532,"projected_fields":q["projected_fields"],"shard_bytes":q["shard_bytes"],
            "publication_status":"CANDIDATE_NOT_APPROVED","candidate_manifest_sha256":q["manifest_sha256"],
            "candidate_build_commit":"bff99327efa7768b615c11ab80e0ebee07f5f511",
            "grain":"Historical eligible hospice source observations; never unique inspections, current compliance or property identity.",
            **q["summary"]}
    return {"manifest_sha256":q["manifest_sha256"],"source_observations":78509,"shards":54,"summary":detail}

def prior_index(store):
    p=d.decode(PRIOR_PIN.read_bytes())
    d.require(p["release"]==PRIOR and p["receipt_sha256"]==PRIOR_RECEIPT and p["packs"]==23
              and p["source_observations"]==4313268 and p["shards"]==3588
              and p["independent_artifact_byte_rehash"] is True and p["independent_prior_zip_map_equality"] is True
              and p["independent_nested_receipt_hash"] is True and p["public_promotion"] is False,"exact prior independent release")
    prefix=d.PREFIX+"/"+PRIOR
    rec,h,_=d.read_small(store,prefix+"/complete.json",PRIOR_RECEIPT)
    idx,checksum,head=d.read_small(store,prefix+"/files/index.json",PRIOR)
    d.validate_index(idx)
    d.validate_receipt(rec,PRIOR,d.records(idx,{"path":"index.json","bytes":head["bytes"],"sha256":checksum}))
    d.require(h==PRIOR_RECEIPT and set(idx["packs"])==set(d.twentythree_specs())
              and idx["source_observations"]==4313268 and idx["shards"]==3588,"prior release identity")
    return idx

def compare(old,new):
    d.validate_index(old);d.validate_index(new)
    d.require(set(old["packs"])==set(d.twentythree_specs()) and set(new["packs"])==set(d.twentyfour_private_specs())
              and all(new["packs"][k]==v for k,v in old["packs"].items())
              and new["source_observations"]==old["source_observations"]+78509==ROWS
              and new["shards"]==old["shards"]+54==SHARDS,
              "exact prior 23 pack equality")

def extend(store,pack,stage):
    old=prior_index(store);q=d.qualification(pack,d.HOSPICE_NAME)
    stage.mkdir(mode=0o700)
    for name,item in sorted(old["packs"].items()):
        f=item["archive"]
        d.fetch_verified(store,d.PREFIX+"/"+PRIOR+"/files/"+f["path"],f,stage/f["path"])
    packs=dict(old["packs"])
    f=d.pack(pack,d.HOSPICE_NAME,stage/(d.HOSPICE_NAME+".zip"))
    packs[d.HOSPICE_NAME]={"archive":f,"qualification":q}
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
                with tempfile.TemporaryDirectory(prefix="hospice-private-delivery-") as td:
                    root=Path(td);stage="exact_source_replay";pack,actual=candidate.build(root)
                    d.require(actual==q,"exact trusted native candidate replay")
                    stage="prepare_immutable_append";staged=root/"stage";idx,release=extend(store,pack,staged)
                    stage="private_archive_and_restore";result=d.publish(store,staged,idx,release,args.output,run,commit)
            else:
                stage="independent_restore";result=d.restore(store,args.restore,args.output)
            idx=d.decode((args.output/"regulatory-release-index.json").read_bytes())
            compare(old,idx)
            d.require(d.digest(d.a.encode(idx))==result["release"],"restored release identity")
            result.update(prior_release=PRIOR,prior_twentythree_zip_hashes_unchanged=True,
                          hospice_source_rows=78509,hospice_held_rows=10532,hospice_shards=54,
                          hospice_manifest_sha256=d.HOSPICE_SPEC[0],hospice_source_sha256=q["source_sha256"],
                          publication_status="CANDIDATE_NOT_APPROVED",publisher_downloads=0)
            with args.receipt.open("xb") as f:f.write(d.a.encode(result))
            print("QCOR_HOSPICE_PRIVATE_DELIVERY",json.dumps({k:v for k,v in result.items() if k!="receipt"},sort_keys=True),flush=True)
        finally:store.close()
    except Exception as e:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(e.__traceback__)[-8:]]
        p.exit(1,"Hospice private delivery stopped; "+json.dumps({"stage":stage,"type":type(e).__name__,"locations":locations})+"; no public approval or source rows emitted.\n")
if __name__=="__main__":main()
