"""Read-only qualification of historical CMS legal-notice identifiers.

Match only exact reported type/state/identifier against independently pinned
registry and directory editions. Cross-context notice identifiers remain
unresolved. CLIA is a separate registry, never a facility or property identity.
No private values or row-level records leave the trusted execution.
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require, sha
from scripts import archive_cms_public_notices as archive
from scripts import build_cms_certification_regulatory as cert
from scripts import regulatory_blob_delivery as delivery

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/cms_public_notices_archive_receipt_20261202.json"
CERT_PIN="08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d"
DELIVERY_PIN=ROOT/"research/regulatory_blob_delivery_cmp_receipt_20261201.json"
TYPE_FAMILY={
    "Hospital":"hospital",
    "Critical Access Hospital (CAH)":"hospital",
    "Nursing Facility (NF)":"nursing",
    "Skilled Nursing Facility (SNF)":"nursing",
    "Home Health Agency (HHA)":"home-health",
    "Hospice":"hospice",
    "End Stage Renal Disease Facility (ESRDs)":"dialysis",
    "End Stage Renal Disease Facility (ESRD)":"dialysis",
}
SCOPE=("Exact source-reported type/state/identifier historical registry candidates. "
       "Hospital includes a broad hospital-category candidate for CAH; no subtype inference. "
       "CLIA laboratory registry observations remain separate. Cross-context identifiers, "
       "missing states, incompatible namespace, unqualified action and unmatched records "
       "remain unresolved. No confirmed properties, effective termination, current status "
       "or inferred sanctions.")

def pinned():
    p=json.loads(PIN.read_text());x,y=p["archive"],p["independent_readback"];rec=x["receipt"]
    require(x["status"]==y["status"]=="PASS" and rec==y["receipt"] and
            rec["key"]==archive.KEY and rec["source_sha256"]==archive.DIGEST and
            rec["summary"]["stored_rows"]==382 and rec["summary"]["provider_names_retained"]==0 and
            y["publisher_downloads"]==0 and y["independent_sqlite_reconciliation"] is True and
            rec["public_promotion"] is False,"pinned notice archive")
    return rec

def pinned_delivery():
    p=json.loads(DELIVERY_PIN.read_text())
    require(p["release"]=="b955087c91b291807bf40087ffacfe66c26efd21e296fd7e4574d9056794e2eb"
            and p["source_observations"]==2564572 and p["shards"]==1797
            and p["public_promotion"] is False and p["independent_restore"]["status"]=="PASS"
            and p["independent_restore"]["receipt_sha256"]==p["receipt_sha256"],"delivery pin")
    return p

class RegistryLookup:
    def __init__(self,root=ROOT,pack=None):
        self.root=root;self.pack=pack if pack is not None else root/"web/cms-certification"
        self.directory=cert.load_directory(root)
        require(sha(self.pack/"manifest.json")==CERT_PIN,"exact registry manifest pin")
        self.verified=cert.verify_candidate(self.pack,self.directory)
        require(self.verified["status"]=="PASS" and self.verified["manifest_sha256"]==CERT_PIN and
                self.verified["source_rows"]==799990,"registry edition verification")
        self.manifest=json.loads((self.pack/"manifest.json").read_text())
        self.cache={}
    def get(self,registry,identifier):
        bucket=cert.bucket(registry,identifier)
        if bucket not in self.manifest["shards"]:return None
        if bucket not in self.cache:
            p=self.pack/"shards"/(bucket+".json")
            require(sha(p)==self.manifest["shards"][bucket]["sha256"],"registry shard drift")
            self.cache[bucket]=json.loads(p.read_text())["records"]
        return self.cache[bucket].get(identifier)

def classify(row,contexts,lookup):
    o,rhash,day,typ,state,action,ahash,ident,ihash,shape=row
    if ident is None:return "unresolved_identifier",None,None
    if state is None:return "missing_reported_state",None,None
    if len(contexts[ihash])!=1:return "conflicting_notice_context",None,None
    if action is None:return "unresolved_action",None,None
    if typ=="Clinical Lab":
        if shape!="clia_10":return "incompatible_identifier_namespace",None,None
        registry="clia";family=None;code=None
    else:
        family=TYPE_FAMILY.get(typ)
        if family is None:return "unsupported_provider_type",None,None
        if shape not in {"numeric_6","alphanumeric_6"}:return "incompatible_identifier_namespace",None,None
        registry,code=cert.SCOPES[family]
    item=lookup.get(registry,ident)
    if item is None:return "no_registry_candidate",None,None
    record,pairs=item["record"],item["directory_candidates"]
    if record[1]!=state:return "registry_state_mismatch",None,None
    if code is not None and (not isinstance(record[2],str) or not record[2].isdigit() or str(int(record[2]))!=code):
        return "registry_type_mismatch",None,None
    candidate=(registry,record[0])
    if family is None:
        require(not pairs,"CLIA must not have directory candidate")
        return "clia_registry_candidate",candidate,None
    matching=[p for p in pairs if p[0]==family and p[1]==state and p[2]=="same_state"]
    require(len(matching)<=1,"unique source-family candidate")
    if matching:
        require(lookup.directory.get((family,ident))==state,"directory state parity")
        return "registry_and_directory_candidate",candidate,(family,state,ident)
    return "registry_candidate_without_directory",candidate,None

def analyze(rows,lookup,expected_count):
    contexts=defaultdict(set)
    for row in rows:
        contexts[row[8]].add((row[3],row[4]))
    counts=Counter();types=defaultdict(Counter);registry=Counter();directory=Counter();seen=set();records=[]
    for row in rows:
        require(row[0]==len(records)+1,"source ordinal")
        status,reg,site=classify(row,contexts,lookup)
        counts[status]+=1;types[row[3]][status]+=1
        if reg is not None:
            registry[reg[0]]+=1;seen.add(reg)
        if site is not None:directory[site[0]]+=1
        records.append((row[0],status,reg,site))
    require(len(records)==expected_count==sum(counts.values()) and
            sum(registry.values())==counts["registry_and_directory_candidate"]+counts["registry_candidate_without_directory"]+counts["clia_registry_candidate"] and
            sum(directory.values())==counts["registry_and_directory_candidate"],"association population")
    return records,{"notice_observations":expected_count,
        "association_states":dict(sorted(counts.items())),
        "association_states_by_reported_type":{k:dict(sorted(v.items())) for k,v in sorted(types.items())},
        "registry_candidate_mentions":dict(sorted(registry.items())),
        "distinct_registry_candidate_ordinals":len(seen),
        "directory_candidate_mentions":dict(sorted(directory.items())),
        "distinct_directory_candidates":len({x[3] for x in records if x[3] is not None}),
        "multi_context_reported_identifiers":sum(len(v)>1 for v in contexts.values()),
        "confirmed_property_links":0,"retained_public_rows":0,"publisher_downloads":0,"azure_writes":0,"public_promotion":False,"scope":SCOPE}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh output")
        pin=pinned();expected=archive.proof();d=pinned_delivery()
        stage="private_archive_readback"
        a.run_key(os.environ);os.umask(0o077)
        store=archive.storage.SourceAzure(os.environ)
        try:
            national=archive.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cms-public-notice-linkage-") as td:
                root=Path(td)
                require(archive.independent(store,national,root,expected)==pin,"exact notice archive receipt")
                rows,summary=archive.read(root/"restored.sqlite3",expected)
                require(summary==pin["summary"],"source summary parity")
                stage="verified_regulatory_delivery_readback"
                delivery_store=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    receipt=delivery.restore(delivery_store,d["release"],restored)
                    require(receipt==d["independent_restore"],"exact delivery receipt")
                finally:delivery_store.close()
                stage="registry_edition_verification"
                lookup=RegistryLookup(pack=restored/"web/cms-certification")
                stage="exact_candidate_qualification"
                pairs,result=analyze(rows,lookup,382)
                require(result["multi_context_reported_identifiers"]==5,"conflicting context partition")
                result.update({"status":"LINKAGE_CANDIDATE_QUALIFIED","source_sha256":archive.DIGEST,
                               "certification_manifest_sha256":CERT_PIN,"certification_period":cert.PERIOD,
                               "delivery_release":d["release"],"delivery_receipt_sha256":d["receipt_sha256"],
                               "directory_pins":cert.directory_pins(),"candidate_rows_sha256":archive.digest(pairs),
                               "source_use_review":"Factual notice date, reported type/state, qualified action and registry identifiers only; practitioner labels excluded. Public redistribution requires separate release qualification."})
                archive.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("FACILITYSIGNAL_CMS_PUBLIC_NOTICE_LINKAGE",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"CMS public notice linkage stopped at {stage}; no private values emitted.\n")

if __name__=="__main__":main()
