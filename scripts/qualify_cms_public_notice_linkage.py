"""Read-only qualification of CMS legal-notice factual fields and exact candidates.

No publisher requests, names, documents, hashes of names, or individual row values
leave this workflow. Directory matches require reported state, exact institutional
identifier and an explicit supported provider-family map. Laboratory registry
candidates are separate from properties. A notice date is not an effective date.
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require
from scripts import archive_cms_public_notices as notice
from scripts import build_cms_certification_regulatory as cert
from scripts import regulatory_blob_delivery as delivery

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/cms_public_notices_archive_receipt_20261202.json"
DELIVERY_PIN=ROOT/"research/regulatory_blob_delivery_cmp_receipt_20261201.json"
CERT_PIN=delivery.PACKS["cms-certification"][0]
FAMILIES={
    "Hospital":("hospital","rehabilitation","long-term-hospital"),
    "Critical Access Hospital (CAH)":("hospital",),
    "Skilled Nursing Facility (SNF)":("nursing",),
    "Nursing Facility (NF)":("nursing",),
    "Home Health Agency (HHA)":("home-health",),
    "Hospice":("hospice",),
    "End Stage Renal Disease Facility (ESRDs)":("dialysis",),
    "End Stage Renal Disease Facility (ESRD)":("dialysis",),
}
SCOPE=("Notice-date observations, not effective termination or current certification. "
       "Exact reported identifier and state with an explicit broad provider-family scope "
       "are candidates only. CLIA is a separate laboratory registry, never a property join. "
       "Conflicting reported identifier contexts and unresolved actions remain unlinked. "
       "No names, document URLs, content, private digests or unsupported identifiers in public output.")

def pinned():
    p=json.loads(PIN.read_text());x,y=p["archive"],p["independent_readback"];r=x["receipt"]
    require(p["run"]==46779601739 and p["independent_readback_job"]==143114310986
            and x["status"]==y["status"]=="PASS" and r==y["receipt"]
            and r["key"]==notice.KEY and r["source_sha256"]==notice.DIGEST
            and r["summary"]["stored_rows"]==382 and r["public_promotion"] is False
            and y["publisher_downloads"]==0 and y["independent_sqlite_reconciliation"] is True,
            "exact notice receipt")
    d=json.loads(DELIVERY_PIN.read_text())
    require(d["source_observations"]==2564572 and d["shards"]==1797 and d["public_promotion"] is False
            and d["independent_restore"]["status"]=="PASS","seven-family delivery pin")
    return r,d

class Registry:
    """Load only required exact shard bytes from the independently restored delivery."""
    def __init__(self,root,directory):
        self.root=root;self.directory=directory;self.cache={}
        raw=(root/"manifest.json").read_bytes()
        require(cert.digest(raw)==CERT_PIN,"certification manifest pin")
        self.m=delivery.decode(raw)
        require(self.m["format_version"]==1 and self.m["directories"]==cert.directory_pins()
                and set(self.m["sources"])==set(cert.SOURCES)
                and len(self.m["shards"])==222,"certification scope")
        for name,(sha,n) in cert.SOURCES.items():
            p=self.m["sources"][name]
            require(p["source_sha256"]==sha and p["source_rows"]==n
                    and p["period"]==cert.PERIOD and p["fields"]==cert.FIELDS,"registry source pin")

    def get(self,registry,key):
        name=cert.bucket(registry,key)
        if name not in self.m["shards"]:return None
        if name not in self.cache:
            pin=self.m["shards"][name];raw=(self.root/"shards"/(name+".json")).read_bytes()
            require(len(raw)==pin["bytes"]<=cert.MAX_SHARD and cert.digest(raw)==pin["sha256"],"registry shard pin")
            doc=delivery.decode(raw)
            require(set(doc)=={"format_version","registry","source_sha256","bucket","records"}
                    and doc["format_version"]==1 and doc["registry"]==registry
                    and doc["source_sha256"]==cert.SOURCES[registry][0] and doc["bucket"]==name
                    and len(doc["records"])==pin["records"],"registry shard contract")
            self.cache[name]=doc["records"]
        item=self.cache[name].get(key)
        if item is None:return None
        row,links=cert.check_item(registry,key,item,self.directory)
        require(sorted(p[0] for p in links)==cert.expected_pairs(registry,key,row,self.directory),"registry candidate parity")
        return row,links

def association(row,directory,registry):
    ordinal,_,day,typ,state,action,_,ident,_,shape=row
    # Never infer a jurisdiction from the identifier or match across source type.
    families=FAMILIES.get(typ,())
    if ident is None:return "identifier_unresolved",[],None
    if state is None:return "state_missing",[],None
    if typ=="Clinical Lab":
        if shape!="clia_10":return "identifier_namespace_unqualified",[],None
        hit=registry.get("clia",ident)
        if hit is None:return "clia_no_registry_candidate",[],None
        if hit[0][1] is None:return "clia_registry_state_missing",[],None
        if hit[0][1]!=state:return "clia_registry_state_conflict",[],None
        require(not hit[1],"CLIA directory association forbidden")
        return "clia_same_state_registry_candidate",[],["clia",ident,state]
    if not families:return "provider_family_not_supported",[],None
    if shape not in ("numeric_6","alphanumeric_6"):return "identifier_namespace_unqualified",[],None
    candidates=sorted([s,state,ident] for s in families if directory.get((s,ident))==state)
    # Independently reconcile direct same-state membership using an unindexed scan.
    oracle=sorted([s,st,k] for (s,k),st in directory.items() if s in families and k==ident and st==state)
    require(candidates==oracle,"directory membership parity")
    scopes={cert.SCOPES[s] for s in families};require(len(scopes)==1,"family registry scope")
    reg,kind=next(iter(scopes));hit=registry.get(reg,ident)
    registry_candidate=None
    if hit is not None:
        record,_=hit
        # Preserve contrary registry evidence rather than silently promoting
        # a directory candidate through a contradictory registry context.
        if record[1] is None:return "registry_state_missing",[],None
        if record[1]!=state:return "registry_state_conflict",[],None
        if record[2] is None or not record[2].isdigit() or str(int(record[2]))!=kind:
            return "registry_type_conflict",[],None
        registry_candidate=[reg,ident,state]
    # Directory linkage and registry corroboration are separate evidence grains.
    if len(candidates)==1:return "single_directory_candidate",candidates,registry_candidate
    if candidates:return "multiple_directory_candidates",candidates,registry_candidate
    if registry_candidate:return "registry_candidate_only",[],registry_candidate
    if any(directory.get((s,ident)) is not None for s in families):return "directory_state_conflict",[],None
    return "no_directory_or_registry_candidate",[],None

def project(rows,directory,registry,expected_rows):
    result=[];states=Counter();by_type={};pair_count=0;reg_count=Counter();reg_keys=set()
    directory_keys=set();ident_public=0
    contexts=defaultdict(set)
    for row in rows:
        contexts[row[8]].add((row[3],row[4]))
    for row in rows:
        ordinal,_,day,typ,state,action,_,ident,_,shape=row
        require(ordinal==len(result)+1,"source ordinal")
        if ident is None:st,candidates,reg="identifier_unresolved",[],None
        elif state is None:st,candidates,reg="state_missing",[],None
        elif len(contexts[row[8]])!=1:st,candidates,reg="conflicting_notice_context",[],None
        elif action is None:st,candidates,reg="unresolved_action",[],None
        else:st,candidates,reg=association(row,directory,registry)
        states[st]+=1
        by_type.setdefault(typ,Counter())[st]+=1
        pair_count+=len(candidates)
        directory_keys.update(tuple(c) for c in candidates)
        if reg:
            reg_count[reg[0]]+=1;reg_keys.add(tuple(reg))
        # Only identifiers independently present in an already-public scoped
        # directory or registry are eligible; unsupported values stay private.
        public_ident=ident if candidates or reg else None
        ident_public+=int(public_ident is not None)
        result.append([ordinal,day,typ,state,action,shape,public_ident,st,candidates,reg])
    require(len(result)==expected_rows==sum(states.values()),"notice population parity")
    return result,{"source_observations":len(result),"association_states":dict(sorted(states.items())),
        "association_states_by_type":{k:dict(sorted(v.items())) for k,v in sorted(by_type.items())},
        "directory_candidate_pairs":pair_count,"distinct_directory_candidates":len(directory_keys),
        "registry_candidate_observations":dict(sorted(reg_count.items())),
        "distinct_registry_candidates":len(reg_keys),"eligible_public_identifier_rows":ident_public,
        "withheld_identifier_rows":len(result)-ident_public,"unresolved_action_rows":sum(x[4] is None for x in result),
        "missing_state_rows":sum(x[3] is None for x in result),"multi_context_reported_identifiers":sum(len(v)>1 for v in contexts.values()),"confirmed_property_links":0,
        "provider_names_retained":0,"document_downloads":0,"public_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh receipt")
        pin,d=pinned();a.run_key(os.environ);os.umask(0o077)
        source_store=notice.storage.SourceAzure(os.environ)
        try:
            national=notice.storage.national_manifest(source_store)
            with tempfile.TemporaryDirectory(prefix="cms-public-notice-linkage-") as td:
                root=Path(td);source_root=root/"notice";source_root.mkdir()
                stage="source_archive_readback"
                expected=notice.proof()
                require(notice.independent(source_store,national,source_root,expected)==pin,"notice receipt parity")
                rows,summary=notice.read(source_root/"restored.sqlite3",expected)
                require(summary==pin["summary"],"notice summary parity")
                stage="regulatory_delivery_readback"
                store=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    rec=delivery.restore(store,d["release"],restored)
                    require(rec==d["independent_restore"],"delivery receipt parity")
                finally:store.close()
                stage="exact_linkage"
                directory=cert.load_directory()
                registry=Registry(restored/"web/cms-certification",directory)
                projected,result=project(rows,directory,registry,382)
                require(result["multi_context_reported_identifiers"]==summary["identifiers_with_multiple_provider_type_state_contexts"]==5,"notice context parity")
                result.update({"status":"FIELD_AND_LINKAGE_CANDIDATE_QUALIFIED","source_sha256":notice.DIGEST,
                               "delivery_release":d["release"],"certification_manifest_sha256":CERT_PIN,
                               "directory_pins":cert.directory_pins(),"projected_rows_sha256":notice.digest(projected),
                               "publisher_downloads":0,"azure_writes":0,"retained_public_rows":0,"scope":SCOPE,
                               "source_use_review":"Official factual notice dates, categories and jurisdiction only; omit names, documents and private field digests. Identifiers restricted to existing exact public source candidates. Separate publication qualification remains required."})
                notice.ext.unchanged(source_store,national)
        finally:source_store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("FACILITYSIGNAL_CMS_NOTICE_LINKAGE",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"CMS legal notice linkage stopped at {stage}; no private values emitted.\n")

if __name__=="__main__":main()
