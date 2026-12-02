"""FS-181: allowlisted factual notice candidate from verified private Blob.

Retain notice date, source type/state, qualified action and explicit missingness.
Identifiers are emitted only with exact already-public registry corroboration.
No names, private row/field digests, document links, narratives, effective dates,
current certification or confirmed physical sites. Stage only an isolated
candidate; the common regulatory delivery release is a separate gate.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require, sha
from scripts import archive_cms_public_notices as archive
from scripts import qualify_cms_public_notice_linkage as qual
from scripts import build_cms_certification_regulatory as cert
from scripts import regulatory_blob_delivery as delivery

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/"research/cms_public_notice_linkage_receipt_20261202.json"
FIELDS=["source_ordinal","notice_date","reported_provider_type","reported_state","qualified_action",
        "reported_identifier_shape","association_state","registry_candidate","directory_candidate"]
REG_FIELDS=["registry","source_ordinal","reported_identifier","reported_state"]
DIR_FIELDS=["directory_source","reported_state","ccn"]
ASSOCIATED={"clia_registry_candidate","registry_candidate_without_directory","registry_and_directory_candidate"}
SHAPES={"numeric_6","alphanumeric_6","clia_10","other_alphanumeric_10","other","missing"}
SCOPE=("Historical CMS public notice observations, not effective termination or current certification. "
       "Only identifiers already corroborated in the exact public registry are included. "
       "Directory and CLIA associations are source-scoped candidates, not confirmed properties. "
       "Unresolved wording, jurisdiction, identifiers and associations are not inferred. "
       "No provider names, document URLs/bodies, or private field digests.")
USE=("Public factual notice dates, provider categories, jurisdictions and qualified action labels only; "
     "already-public exact registry identifiers in matched scope. No practitioner labels or third-party "
     "documents. CMS public source attribution; no endorsement. Historical capture, not a claim of "
     "current publication, completeness or effective sanctions.")

def proof():
    p=json.loads(PROOF.read_text());v=p["result"]
    require(p["source_id"]=="FS-181" and p["run"]==46781077134 and p["job"]==143119273423
            and p["source_commit"]=="0efc1077ac27b7dbf1c692928739310efc7987cc"
            and v["status"]=="LINKAGE_CANDIDATE_QUALIFIED" and v["source_sha256"]==archive.DIGEST
            and v["notice_observations"]==382 and v["multi_context_reported_identifiers"]==5
            and v["certification_manifest_sha256"]==qual.CERT_PIN
            and v["delivery_release"]==qual.pinned_delivery()["release"]
            and v["candidate_rows_sha256"]=="f166fffb286d889b2236f476f3580b5481c0eb1e296502cc794f3ef231425805"
            and v["confirmed_property_links"]==v["retained_public_rows"]==v["publisher_downloads"]==v["azure_writes"]==0
            and v["public_promotion"] is False,"actual linkage proof")
    return v

def source_meta(pin):
    p=pin["publisher"]
    return {"source_id":"FS-181","source_key":archive.KEY,"source_sha256":archive.DIGEST,
            "source_url":p["url"],"source_capture":p["retrieved_at"],"publisher_edition_date":None,
            "linkage_qualification_run":46781077134,"certification_manifest_sha256":qual.CERT_PIN,
            "certification_period":cert.PERIOD,"fields":FIELDS,"registry_candidate_fields":REG_FIELDS,
            "directory_candidate_fields":DIR_FIELDS,"source_use_scope":USE}

def project(rows,pairs):
    require(len(rows)==len(pairs),"project population")
    out=[]
    for row,match in zip(rows,pairs):
        o,_,day,typ,state,action,_,ident,_,shape=row
        ordinal,assoc,reg,site=match
        require(o==ordinal,"exact source order")
        candidate=None if reg is None else [reg[0],reg[1],ident,state]
        out.append([o,day,typ,state,action,shape,assoc,candidate,list(site) if site is not None else None])
    return out

def validate(rows,lookup,expected,source_summary):
    counts=Counter();types=defaultdict(Counter);reg_counts=Counter();directory_counts=Counter()
    actions=Counter();type_counts=Counter();states=Counter();shapes=Counter()
    pairs=[];reg_keys=set();site_keys=set();dates=[];unresolved_actions=0
    require(type(rows) is list and len(rows)==expected["notice_observations"],"source population")
    for i,row in enumerate(rows,1):
        require(type(row) is list and len(row)==len(FIELDS),"public field width")
        o,day,typ,state,action,shape,assoc,reg,site=row
        require(type(o) is int and o==i and isinstance(day,str) and date.fromisoformat(day).isoformat()==day
                and typ in archive.source.TYPES and (state is None or state in archive.source.STATES)
                and (action is None or action in archive.ALLOWED_ACTIONS) and shape in SHAPES
                and assoc in expected["association_states"],"public field domain")
        require((assoc in ASSOCIATED)==(reg is not None)
                and (assoc=="registry_and_directory_candidate")== (site is not None),"association field presence")
        rp=sp=None
        if reg is not None:
            require(type(reg) is list and len(reg)==4 and reg[0] in cert.SOURCES
                    and type(reg[1]) is int and reg[1]>0 and reg[3]==state and state is not None
                    and isinstance(reg[2],str) and archive.source.identifier_shape(reg[2])==shape
                    and action is not None,"public registry identifier scope")
            # Re-run the exact typed registry check against the pinned public edition.
            fake=(o,None,day,typ,state,action,None,reg[2],"fixture",shape)
            actual,rp,sp=qual.classify(fake,{"fixture":{(typ,state)}},lookup)
            require(actual==assoc and rp==(reg[0],reg[1]) and
                    (list(sp) if sp is not None else None)==site,"independent registry/directory parity")
            reg_counts[rp[0]]+=1;reg_keys.add(rp)
            if sp is not None:directory_counts[sp[0]]+=1;site_keys.add(sp)
        else:
            # Unsupported identifiers and all private field digests remain absent.
            require(site is None,"unresolved directory field")
        pairs.append((o,assoc,rp,sp));counts[assoc]+=1;types[typ][assoc]+=1
        type_counts[typ]+=1;states[state or "missing"]+=1;shapes[shape]+=1;dates.append(day)
        if action is None:unresolved_actions+=1
        else:actions[action]+=1
    require(archive.digest(pairs)==expected["candidate_rows_sha256"],"exact qualified association rows")
    require(dict(counts)==expected["association_states"] and
            {k:dict(v) for k,v in types.items()}==expected["association_states_by_reported_type"]
            and dict(reg_counts)==expected["registry_candidate_mentions"]
            and len(reg_keys)==expected["distinct_registry_candidate_ordinals"]
            and dict(directory_counts)==expected["directory_candidate_mentions"]
            and len(site_keys)==expected["distinct_directory_candidates"],"association totals")
    require(dict(actions)==source_summary["action_counts"] and unresolved_actions==source_summary["unresolved_action_rows"]
            and dict(type_counts)==source_summary["provider_type_counts"] and dict(states)==source_summary["jurisdiction_counts"]
            and dict(shapes)==source_summary["identifier_shape_counts"]
            and min(dates)==source_summary["notice_date_min"] and max(dates)==source_summary["notice_date_max"],"source factual field totals")
    return {"source_observations":len(rows),"association_states":dict(sorted(counts.items())),
            "directory_candidate_mentions":dict(sorted(directory_counts.items())),
            "distinct_directory_candidates":len(site_keys),"registry_candidate_mentions":dict(sorted(reg_counts.items())),
            "distinct_registry_candidate_ordinals":len(reg_keys),
            "action_counts":dict(sorted(actions.items())),"unresolved_action_rows":unresolved_actions,
            "provider_type_counts":dict(sorted(type_counts.items())),"jurisdiction_counts":dict(sorted(states.items())),
            "identifier_shape_counts":dict(sorted(shapes.items())),"notice_date_min":min(dates),"notice_date_max":max(dates),
            "withheld_identifier_rows":len(rows)-sum(reg_counts.values()),"provider_names_retained":0,
            "confirmed_property_links":0,"document_downloads":0}

def write_pack(root,meta,rows,summary):
    require(not root.exists() and not root.is_symlink(),"fresh output")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    raw=a.encode({"format_version":1,"source_sha256":meta["source_sha256"],"rows":rows})
    require(0<len(raw)<=1024*1024,"notice shard bound")
    (root/"shards/notices.json").write_bytes(raw)
    m={"format_version":1,"source":meta,"scope":SCOPE,"summary":summary,
       "shards":{"notices":{"bytes":len(raw),"sha256":delivery.digest(raw),"rows":len(rows)}}}
    (root/"manifest.json").write_bytes(a.encode(m))

def verify_pack(root,meta,lookup,expected,source_summary):
    mp=root/"manifest.json";sd=root/"shards";sp=sd/"notices.json"
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}=={"manifest.json","shards"}
            and sd.is_dir() and not sd.is_symlink() and {p.name for p in sd.iterdir()}=={"notices.json"}
            and all(p.is_file() and not p.is_symlink() and 0<p.stat().st_size<=1024*1024 for p in (mp,sp)),"pack scope")
    m=delivery.decode(mp.read_bytes());s=delivery.decode(sp.read_bytes())
    require(set(m)=={"format_version","source","scope","summary","shards"} and m["format_version"]==1
            and m["source"]==meta and m["scope"]==SCOPE and set(m["shards"])=={"notices"}
            and m["shards"]["notices"]=={"bytes":sp.stat().st_size,"sha256":sha(sp),"rows":len(s["rows"])}
            and set(s)=={"format_version","source_sha256","rows"} and s["format_version"]==1
            and s["source_sha256"]==meta["source_sha256"],"manifest/shard contract")
    summary=validate(s["rows"],lookup,expected,source_summary)
    require(summary==m["summary"],"manifest summary")
    return {"status":"PASS","manifest_sha256":sha(mp),"source_sha256":meta["source_sha256"],
            "source_rows":len(s["rows"]),"shards":1,"summary":summary,
            "publisher_downloads":0,"azure_writes":0,"public_app_deployed":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path)
    p.add_argument("--receipt",type=Path);args=p.parse_args();stage="preflight"
    try:
        pin=qual.pinned();expected=proof();meta=source_meta(pin)
        if args.verify:
            require(args.receipt is None,"verify only")
            stage="independent_candidate_recheck"
            result=verify_pack(args.verify,meta,qual.RegistryLookup(),expected,pin["summary"])
            print("CMS_PUBLIC_NOTICE_CANDIDATE_RECHECK",json.dumps(result,sort_keys=True),flush=True);return
        require(args.receipt is not None and not args.receipt.exists() and not args.build.exists()
                and not args.build.resolve().is_relative_to(ROOT) and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated outputs")
        a.run_key(os.environ);os.umask(0o077);source=archive.storage.SourceAzure(os.environ)
        try:
            national=archive.storage.national_manifest(source)
            with tempfile.TemporaryDirectory(prefix="fs181-native-") as td:
                root=Path(td);stage="private_notice_restore"
                require(archive.independent(source,national,root,archive.proof())==pin,"exact source receipt")
                rows,summary=archive.read(root/"restored.sqlite3",archive.proof())
                require(summary==pin["summary"],"source summary parity")
                stage="verified_delivery_restore";d=qual.pinned_delivery()
                store=delivery.RegulatoryAzure(os.environ)
                try:
                    restored=root/"delivery"
                    require(delivery.restore(store,d["release"],restored)==d["independent_restore"],"exact delivery receipt")
                finally:store.close()
                stage="strict_linkage_replay";lookup=qual.RegistryLookup(pack=restored/"web/cms-certification")
                pairs,actual=qual.analyze(rows,lookup,382)
                require(archive.digest(pairs)==expected["candidate_rows_sha256"]
                        and all(actual[k]==expected[k] for k in actual),"actual linkage proof parity")
                stage="allowlisted_public_candidate";public=project(rows,pairs)
                summary=validate(public,lookup,expected,pin["summary"])
                write_pack(args.build,meta,public,summary)
                result=verify_pack(args.build,meta,lookup,expected,pin["summary"])
                archive.ext.unchanged(source,national)
        finally:source.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("CMS_PUBLIC_NOTICE_CANDIDATE_BUILD",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,f"CMS public notice candidate stopped at {stage}; no private values emitted.\n")

if __name__=="__main__":main()
