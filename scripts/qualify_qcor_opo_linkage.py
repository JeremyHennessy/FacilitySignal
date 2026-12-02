"""Read-only OPO survey to historical iQIES registry candidate qualification.
No identity merges, public rows, publisher requests or Azure writes.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require
from scripts import archive_qcor_opo as archive
from scripts import regulatory_blob_delivery as delivery
from scripts.qualify_cms_public_notice_linkage import RegistryLookup, CERT_PIN
from scripts import build_cms_certification_regulatory as cert

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research"
DICTIONARY = RESEARCH / "iqies_full_dictionary_metadata_20261126.json"
CROSSWALK = RESEARCH / "iqies_semantic_application_crosswalk_20261126.json"
PIN = RESEARCH / "qcor_opo_archive_receipt_20261202.json"
DELIVERY_PIN = RESEARCH / "regulatory_blob_delivery_public_notice_receipt_20261202.json"
DICT_BLOB = "c1a7472e5af9fbfbde15ba0089125bd3667ace32"
CROSSWALK_BLOB = "52c58708bd65156fbac5d2f2c98fabeb72010b07"
DELIVERY_RELEASE = "e0f2267dec45003f272278cbe41fbe2ad6c7167519b955fe71d87e223259a7b2"
DELIVERY_RECEIPT = "d7ec05b60f1e6115006e2b3a7292bb399e8ff14123ddc76b1be066387341b480"
SCOPE = ("Exact same-state CCN and documented iQIES type 13 historical registry candidates only. "
         "Any QIES namespace collision or conflicting workbook state remains unresolved. "
         "The registry edition is Q3 2026, not necessarily contemporaneous with surveys. "
         "No physical site, operational status, current compliance or public publication inference.")

def read_pinned_json(path, blob):
    raw = path.read_bytes()
    require(hashlib.sha1(("blob %d" % len(raw)).encode()+b"\0"+raw).hexdigest()==blob,
            "exact metadata blob")
    return json.loads(raw)

def type_code():
    d = read_pinned_json(DICTIONARY, DICT_BLOB)
    c = read_pinned_json(CROSSWALK, CROSSWALK_BLOB)
    require(d["source"]["sha256"]=="bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
            and c["source_dictionary_blob"]==DICT_BLOB and c["source_release"]=="2026 Q3",
            "dictionary lineage")
    mapping = [x for x in d["mapping_sheets"]["M1"]["entries"] if x["label"]=="Organ Procurement Organization"]
    fields = [x for x in c["fields"] if x["field"]=="prvdr_type_id"]
    require(len(mapping)==1 and mapping[0]["code"]=="13" and len(fields)==1
            and fields[0]["mapping_reference"]=="M1", "documented type mapping")
    return "13"

def pinned():
    p = json.loads(PIN.read_text())
    x,y = p["archive"],p["independent_readback"]
    rec = x["receipt"]
    require(p["workflow_run"]==46798177518 and p["archive_job"]==143177498023
            and p["readback_job"]==143177679380 and x["status"]==y["status"]=="PASS"
            and rec==y["receipt"] and rec["key"]==archive.KEY
            and rec["source_sha256"]==archive.DIGEST and rec["summary"]["stored_rows"]==917
            and rec["public_promotion"] is False and y["publisher_downloads"]==0
            and y["independent_sqlite_reconciliation"] is True,"private OPO receipt")
    return rec

def pinned_delivery():
    d = json.loads(DELIVERY_PIN.read_text())
    require(d["release"]==DELIVERY_RELEASE and d["receipt_sha256"]==DELIVERY_RECEIPT
            and d["source_observations"]==2564954 and d["shards"]==1798
            and d["public_promotion"] is False and d["independent_restore"]["status"]=="PASS"
            and d["independent_restore"]["receipt_sha256"]==DELIVERY_RECEIPT,"delivery pin")
    return d

def classify(row, contexts, lookup, code):
    _,ccn,_,_,_,_,state,status = row
    if status!="qualified_postal_code" or state is None:
        return "unqualified_reported_state",None
    if len(contexts[ccn])!=1:
        return "conflicting_workbook_state",None
    item = lookup.get("iqies",ccn)
    if lookup.get("qies",ccn) is not None:
        return "qies_namespace_collision",None
    if item is None:
        return "no_iqies_candidate",None
    record = item["record"]
    if record[1]!=state:
        return "registry_state_mismatch",None
    if record[2]!=code:
        return "registry_type_mismatch",None
    require(not item["directory_candidates"],"unexpected OPO directory candidates")
    return "iqies_registry_candidate",("iqies",record[0])

def analyze(rows, lookup, code, expected):
    contexts = defaultdict(set)
    for row in rows:
        contexts[row[1]].add(row[6])
    counts = Counter(); provider = defaultdict(set); events=defaultdict(set)
    pairs = []; candidates = set()
    for row in rows:
        require(row[0]==len(pairs)+2,"workbook ordinal")
        state, candidate = classify(row,contexts,lookup,code)
        counts[state]+=1;provider[state].add(row[1]);events[state].add((row[1],row[2],row[3]))
        pairs.append((row[0],state,candidate))
        if candidate is not None:
            candidates.add(candidate)
    require(len(pairs)==expected==sum(counts.values()),"observation reconciliation")
    require(sum(len(s) for s in provider.values())==len(contexts),"provider partition")
    require(sum(len(s) for s in events.values())==len({(r[1],r[2],r[3]) for r in rows}),"event partition")
    return pairs,{"source_observations":expected,"association_states":dict(sorted(counts.items())),
                  "provider_keys_by_state":{k:len(v) for k,v in sorted(provider.items())},
                  "survey_event_keys_by_state":{k:len(v) for k,v in sorted(events.items())},
                  "distinct_registry_candidate_ordinals":len(candidates),
                  "multi_context_provider_keys":sum(len(v)>1 for v in contexts.values()),
                  "confirmed_property_links":0,"retained_public_rows":0,"publisher_downloads":0,
                  "azure_writes":0,"public_promotion":False,"scope":SCOPE}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh output")
        code=type_code();pin=pinned();q=archive.proof();d=pinned_delivery()
        stage="private_archive_readback"
        a.run_key(os.environ);os.umask(0o077)
        store=archive.storage.SourceAzure(os.environ)
        try:
            national=archive.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="qcor-opo-linkage-") as td:
                root=Path(td)
                require(archive.independent(store,national,root,q)==pin,"exact OPO archive receipt")
                rows,summary=archive.read(root/"restored.sqlite3",q)
                require(summary==pin["summary"],"source summary parity")
                stage="regulatory_delivery_readback"
                delivery_store=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    require(delivery.restore(delivery_store,d["release"],restored)==d["independent_restore"],
                            "exact delivery receipt")
                finally:delivery_store.close()
                stage="registry_verification"
                lookup=RegistryLookup(pack=restored/"web/cms-certification")
                require(lookup.manifest["sources"]["iqies"]["field_mapping"]["provider_type"]=="prvdr_type_id",
                        "documented field mapping")
                stage="candidate_qualification"
                pairs,result=analyze(rows,lookup,code,917)
                result.update({"status":"LINKAGE_CANDIDATE_QUALIFIED","source_sha256":archive.DIGEST,
                               "source_projection_sha256":pin["publisher"]["projected_rows_sha256"],
                               "certification_manifest_sha256":CERT_PIN,"certification_period":cert.PERIOD,
                               "delivery_release":d["release"],"delivery_receipt_sha256":d["receipt_sha256"],
                               "dictionary_blob":DICT_BLOB,"crosswalk_blob":CROSSWALK_BLOB,
                               "documented_iqies_type_code":code,"candidate_rows_sha256":archive.digest(pairs)})
                archive.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("FACILITYSIGNAL_QCOR_OPO_LINKAGE",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"OPO linkage stopped at {stage}; no private values emitted.\n")

if __name__=="__main__":main()
