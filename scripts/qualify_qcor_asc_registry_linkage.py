"""Read-only exact ASC source-ID/state to historical iQIES type-11 candidate review.

This is a post-archive readback qualification, not a provider identity merge,
six-character CCN conversion, current certification, or public admission.
"""
from collections import Counter,defaultdict
import hashlib
import re
import azure_national_archive as a
from build_combined import require
from scripts import qualify_qcor_opo_linkage as registry_proof
from scripts import build_cms_certification_regulatory as cert
from scripts import qualify_qcor_asc_fields as q
from scripts.qualify_cms_public_notice_linkage import RegistryLookup,CERT_PIN

SOURCE="829b8860894b7a723e727cfa90439ae330bcab12e83d76bf500ef15d10c5e664"
PROJECTED="e7071bb1d96bf66aa071194dacd864a4b405e171656f2423067530ca88ade8e7"
KEY="cms-qcor-asc-structured-fields"
SCOPE=("Exact same-state, long source-native ASC identifier and documented iQIES provider type 11 historical registry candidates only. "
       "No truncation, cross-namespace conversion, physical property inference or present certification/compliance. "
       "All unmatched/conflicting observations retained. No publisher acquisition, public rows, or storage writes in linkage.")

def type_code():
    d=registry_proof.read_pinned_json(registry_proof.DICTIONARY,registry_proof.DICT_BLOB)
    c=registry_proof.read_pinned_json(registry_proof.CROSSWALK,registry_proof.CROSSWALK_BLOB)
    fields=[x for x in c["fields"] if x["field"]=="prvdr_type_id"]
    matches=[x for x in d["mapping_sheets"]["M1"]["entries"] if x["label"]=="Ambulatory Surgical Center"]
    require(d["source"]["sha256"]=="bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
            and c["source_dictionary_blob"]==registry_proof.DICT_BLOB and c["source_release"]=="2026 Q3"
            and len(fields)==len(matches)==1 and fields[0]["mapping_reference"]=="M1" and matches[0]["code"]=="11",
            "documented ASC type mapping")
    return "11"

def classify(ident,st,status,contexts,lookup,code):
    if status!="qualified_postal_code" or st not in q.STATES:return "unqualified_reported_state",None
    if len(contexts[ident])!=1:return "conflicting_source_states",None
    if lookup.get("qies",ident) is not None:return "qies_namespace_collision",None
    item=lookup.get("iqies",ident)
    if item is None:return "no_iqies_candidate",None
    rec=item["record"]
    if rec[1]!=st:return "registry_state_mismatch",None
    if not isinstance(rec[2],str) or not rec[2].isdigit() or str(int(rec[2]))!=code:return "registry_type_mismatch",None
    require(type(rec[0]) is int and 0<rec[0]<=cert.SOURCES["iqies"][1]+1
            and item["directory_candidates"]==[],"exact ASC registry source record; no directory inference")
    return "iqies_asc_registry_candidate",("iqies",rec[0])

def analyze(rows,lookup,expected,code):
    require(len(rows)==expected and code=="11","full source scope")
    contexts=defaultdict(set)
    for ordinal,r in enumerate(rows,2):
        require(len(r)==len(q.FIELDS) and r[0]==ordinal and isinstance(r[1],str)
                and re.fullmatch(r"[0-9]{2}C[0-9]{7}",r[1]),"exact long ASC source identifier/ordinal")
        if r[5]=="qualified_postal_code":contexts[r[1]].add(r[4])
    counts=Counter();pairs=[];cache={};h=hashlib.sha256()
    for r in rows:
        k=(r[1],r[4],r[5])
        if k not in cache:cache[k]=classify(*k,contexts,lookup,code)
        state,candidate=cache[k];counts[state]+=1
        pair=(r[0],state,candidate);pairs.append(pair)
        h.update(q.encoded(list(pair))+b"\n")
    require(len(pairs)==sum(counts.values())==expected,"population reconciliation")
    return {"source_observations":expected,"association_states":dict(sorted(counts.items())),
            "distinct_source_identifiers":len({r[1] for r in rows}),
            "multi_state_source_identifiers":sum(len(v)>1 for v in contexts.values()),
            "distinct_registry_candidate_ordinals":len({x[2] for x in pairs if x[2]}),
            "candidate_rows_sha256":h.hexdigest(),"confirmed_facility_associations":0,"confirmed_property_links":0,
            "public_promotion":False,"retained_public_rows":0,"publisher_downloads":0,"azure_writes":0}

def qualify(rows,receipt,registry_pack):
    require(receipt["status"]=="COMPLETE" and receipt["key"]==KEY and receipt["source_sha256"]==SOURCE
            and receipt["summary"]["projected_rows_sha256"]==PROJECTED and receipt["summary"]["stored_rows"]==61524
            and receipt["public_promotion"] is False and receipt["reuse_review"]=="pending","exact restored private source")
    h=hashlib.sha256()
    for r in rows:h.update(q.encoded(list(r))+b"\n")
    require(h.hexdigest()==PROJECTED,"exact source rows")
    code=type_code();lookup=RegistryLookup(pack=registry_pack)
    require(lookup.manifest["sources"]["iqies"]["source_sha256"]==cert.SOURCES["iqies"][0]
            and lookup.manifest["sources"]["iqies"]["period"]==cert.PERIOD,"exact historical registry edition")
    s=analyze(rows,lookup,61524,code)
    require(s["distinct_source_identifiers"]==4483,"exact source identifier population")
    s.update(status="ASC_REGISTRY_LINKAGE_CANDIDATE_QUALIFIED",source_sha256=SOURCE,source_projection_sha256=PROJECTED,
             private_archive_receipt_sha256=hashlib.sha256(a.encode(receipt)).hexdigest(),
             certification_manifest_sha256=CERT_PIN,certification_period=cert.PERIOD,
             registry_source_sha256=cert.SOURCES["iqies"][0],documented_provider_type=code,scope=SCOPE)
    return s
