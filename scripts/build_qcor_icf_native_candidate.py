"""Read-only ICF-IID native factual pack with exact historical registry candidates.

Restore independently verified source, old reduced edition and certification pack.
All 385,707 source occurrences retained; no public approval or Azure writes.
"""
import argparse,hashlib,json,os,re,tempfile
from collections import Counter,defaultdict
from pathlib import Path
from scripts import archive_qcor_icf_fields as archive
from scripts import qualify_qcor_opo_linkage as registry_proof
from scripts import build_cms_certification_regulatory as cert
from scripts import enrich_qcor_hospice as prefix_reference
from scripts.qualify_cms_public_notice_linkage import RegistryLookup,CERT_PIN
from build_combined import require,sha

ROOT=archive.ROOT
PIN=ROOT/"research/qcor_icf_private_archive_receipt_20261204.json"
RECEIPT="3198a23757895ec8f83325a96f06c4a658df3a24bc37a936aad9709b111110bc"
N=385707
FIELDS=archive.q.FIELDS+("registry_association_state","registry_candidate_ordinal")
STATES=archive.q.STATES
SCOPE=("Historical ICF-IID source observations; preserve exact normalized source identifiers, reported jurisdictions, source tags, "
       "unknown survey-type states and separate memo semantics. Same-state exact iQIES type-8 candidate only; no confirmed facility, "
       "property, correction or current compliance. Source authority is not established by this projection. Public reuse and delivery remain pending.")
MAX_ROWS=20000
MAX_SHARD=16*1024*1024
MAX_TOTAL=256*1024*1024

def proof():
    p=json.loads(PIN.read_bytes());a,b=p["archive"],p["independent_readback"];r=a["receipt"]
    require(p["status"]=="INDEPENDENT_ARTIFACT_RECONCILED" and p["source_commit"]=="1abc9674eb40e5b74c5407a0f88b8555bdf46eeb"
            and p["workflow_run"]==47336515320 and p["jobs"]=={"qualify":145053156918,"archive":145053344365,"readback":145055217870}
            and p["all_jobs_pass"] is True and p["independent_artifact_byte_rehash"] is True and p["independent_receipt_parity"] is True
            and p["archive_artifact"]["sha256"]=="d4cd5d01f076d2837f3ed1c93bb16b5509f148af83464e9de28abe8a6a7923f6"
            and p["readback_artifact"]["sha256"]=="f418ec7ba2cd7efef6c3504dcafa27e563e4f2bb1f9499a2694d713dc68f81d4"
            and a["status"]==b["status"]=="PASS" and a["publisher_downloads"]==1 and b["publisher_downloads"]==0
            and a["independent_sqlite_reconciliation"] is b["independent_sqlite_reconciliation"] is True
            and a["receipt"]==b["receipt"] and p["receipt_sha256"]==RECEIPT==hashlib.sha256(archive.a.encode(r)).hexdigest()
            and r["key"]==archive.KEY and r["source_sha256"]==archive.DIGEST and r["status"]=="COMPLETE"
            and r["summary"]["stored_rows"]==N and r["summary"]["projected_rows_sha256"]==archive.PROJECTED
            and r["summary"]["projected_fields"]==list(archive.q.FIELDS)
            and r["summary"]["tag_selector_sha256"]==archive.q.DOMAIN_SHA
            and p["public_promotion"] is a["public_promotion"] is b["public_promotion"] is r["public_promotion"] is False
            and r["reuse_review"]=="pending","exact independently rehashed ICF source archive")
    return r

def type_code():
    d=registry_proof.read_pinned_json(registry_proof.DICTIONARY,registry_proof.DICT_BLOB)
    c=registry_proof.read_pinned_json(registry_proof.CROSSWALK,registry_proof.CROSSWALK_BLOB)
    matches=[x for x in d["mapping_sheets"]["M1"]["entries"] if x["label"]=="Intermediate Care Facility for Individuals with Intellectual Disabilities"]
    fields=[x for x in c["fields"] if x["field"]=="prvdr_type_id"]
    require(d["source"]["sha256"]=="bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
            and c["source_dictionary_blob"]==registry_proof.DICT_BLOB and c["source_release"]=="2026 Q3"
            and len(matches)==len(fields)==1 and matches[0]["code"]=="8" and fields[0]["mapping_reference"]=="M1",
            "documented ICF-IID provider type")
    return "8"

def classify(ident,state,status,contexts,lookup,prefixes):
    if status!="qualified_postal_code" or state not in STATES:return "unqualified_reported_state",None
    if len(contexts[ident])!=1:return "conflicting_reported_states",None
    if ident[:2] not in prefixes:return "unqualified_source_prefix",None
    if prefixes[ident[:2]]!=state:return "source_prefix_state_conflict",None
    if lookup.get("qies",ident) is not None:return "qies_namespace_collision",None
    item=lookup.get("iqies",ident)
    if item is None:return "no_iqies_candidate",None
    r=item["record"]
    if r[1]!=state:return "registry_state_mismatch",None
    if not isinstance(r[2],str) or not r[2].isdigit() or str(int(r[2]))!="8":return "registry_type_mismatch",None
    require(type(r[0]) is int and 0<r[0]<=cert.SOURCES["iqies"][1]+1 and item["directory_candidates"]==[],
            "exact type-8 historical registry row; no directory inference")
    return "iqies_icf_registry_candidate",r[0]

def project(rows,lookup,prefixes):
    contexts=defaultdict(set)
    for o,r in enumerate(rows,2):
        require(len(r)==len(archive.q.FIELDS) and r[0]==o and archive.q.q.provider_key(r[1])==r[1]
                and r[4] in STATES and r[5]=="qualified_postal_code","exact source ordinal, identifier and state")
        contexts[r[1]].add(r[4])
    cache={};out=[]
    for r in rows:
        k=(r[1],r[4],r[5])
        if k not in cache:cache[k]=classify(*k,contexts,lookup,prefixes)
        out.append(list(r)+list(cache[k]))
    require(len(out)==len(rows),"full source population")
    return out

def summarize(rows,expected):
    require(len(rows)==expected,"population")
    states=Counter();kinds=Counter();types=Counter();associations=Counter();presence={k:Counter() for k in FIELDS}
    keys=set();matched=set();h=hashlib.sha256()
    for o,r in enumerate(rows,2):
        require(len(r)==len(FIELDS) and r[0]==o and r[4] in STATES,"source ordinal and fields")
        require((r[14] is not None)==(r[13]=="iqies_icf_registry_candidate")
                and (r[14] is None or type(r[14]) is int and 0<r[14]<=cert.SOURCES["iqies"][1]+1),"association state")
        states[r[4]]+=1;kinds[r[12]]+=1;types[r[7]]+=1;associations[r[13]]+=1;keys.add(r[1])
        if r[14] is not None:matched.add(r[14])
        for k,v in zip(FIELDS,r):presence[k]["null" if v is None else "retained"]+=1
        h.update(archive.q.encoded(r)+b"\n")
    require(all(sum(x.values())==expected for x in [states,kinds,types,associations,*presence.values()]),"all field populations")
    return {"source_observations":expected,"state_observations":dict(sorted(states.items())),
            "enriched_row_kinds":dict(sorted(kinds.items())),"survey_type_status":dict(sorted(types.items())),
            "registry_association_states":dict(sorted(associations.items())),
            "distinct_source_identifiers":len(keys),"distinct_registry_candidate_ordinals":len(matched),
            "field_presence":{k:dict(sorted(v.items())) for k,v in presence.items()},
            "projected_rows_sha256":h.hexdigest(),"original_projection_sha256":archive.row_digest([r[:13] for r in rows])}

def chunks(rows):
    groups=defaultdict(list)
    for r in rows:groups[r[4]].append(r)
    for state,rs in sorted(groups.items()):
        for i in range(0,len(rs),MAX_ROWS):
            yield f"{state}-{i//MAX_ROWS:03d}",state,rs[i:i+MAX_ROWS]

def write_pack(root,meta,rows):
    require(not root.exists() and not root.is_symlink(),"fresh pack")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    m={"format_version":1,"source":meta,"summary":summarize(rows,len(rows)),"shards":{}};total=0
    for key,state,part in chunks(rows):
        raw=archive.a.encode({"format_version":1,"source_sha256":meta["source_sha256"],"state":state,"key":key,"rows":part})
        require(0<len(raw)<=MAX_SHARD,"shard bound");total+=len(raw)
        (root/"shards"/(key+".json")).write_bytes(raw)
        m["shards"][key]={"state":state,"rows":len(part),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    require(total<=MAX_TOTAL,"pack bound")
    (root/"manifest.json").write_bytes(archive.a.encode(m))

def verify_pack(root,meta,expected):
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}=={"manifest.json","shards"},"pack inventory")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"manifest paths")
    m=archive.delivery.decode(mp.read_bytes());summary=summarize(expected,len(expected))
    expected_parts={key:(state,rs) for key,state,rs in chunks(expected)}
    require(set(m)=={"format_version","source","summary","shards"} and m["format_version"]==1 and m["source"]==meta
            and m["summary"]==summary and set(m["shards"])==set(expected_parts)
            and {p.name for p in sd.iterdir()}=={k+".json" for k in expected_parts},"exact manifest and shard membership")
    rows=[];total=0
    for key,p in sorted(m["shards"].items()):
        state,part=expected_parts[key];f=sd/(key+".json")
        require(re.fullmatch(r"[A-Z]{2}-[0-9]{3}",key) and state in STATES and f.is_file() and not f.is_symlink()
                and set(p)=={"state","rows","bytes","sha256"} and p["state"]==state and p["rows"]==len(part)
                and 0<f.stat().st_size==p["bytes"]<=MAX_SHARD and sha(f)==p["sha256"],"exact shard pin")
        d=archive.delivery.decode(f.read_bytes())
        require(d=={"format_version":1,"source_sha256":meta["source_sha256"],"state":state,"key":key,"rows":part},"every source field and candidate")
        rows.extend(d["rows"]);total+=p["bytes"]
    rows.sort(key=lambda r:r[0])
    require(total<=MAX_TOTAL and rows==expected and summarize(rows,len(rows))==summary,"full ordinal roundtrip")
    return {"status":"ICF_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED","manifest_sha256":sha(mp),"shards":len(m["shards"]),
            "shard_bytes":total,"summary":summary,"source_sha256":meta["source_sha256"],"source_observations":len(rows),
            "projected_fields":list(FIELDS),"publisher_downloads":0,"azure_writes":0,"retained_public_rows":0,
            "row_artifacts_uploaded":False,"public_promotion":False,"scope":SCOPE}

def build(root):
    pin=proof();expected=archive.proof();archive.q.validate_prior();require(type_code()=="8","type scope")
    archive.a.run_key(os.environ);os.umask(0o077);store=archive.storage.SourceAzure(os.environ)
    try:
        national=archive.storage.national_manifest(store)
        prior=archive.old_rows(root)
        rec=archive.independent(store,national,root,expected,prior)
        require(rec==pin,"exact archive replay")
        source=archive.read(root/"restored.sqlite3")
        lookup=RegistryLookup(pack=root/"prior-delivery/web/cms-certification")
        require(lookup.manifest["sources"]["iqies"]["source_sha256"]==cert.SOURCES["iqies"][0]
                and lookup.manifest["sources"]["iqies"]["period"]==cert.PERIOD,"exact historical registry edition")
        rows=project(source,lookup,prefix_reference.codes());s=summarize(rows,N)
        require(s["original_projection_sha256"]==archive.PROJECTED and s["distinct_source_identifiers"]==6239
                and s["state_observations"]==rec["summary"]["reported_state_counts"]
                and s["enriched_row_kinds"]==rec["summary"]["enriched_row_kinds"]
                and s["survey_type_status"]==rec["summary"]["survey_type_status"],"exact private source and field counts")
        meta={"source_id":"FS-031","source_sha256":archive.DIGEST,"report_url":archive.q.REPORT,"fields":list(FIELDS),
              "source_observations":N,"source_date_min":rec["summary"]["survey_date_min"],"source_date_max":rec["summary"]["survey_date_max"],
              "private_archive_receipt_sha256":RECEIPT,"source_projection_sha256":archive.PROJECTED,
              "certification_period":cert.PERIOD,"certification_manifest_sha256":CERT_PIN,"registry_type":"8",
              "publication_status":"CANDIDATE_NOT_APPROVED","scope":SCOPE}
        pack=root/"native-candidate";write_pack(pack,meta,rows);result=verify_pack(pack,meta,rows)
        archive.ext.unchanged(store,national);return pack,result
    finally:store.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        with tempfile.TemporaryDirectory(prefix="icf-native-") as td:_,result=build(Path(td))
        with args.receipt.open("xb") as f:f.write(archive.a.encode(result))
        print("FACILITYSIGNAL_ICF_NATIVE_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(e.__traceback__)[-6:]]
        p.exit(1,"ICF native candidate stopped; "+json.dumps({"type":type(e).__name__,"locations":locations})+"; no row values emitted.\n")
if __name__=="__main__":main()
