"""Public factual OPO survey candidate, restored from verified private Blob.
The only outputs are a manifest and one allowlisted historical observation shard.
No names, addresses, narratives, correction inference or site equivalence.
"""
import argparse
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require, sha
from scripts import archive_qcor_opo as archive
from scripts import qualify_qcor_opo_linkage as qual
from scripts import regulatory_blob_delivery as delivery
from scripts import build_cms_certification_regulatory as cert

ROOT=Path(__file__).resolve().parents[1]
PIN=ROOT/"research/qcor_opo_linkage_receipt_20261202.json"
FIELDS=list(archive.COLS)+["registry_candidate_ordinal"]
SCOPE=("Historical CMS OPO 2567 source observations. Exact same-state iQIES type 13 "
       "registry candidates at Q3 2026, not physical sites or contemporaneous identity proof. "
       "Memo is not a citation; date is survey date, not correction. No current compliance, "
       "provider names, addresses or narratives. Source-native observations are not distinct surveys.")
USE=("Official public CMS QCOR OPO 2567 structured workbook fields only. Exact corroborated "
     "public CCN, event ID, survey date, tag code, derived row class, state and source ordinal. "
     "No third-party documents, narratives, personal names, unpublished findings or CMS endorsement.")

def proof():
    p=json.loads(PIN.read_text());v=p["result"]
    require(p["source_commit"]=="27c7df4f65cd112aa36205f065b4507c81e14507"
            and p["workflow_run"]==46799119395 and p["actual_job"]==143180845049
            and v["status"]=="LINKAGE_CANDIDATE_QUALIFIED" and v["source_sha256"]==archive.DIGEST
            and v["candidate_rows_sha256"]=="54bdb64081fce8f3adc9dbba7ff212fab0c5b01bdf3f45f31943d42331c81f55"
            and v["association_states"]=={"iqies_registry_candidate":917}
            and v["provider_keys_by_state"]=={"iqies_registry_candidate":58}
            and v["survey_event_keys_by_state"]=={"iqies_registry_candidate":263}
            and v["confirmed_property_links"]==v["publisher_downloads"]==v["azure_writes"]==v["retained_public_rows"]==0
            and v["public_promotion"] is False and v["certification_manifest_sha256"]==qual.CERT_PIN
            and v["dictionary_blob"]==qual.DICT_BLOB and v["crosswalk_blob"]==qual.CROSSWALK_BLOB
            and v["documented_iqies_type_code"]==qual.type_code(),"actual linkage proof")
    return v

def meta(pin):
    return {"source_id":"FS-021","source_key":archive.KEY,"source_sha256":archive.DIGEST,
            "source_url":pin["publisher"]["url"],"report_url":pin["publisher"]["report_url"],
            "source_capture":pin["publisher"]["retrieved_at"],"publisher_edition_date":None,
            "linkage_qualification_run":46799119395,"certification_period":cert.PERIOD,
            "certification_manifest_sha256":qual.CERT_PIN,"fields":FIELDS,"source_use_scope":USE}

def project(rows,pairs):
    require(len(rows)==len(pairs),"project population")
    out=[]
    for row,(o,state,candidate) in zip(rows,pairs):
        require(row[0]==o and state=="iqies_registry_candidate" and candidate is not None
                and candidate[0]=="iqies" and type(candidate[1]) is int and candidate[1]>0,
                "public corroborated identity only")
        out.append(list(row)+[candidate[1]])
    return out

def validate(rows,lookup,expected,q,pin):
    require(type(rows) is list and len(rows)==q["stored_rows"] and
            all(type(r) is list and len(r)==len(FIELDS) and type(r[-1]) is int and r[-1]>0 for r in rows),
            "public row width and ordinal")
    source=[tuple(r[:-1]) for r in rows]
    s=archive.validate(source,q)
    require(s==pin["summary"] and archive.digest(source)==pin["publisher"]["projected_rows_sha256"],
            "exact retained factual row parity")
    pairs,actual=qual.analyze(source,lookup,qual.type_code(),q["stored_rows"])
    require(all(actual[k]==expected[k] for k in actual)
            and archive.digest(pairs)==expected["candidate_rows_sha256"]
            and project(source,pairs)==rows,"exact public registry candidate parity")
    return {"source_observations":s["stored_rows"],"distinct_provider_keys":s["distinct_provider_keys"],
            "distinct_survey_event_keys":s["distinct_survey_event_keys"],
            "events_with_nonmemo_tag":s["events_with_nonmemo_tag"],"events_without_nonmemo_tag":s["events_without_nonmemo_tag"],
            "row_kinds":s["row_kinds"],"reported_state_counts":s["reported_state_counts"],
            "survey_date_min":s["survey_date_min"],"survey_date_max":s["survey_date_max"],
            "distinct_registry_candidate_ordinals":actual["distinct_registry_candidate_ordinals"],
            "confirmed_property_links":0,"names_addresses_narratives_retained":0}

def write_pack(root,metadata,rows,summary):
    require(not root.exists() and not root.is_symlink(),"fresh output")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    raw=a.encode({"format_version":1,"source_sha256":metadata["source_sha256"],"rows":rows})
    require(0<len(raw)<=1024*1024,"shard byte bound")
    (root/"shards/observations.json").write_bytes(raw)
    m={"format_version":1,"source":metadata,"scope":SCOPE,"summary":summary,
       "shards":{"observations":{"bytes":len(raw),"sha256":delivery.digest(raw),"rows":len(rows)}}}
    (root/"manifest.json").write_bytes(a.encode(m))

def verify_pack(root,metadata,lookup,expected,q,pin):
    mp=root/"manifest.json";sd=root/"shards";sp=sd/"observations.json"
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}=={"manifest.json","shards"}
            and sd.is_dir() and not sd.is_symlink() and {p.name for p in sd.iterdir()}=={"observations.json"}
            and all(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=1024*1024 for p in (mp,sp)),"pack scope")
    m=delivery.decode(mp.read_bytes());s=delivery.decode(sp.read_bytes())
    require(set(m)=={"format_version","source","scope","summary","shards"} and m["format_version"]==1
            and m["source"]==metadata and m["scope"]==SCOPE and set(m["shards"])=={"observations"}
            and m["shards"]["observations"]=={"bytes":sp.stat().st_size,"sha256":sha(sp),"rows":len(s["rows"])}
            and set(s)=={"format_version","source_sha256","rows"} and s["format_version"]==1
            and s["source_sha256"]==metadata["source_sha256"],"manifest/shard contract")
    summary=validate(s["rows"],lookup,expected,q,pin)
    require(summary==m["summary"],"summary parity")
    return {"status":"PASS","manifest_sha256":sha(mp),"source_sha256":metadata["source_sha256"],
            "source_rows":len(s["rows"]),"shards":1,"summary":summary,"publisher_downloads":0,
            "azure_writes":0,"public_app_deployed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path)
    p.add_argument("--receipt",type=Path);args=p.parse_args();stage="preflight"
    try:
        pin=qual.pinned();expected=proof();q=archive.proof();metadata=meta(pin)
        if args.verify:
            require(args.receipt is None,"verify only")
            result=verify_pack(args.verify,metadata,qual.RegistryLookup(),expected,q,pin)
            print("QCOR_OPO_CANDIDATE_RECHECK",json.dumps(result,sort_keys=True),flush=True);return
        require(args.receipt is not None and not args.receipt.exists() and not args.build.exists()
                and not args.build.resolve().is_relative_to(ROOT) and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated outputs")
        a.run_key(os.environ);os.umask(0o077);source=archive.storage.SourceAzure(os.environ)
        try:
            national=archive.storage.national_manifest(source)
            with tempfile.TemporaryDirectory(prefix="opo-native-") as td:
                root=Path(td);stage="private_archive_restore"
                require(archive.independent(source,national,root,q)==pin,"exact source receipt")
                rows,summary=archive.read(root/"restored.sqlite3",q)
                require(summary==pin["summary"],"source summary parity")
                stage="verified_delivery_restore";d=qual.pinned_delivery()
                store=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    require(delivery.restore(store,d["release"],restored)==d["independent_restore"],"exact delivery receipt")
                finally:store.close()
                stage="strict_linkage_replay";lookup=qual.RegistryLookup(pack=restored/"web/cms-certification")
                pairs,actual=qual.analyze(rows,lookup,qual.type_code(),917)
                require(archive.digest(pairs)==expected["candidate_rows_sha256"]
                        and all(actual[k]==expected[k] for k in actual),"actual linkage proof parity")
                stage="allowlisted_public_candidate";public=project(rows,pairs)
                summary=validate(public,lookup,expected,q,pin)
                write_pack(args.build,metadata,public,summary)
                result=verify_pack(args.build,metadata,lookup,expected,q,pin)
                archive.ext.unchanged(source,national)
        finally:source.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("QCOR_OPO_CANDIDATE_BUILD",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"OPO public candidate stopped at {stage}; no private values emitted.\n")

if __name__=="__main__":main()
