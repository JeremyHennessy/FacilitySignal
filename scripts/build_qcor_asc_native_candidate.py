"""Private ASC native factual pack; exact source and type-11 registry replay.
No publisher requests, Azure writes, public row artifacts or public approval.
"""
import argparse,hashlib,json,os,re,tempfile
from collections import Counter,defaultdict
from pathlib import Path
from scripts import archive_qcor_asc_fields as archive
from scripts import qualify_qcor_opo_linkage as registry_proof
from scripts import build_cms_certification_regulatory as cert
from scripts import qualify_qcor_asc_registry_linkage as linkage
from scripts.qualify_cms_public_notice_linkage import RegistryLookup,CERT_PIN
from build_combined import require,sha

ROOT=archive.ROOT
PIN=ROOT/"research/qcor_asc_private_archive_receipt_20261204.json"
RECEIPT="022c606edbd1d806888f6f7b353a1b27d7d1940b920f4825596d148bd5270746"
N=61524
FIELDS=archive.q.FIELDS+("registry_association_state","registry_candidate_ordinal")
STATES=archive.q.STATES
SCOPE=("Exact historical ASC factual source observations. Preserve long source-native identifiers, survey dates, jurisdiction, "
       "tag types and explicit unknown states. Exact same-state iQIES type-11 candidate only; no truncation, current compliance, "
       "physical property or correction inference. Source authority not present in this projection. Public reuse separately qualified.")
MAX_ROWS=20000
MAX_SHARD=16*1024*1024
MAX_TOTAL=96*1024*1024

def proof():
    p=json.loads(PIN.read_bytes());a,b=p["archive"],p["independent_readback"];r=a["receipt"];l=p["linkage"]
    require(p["status"]=="INDEPENDENT_ARTIFACT_RECONCILED" and p["source_commit"]=="f7cef690b3bdde7482a2eebe7b6937814e9b735c"
            and p["workflow_run"]==47337919108 and p["jobs"]=={"qualify":145057951461,"archive":145058084705,"readback":145058975340}
            and p["all_jobs_pass"] is p["independent_artifact_byte_rehash"] is p["independent_receipt_parity"] is True
            and p["archive_artifact"]["sha256"]=="166878548bdd75302412e1ed04b4ebebc672511a1b92ab76399f3f53b45a5730"
            and p["readback_artifact"]["sha256"]=="d3316924f328684622a5cff6ec71c136c665d6d87c228bfa93f9ee9d6b866f3c"
            and p["linkage_artifact"]["sha256"]=="e9ed0a24effa8cb08c1e9086f9bc4aad4adbcc896372d6a02db622274d7bbe5c"
            and a["status"]==b["status"]=="PASS" and a["publisher_downloads"]==1 and b["publisher_downloads"]==0
            and a["independent_sqlite_reconciliation"] is b["independent_sqlite_reconciliation"] is True
            and a["receipt"]==b["receipt"] and p["receipt_sha256"]==RECEIPT==hashlib.sha256(archive.a.encode(r)).hexdigest()
            and r["key"]==archive.KEY and r["source_sha256"]==archive.DIGEST and r["status"]=="COMPLETE"
            and r["summary"]["stored_rows"]==N and r["summary"]["projected_rows_sha256"]==archive.PROJECTED
            and r["summary"]["projected_fields"]==list(archive.q.FIELDS) and r["reuse_review"]=="pending"
            and l["status"]=="ASC_REGISTRY_LINKAGE_CANDIDATE_QUALIFIED" and l["source_sha256"]==archive.DIGEST
            and l["source_projection_sha256"]==archive.PROJECTED and l["private_archive_receipt_sha256"]==RECEIPT
            and l["source_observations"]==N and l["distinct_source_identifiers"]==4483
            and l["association_states"]=={"iqies_asc_registry_candidate":61498,"no_iqies_candidate":26}
            and l["distinct_registry_candidate_ordinals"]==4479 and l["documented_provider_type"]=="11"
            and l["candidate_rows_sha256"]=="e8d63d91a09c4d0dcfce1f624baf54c09b8bec0be8f75be3cdcb65b859f764ef"
            and l["certification_manifest_sha256"]==CERT_PIN and l["certification_period"]==cert.PERIOD
            and l["azure_writes"]==l["publisher_downloads"]==l["retained_public_rows"]==0
            and p["public_promotion"] is a["public_promotion"] is b["public_promotion"] is r["public_promotion"] is l["public_promotion"] is False,
            "exact independently rehashed ASC archive and linkage")
    return r,l

def project(rows,lookup,code):
    require(code=="11","exact ASC registry type")
    contexts=defaultdict(set)
    for o,r in enumerate(rows,2):
        require(len(r)==len(archive.q.FIELDS) and r[0]==o and re.fullmatch(r"[0-9]{2}C[0-9]{7}",r[1])
                and r[4] in STATES and r[5]=="qualified_postal_code","exact source ordinal, long ID and state")
        contexts[r[1]].add(r[4])
    cache={};out=[];h=hashlib.sha256()
    for r in rows:
        k=(r[1],r[4],r[5])
        if k not in cache:cache[k]=linkage.classify(*k,contexts,lookup,code)
        state,candidate=cache[k]
        h.update(archive.q.encoded([r[0],state,candidate])+b"\n")
        out.append(list(r)+[state,candidate[1] if candidate is not None else None])
    require(len(out)==len(rows),"full source population")
    return out,h.hexdigest()

def summarize(rows,expected):
    require(len(rows)==expected,"population")
    states=Counter();kinds=Counter();types=Counter();associations=Counter();presence={k:Counter() for k in FIELDS}
    keys=set();matched=set();h=hashlib.sha256()
    for o,r in enumerate(rows,2):
        require(len(r)==len(FIELDS) and r[0]==o and r[4] in STATES,"source ordinal and fields")
        require((r[14] is not None)==(r[13]=="iqies_asc_registry_candidate")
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
    return {"status":"ASC_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED","manifest_sha256":sha(mp),"shards":len(m["shards"]),
            "shard_bytes":total,"summary":summary,"source_sha256":meta["source_sha256"],"source_observations":len(rows),
            "projected_fields":list(FIELDS),"publisher_downloads":0,"azure_writes":0,"retained_public_rows":0,
            "row_artifacts_uploaded":False,"public_promotion":False,"scope":SCOPE}

def build(root):
    pin,expected_link=proof();expected=archive.proof();archive.q.validate_prior();code=linkage.type_code()
    archive.a.run_key(os.environ);os.umask(0o077);store=archive.storage.SourceAzure(os.environ)
    try:
        national=archive.storage.national_manifest(store)
        prior=archive.old_rows(root);rec=archive.independent(store,national,root,expected,prior)
        require(rec==pin,"exact archive replay")
        source=archive.read(root/"restored.sqlite3")
        lookup=RegistryLookup(pack=root/"prior-delivery/web/cms-certification")
        require(lookup.manifest["sources"]["iqies"]["source_sha256"]==cert.SOURCES["iqies"][0]
                and lookup.manifest["sources"]["iqies"]["period"]==cert.PERIOD,"exact historical registry edition")
        actual=linkage.analyze(source,lookup,N,code)
        require(all(actual[k]==expected_link[k] for k in actual),"exact prior linkage qualification replay")
        rows,pairs_digest=project(source,lookup,code);s=summarize(rows,N)
        require(pairs_digest==expected_link["candidate_rows_sha256"]
                and s["original_projection_sha256"]==archive.PROJECTED and s["distinct_source_identifiers"]==4483
                and s["state_observations"]==rec["summary"]["reported_state_counts"]
                and s["enriched_row_kinds"]==rec["summary"]["enriched_row_kinds"]
                and s["survey_type_status"]==rec["summary"]["survey_type_status"]
                and s["registry_association_states"]==expected_link["association_states"]
                and s["distinct_registry_candidate_ordinals"]==expected_link["distinct_registry_candidate_ordinals"],
                "exact private source, association and field counts")
        meta={"source_id":"FS-025","source_sha256":archive.DIGEST,"report_url":archive.q.REPORT,"fields":list(FIELDS),
              "source_observations":N,"source_date_min":rec["summary"]["survey_date_min"],"source_date_max":rec["summary"]["survey_date_max"],
              "private_archive_receipt_sha256":RECEIPT,"source_projection_sha256":archive.PROJECTED,
              "registry_candidate_rows_sha256":pairs_digest,"certification_period":cert.PERIOD,"certification_manifest_sha256":CERT_PIN,
              "registry_type":"11","publication_status":"CANDIDATE_NOT_APPROVED","scope":SCOPE}
        pack=root/"native-candidate";write_pack(pack,meta,rows);result=verify_pack(pack,meta,rows)
        archive.ext.unchanged(store,national);return pack,result
    finally:store.close()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        with tempfile.TemporaryDirectory(prefix="asc-native-") as td:_,result=build(Path(td))
        with args.receipt.open("xb") as f:f.write(archive.a.encode(result))
        print("FACILITYSIGNAL_ASC_NATIVE_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(e.__traceback__)[-6:]]
        p.exit(1,"ASC native candidate stopped; "+json.dumps({"type":type(e).__name__,"locations":locations})+"; no row values emitted.\n")
if __name__=="__main__":main()
