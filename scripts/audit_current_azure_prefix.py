"""Stable, read-only metadata inventory of the entire authorized FacilitySignal prefix.

Never enumerate unrelated objects in the shared container; never download payloads,
write, delete, promote, or emit arbitrary object names, metadata values or source rows.
Historic receipt evidence and current metadata presence are separate from a new
payload SHA-256 readback or application acceptance.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import re

import azure_national_archive as a
from build_combined import require
from scripts import audit_azure_archive_inventory as historic
from scripts import archive_cms_hospital_reference_hcahps as hospital
from scripts import azure_source_archive as source
from scripts import azure_verified_extension as ext
from scripts import regulatory_blob_delivery as delivery
from scripts.recover_azure_extension import validate_receipt, load_pin

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "research/azure_archive_inventory_20261126.json"
CATALOG = ROOT / "research/cms_hospital_completeness_register_20261202.json"
LATEST = ROOT / "research/cms_hospital_final_catalog_blob_delivery_receipt_20261203.json"
MAX_OBJECTS = 20000
HASH = r"[a-f0-9]{64}"

class ReadOnlyAzure(historic.ReadOnlyAzure):
    def blob(self, name):
        if name.startswith(delivery.PREFIX + "/"):
            return self.container.get_blob_client(delivery.safe_name(name))
        return super().blob(name)

def load(path):
    return json.loads(path.read_bytes())

def expected_sources(ledger, catalog):
    out = {}
    def add(key, digest, origin, **pins):
        source.prefix_for(key, digest)
        item = out.setdefault((key,digest), {"origins":[], "pins":{}})
        require(not set(item["pins"]).intersection(pins) or all(item["pins"].get(k,v)==v for k,v in pins.items()), "conflicting source pins")
        item["origins"].append(origin);item["pins"].update(pins)
    for p in ledger["receipts"]:
        add(p["key"],p["source_sha256"],"historical_ledger",files=p["files"],observations=p["observations"],kind=p["kind"])
    for name in ("hospital_general_archive","leie_archive"):
        p=catalog[name]
        add(p["key"],p["source_sha256"],name,files=p["files"],observations=p["observations"],kind=p["kind"])
    require(catalog["catalog"]["dataset_count"]==len(catalog["datasets"])==77,"current catalog size")
    for d in catalog["datasets"]:
        require(d["archived_verified_rows"]==d["source_rows"] and d["source_rows"]>0,"catalog archive state")
        e=d.get("archive_evidence")
        if e is None:
            require(d["id"]=="xubh-q36u","missing catalog archive identity")
            continue
        k,ident,fields,n,_=hospital.scope(e["scope"])
        require(ident==d["id"] and len(fields)==d["source_columns"] and (n is None or n==d["source_rows"]),"exact catalog source scope")
        add(k,e["source_sha256"],"hospital_catalog:"+ident,observations=d["source_rows"],columns=d["source_columns"],literal=e["projected_rows_sha256"])
    return out

def scan(store):
    items={}
    for p in store.container.list_blobs(name_starts_with=a.PREFIX+"/",include=["metadata"]):
        require(len(items)<MAX_OBJECTS and type(p.name) is str and p.name.startswith(a.PREFIX+"/") and p.name not in items,"prefix enumeration boundary")
        folder=str((p.metadata or {}).get("hdi_isfolder","")).lower()=="true"
        require(type(p.size) is int and p.size>=0 and bool(p.etag),"metadata size/etag")
        items[p.name]=(p.size,str(p.etag),folder)
    require(items,"empty prefix inventory")
    return items

def classify(items):
    sources=defaultdict(dict);delivery_groups=defaultdict(dict);layers=defaultdict(dict);other=Counter();totals=defaultdict(lambda:{"objects":0,"bytes":0})
    for name,(size,etag,folder) in items.items():
        if folder:
            require(size==0,"directory marker payload")
            kind="folder_marker"
        else:
            rel=name[len(a.PREFIX)+1:]
            parts=rel.split("/")
            if len(parts)>=5 and parts[0]=="source-releases" and parts[1] in source.KEYS and parts[2]=="v1" and re.fullmatch(HASH,parts[3]) and "/".join(parts[4:]) in ("complete.json","files/projection.sqlite3","files/audit.json"):
                kind="recognized_source_release";sources[(parts[1],parts[3])]["/".join(parts[4:])]=name
            elif len(parts)>=5 and parts[:3]==["delivery","regulatory","v1"] and re.fullmatch(HASH,parts[3]):
                kind="regulatory_delivery";delivery_groups[parts[3]]["/".join(parts[4:])]=name
            elif len(parts)>=3 and parts[0]=="releases" and re.fullmatch(r"(?:bootstrap|extension)-[0-9]+-[0-9]+",parts[1]):
                kind="national_or_extension_release";layers[parts[1]]["/".join(parts[2:])]=name
            elif name in (a.POINTER,ext.EXT_POINTER):
                kind="known_pointer"
            elif parts[0]=="_probes":
                kind="probe_namespace";other[kind]+=1
            else:
                kind="unclassified";other[kind]+=1
        totals[kind]["objects"]+=1;totals[kind]["bytes"]+=size
    return sources,delivery_groups,layers,dict(totals),dict(other)

def payload_metadata(items, members, receipt, expected_files=None):
    files=receipt["files"]
    require(type(files) is list and files and all(set(f)=={"path","bytes","sha256"} and type(f["bytes"]) is int and f["bytes"]>0 and re.fullmatch(HASH,f["sha256"]) for f in files),"receipt file metadata")
    wanted={"files/"+f["path"]:f["bytes"] for f in files}
    require(len(wanted)==len(files) and set(members)==set(wanted)|{"complete.json"},"exact release membership")
    require(all(items[members[k]][0]==n for k,n in wanted.items()),"payload metadata size drift")
    if expected_files is not None:
        require(files==expected_files,"historic payload checksum metadata drift")
    return {"payload_files":len(files),"payload_bytes":sum(wanted.values())}

def source_record(store,items,identity,members,known):
    key,digest=identity
    if "complete.json" not in members:
        return {"source_key":key,"source_sha256":digest,"state":"INCOMPLETE_NO_RECEIPT","known_repository_evidence":known is not None,"objects":len(members)}
    rec,receipt_sha,head=ext.read_small(store,members["complete.json"])
    require(head["bytes"]==items[members["complete.json"]][0],"receipt list/head size drift")
    require(rec["format_version"]==rec["projector_version"]==1 and rec["domain"]=="FACILITYSIGNAL_PRIVATE_SOURCE" and rec["status"]=="COMPLETE"
            and rec["key"]==key and rec["source_sha256"]==digest and rec["payload_prefix"]==source.prefix_for(key,digest)+"/files"
            and rec["sha256_readback"] is True and rec["public_promotion"] is False,"source receipt identity")
    require({f["path"] for f in rec["files"]}=={"projection.sqlite3","audit.json"},"source file scope")
    pins=known["pins"] if known else {}
    payload=payload_metadata(items,members,rec,pins.get("files"))
    require(rec["total_bytes"]==payload["payload_bytes"],"source receipt total bytes")
    if "literal" in pins:
        require(rec["summary"]["projected_rows_sha256"]==pins["literal"] and rec["summary"]["source_columns"]==pins["columns"],"catalog field and literal receipt pin")
        require(historic.observation_count(rec)==pins["observations"],"catalog row receipt pin")
    return {"source_key":key,"source_sha256":digest,"receipt_sha256":receipt_sha,"state":"COMPLETE_RECEIPT_METADATA_MATCH",
            "known_repository_evidence":known is not None,"repository_evidence":known["origins"] if known else [],**payload}

def nursing_candidates(items):
    """Find standalone copies even under changed filenames. Size alone never qualifies data."""
    scope = load(ROOT/"research/nursing_archive_member_readback_20261208.json")
    pins = {"october_zip":scope["archive"], **scope["sources"],
            "context":{"bytes":2022,"sha256":"6a5eab110c19398951e70edb18a1d5f61181726ef84b44d7639c81664de1e020"},
            "companion_manifest":{"bytes":70241,"sha256":"6f0d681136bbc2c68b5f4faeb14621ac8bddc30fb0589daecd43cfca8751c774"}}
    require(set(pins)=={"october_zip","nursing-health","nursing-fire","context","companion_manifest"},
            "scope drift")
    result = {}
    for key, pin in pins.items():
        candidates = [name for name,(size,_,folder) in items.items() if not folder and size==pin["bytes"]]
        basename = (pin["cms_archive_url"].rsplit("/",1)[1] if key=="october_zip"
                    else pin.get("publisher_manifest_member",{}).get("member"))
        result[key] = dict(same_size=len(candidates), same_size_and_exact_basename=sum(
            name.rsplit("/",1)[-1]==basename for name in candidates) if basename else None,
            same_size_and_digest_in_path=sum(pin["sha256"] in name for name in candidates))
    return result


def regulatory_comparison(base, expanded):
    require(set(base)==set(delivery.twentyfive_private_specs()) and
            set(expanded)==set(delivery.thirtythree_private_specs()), "exact deployed and held pack membership")
    require(all(expanded[k]["archive"]==entry["archive"] and
                expanded[k]["qualification"]["manifest_sha256"]==entry["qualification"]["manifest_sha256"]
                for k,entry in base.items()), "inherited archive or manifest changed")
    held = {k:expanded[k]["qualification"]["source_observations"] for k in sorted(expanded.keys()-base.keys())}
    require(len(held)==8 and sum(held.values())==476550 and
            all(n==delivery.thirtythree_private_specs()[k][1] for k,n in held.items()),"held populations")
    return {"matching_inherited_packs":len(base),"held_populations":held,"admitted_from_held":0}


def current_regulatory_scope(store,items,deliveries):
    packs, proofs = [], []
    for key, pin, count in (
            ("hha","e12387e3764f92cb221608c6484632f6fef9b1091ec442396103e2caaba002c4",25),
            ("four_remaining","9d090a544005497c3f762aa792d4d429b2c13f5723c1ff437aa1ecf556bb08ea",33)):
        path=ROOT/f"research/qcor_{key}_private_delivery_receipt_20261204.json"
        require(hashlib.sha256(path.read_bytes()).hexdigest()==pin,"delivery decision changed")
        proof=load(path)
        require(proof["packs"]==count and proof["status"]=="BLOB_DELIVERY_VERIFIED_PRIVATE_ONLY" and
                proof["independent_artifact_byte_rehash"] is True and proof["independent_prior_zip_map_equality"] is True,
                "independent delivery checks")
        release=proof["release"]
        files=deliveries[release]
        rec,_,_=ext.read_small(store,files["complete.json"],proof["receipt_sha256"])
        idx,_,head=ext.read_small(store,files["files/index.json"],release)
        delivery.validate_index(idx)
        delivery.validate_receipt(rec,release,delivery.records(idx,{"path":"index.json","bytes":head["bytes"],"sha256":release}))
        totals=payload_metadata(items,files,rec)
        require(all(totals[k]==proof[k] for k in totals) and
                all(idx[k]==proof[k] for k in ("source_observations","shards")), "private pack metadata")
        proofs.append(dict(totals,release=release,packs=count,observations=idx["source_observations"]))
        packs.append(idx["packs"])
    return dict(regulatory_comparison(*packs),receipts=proofs)


def run(store,ledger,catalog,latest):
    store.private();historic.totals(ledger);expected=expected_sources(ledger,catalog)
    first=scan(store)
    groups,deliveries,layers,totals,other=classify(first)
    records=[source_record(store,first,identity,members,expected.get(identity)) for identity,members in sorted(groups.items())]
    missing=[{"source_key":k,"source_sha256":v} for k,v in sorted(set(expected)-set(groups))]
    national=ext.national_manifest(store)
    pointer,_,_=ext.read_small(store,ext.EXT_POINTER)
    extension,_,_=ext.read_small(store,pointer["receipt"],pointer["receipt_sha256"])
    validate_receipt(extension,national,load_pin())
    layer_records=[]
    for pin,rec in zip(ledger["layers"],(national["receipt"],extension)):
        require(rec["release"]==pin["release"] and rec["file_count"]==pin["files"] and rec["total_bytes"]==pin["payload_bytes"],"pinned base layer drift")
        result=payload_metadata(first,layers[pin["release"]],rec)
        require(result["payload_files"]==pin["files"] and result["payload_bytes"]==pin["payload_bytes"],"pinned base layer sizes")
        layer_records.append({"layer":pin["key"],"release":pin["release"],**result})
    require(latest["status"]=="PASS" and latest["packs"]==22 and latest["independent_artifact_byte_rehash"] is True and latest["independent_prior_zip_map_equality"] is True,"latest delivery evidence")
    release=latest["release"];members=deliveries[release]
    rec,_,_=ext.read_small(store,members["complete.json"],latest["receipt_sha256"])
    require(rec["release"]==release and rec["status"]=="COMPLETE" and rec["domain"]==delivery.DOMAIN and rec["sha256_readback"] is True and rec["public_promotion"] is False,"latest delivery receipt")
    index,_,head=ext.read_small(store,members["files/index.json"],release)
    delivery.validate_index(index)
    delivery.validate_receipt(rec,release,delivery.records(index,{"path":"index.json","bytes":head["bytes"],"sha256":release}))
    require(set(index["packs"])==set(delivery.twentytwo_specs()) and index["source_observations"]==latest["source_observations"] and index["shards"]==latest["shards"],"latest delivery index scope")
    payload=payload_metadata(first,members,rec)
    require(payload=={"payload_files":latest["payload_files"],"payload_bytes":latest["payload_bytes"]},"latest delivery size pin")
    current=current_regulatory_scope(store,first,deliveries)
    second=scan(store);require(first==second,"prefix inventory changed during scan; no stable snapshot")
    ext.unchanged(store,national);store.private()
    state_counts=Counter(x["state"] for x in records)
    complete_known=sum(x["state"]=="COMPLETE_RECEIPT_METADATA_MATCH" and x["known_repository_evidence"] for x in records)
    complete_unmapped=sum(x["state"]=="COMPLETE_RECEIPT_METADATA_MATCH" and not x["known_repository_evidence"] for x in records)
    return {"status":"PASS","scope":"All live metadata in authorized CMS Facility Demo prefix only; not unrelated shared container objects. No new payload SHA-256 verification or application acceptance.",
        "metadata_snapshot_sha256":hashlib.sha256(a.encode(sorted((k,*v) for k,v in first.items()))).hexdigest(),
        "stable_double_listing":True,"object_count":len(first),"object_bytes":sum(v[0] for v in first.values()),
        "object_class_totals":totals,"source_edition_records":records,"expected_known_source_editions":len(expected),
        "complete_known_source_editions":complete_known,"complete_unmapped_source_editions":complete_unmapped,
        "source_edition_states":dict(state_counts),"missing_known_source_editions":missing,
        "all_known_source_editions_metadata_present":complete_known==len(expected) and not missing,
        "historical_base_layers":layer_records,
        "delivery_release_count":len(deliveries),
        "delivery_releases":[{"release":k,"objects":len(v),"bytes":sum(first[x][0] for x in v.values()),"completion_marker_present":"complete.json" in v} for k,v in sorted(deliveries.items())],
        "nursing_standalone_candidates_metadata_only":nursing_candidates(first),
        "current_regulatory_comparison":current,
        "latest_delivery":{"release":release,"receipt_sha256":latest["receipt_sha256"],**payload,"index_verified":True},
        "unclassified_object_counts":other,"payload_sha256_recomputed":False,"publisher_downloads":0,"azure_writes":0,"public_promotion":False}

def main():
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("--receipt",type=Path,required=True);args=cli.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        _,commit=a.run_key(os.environ);store=ReadOnlyAzure(os.environ)
        try:result=run(store,load(LEDGER),load(CATALOG),load(LATEST))
        finally:store.close()
        result["executed_commit"]=commit
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        # Keep logs aggregate-only even for authorized source keys.
        print("FACILITYSIGNAL_CURRENT_PREFIX_AUDIT",json.dumps({k:v for k,v in result.items() if k not in ("source_edition_records","delivery_releases","missing_known_source_editions")},sort_keys=True),flush=True)
    except Exception as error:
        import traceback
        where=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        cli.exit(1,"Metadata audit stopped; "+json.dumps({"type":type(error).__name__,"locations":where})+"; no private object names or source values emitted.\n")

if __name__=="__main__":main()
