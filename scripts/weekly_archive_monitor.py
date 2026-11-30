"""Check publisher metadata and exact pinned source receipts. Review changed
sources rather than assuming new projections have passed qualification."""
import json,urllib.request
from pathlib import Path
from urllib.parse import urlsplit
from build_combined import require
from scripts import azure_source_archive as src
from scripts.azure_verified_extension import read_small
from scripts.audit_azure_archive_inventory import source_matches,LEDGER
from scripts import archive_environment_state as state, archive_hcris_form_indexes as forms
from probe_ownership import select
import collect_registry as registry
import collect_cms as cms

def head_metadata(url):
    p=urlsplit(url)
    require(p.scheme=="https" and p.hostname in {"www.cms.gov","downloads.cms.gov","echo.epa.gov"},"monitor source host")
    req=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"FacilitySignal metadata monitor"})
    with urllib.request.urlopen(req,timeout=45) as r:
        require(urlsplit(r.geturl()).hostname==p.hostname,"monitor redirect host")
        return {"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified"),"bytes":int(r.headers["Content-Length"]) if r.headers.get("Content-Length") else None}

def compare_metadata(old,new,fields):
    comparable=[k for k in fields if old.get(k) is not None and new.get(k) is not None]
    if not comparable:return "metadata_review"
    if any(old[k]!=new[k] for k in comparable):return "new_version_review"
    return "metadata_unchanged" if len(comparable)==len([k for k in fields if old.get(k) is not None]) else "metadata_review"

def metadata_change_evidence(old,new,fields):
    """Classify transport-header differences without claiming content changes.

    Do not expose arbitrary upstream header strings in public CI receipts.
    Equal metadata is not a content hash; absent headers are not changes.
    """
    comparable=[k for k in fields if old.get(k) is not None and new.get(k) is not None]
    return {"state":compare_metadata(old,new,fields),
            "changed_fields":[k for k in comparable if old[k]!=new[k]],
            "equal_fields":[k for k in comparable if old[k]==new[k]],
            "missing_current_fields":[k for k in fields if old.get(k) is not None and new.get(k) is None],
            "newly_available_fields":[k for k in fields if old.get(k) is None and new.get(k) is not None],
            "unavailable_in_both":[k for k in fields if old.get(k) is None and new.get(k) is None],
            "byte_identity_verified":False,
            "scope":"HTTP metadata only; candidate content and reuse not qualified."}

def nursing_ownership_metadata(rec):
    """Monitor the full CMS publisher population, not the retained subset."""
    old=rec["publisher"]
    prior_count=rec["summary"]["input_rows"]
    require(old["id"]=="y2hd-n93e" and type(prior_count) is int and prior_count>0,
            "nursing ownership archive identity")
    fields=("id","released","modified","url")
    require(all(old.get(k) for k in fields),"incomplete archived ownership metadata")
    new=cms.metadata(old["id"])
    require(new.get("id")==old["id"],"ownership publisher identity changed")
    count=cms.count(old["id"])
    require(type(count) is int and count>0,"ownership publisher count")
    outcome=compare_metadata(old,new,fields)
    if prior_count!=count:outcome="new_version_review"
    return {"state":outcome,"api_count":count,"publisher_release":new.get("released"),
            "publisher_modified":new.get("modified"),"retained_organization_rows":rec["summary"]["stored_organization_rows"],
            "scope":"Metadata and full source count only; no bytes, row retention, ownership inference or reuse approval."}

def monitor(store,national,*,cms_denial=None):
    ledger=json.loads(LEDGER.read_text());results={};catalog=None
    pins=[p for p in ledger["receipts"] if p["key"] not in {"nppes-monthly","nppes-weekly","pecos-nppes-identity-candidates"} and p["kind"]!="supplemental_numeric"]
    require(len(pins)<=100,"archive monitoring bound")
    for pin in pins:
        key=pin["key"];ident=key+":"+pin["source_sha256"][:12]
        try:
            rec,_,_=read_small(store,src.prefix_for(key,pin["source_sha256"])+"/complete.json")
            source_matches(rec,pin,national);old=rec["publisher"]
            if old.get("title") and old.get("api") and old.get("period"):
                if catalog is None:catalog=registry.get_json(registry.CATALOG)
                new=select(catalog,old["title"]);n=registry.expected_rows(new)
                outcome=compare_metadata(old,new,("period","api","modified","distributions"))
                expected=rec["summary"].get("input_rows")
                if expected is not None and expected!=n:outcome="new_version_review"
                results[ident]={"state":outcome,"api_count":n,"publisher_period":new["period"]}
            elif key=="cms-nursing-ownership-organizations":
                if cms_denial:
                    results[ident]={"state":"deferred_after_publisher_denial","denial_source":cms_denial}
                else:
                    results[ident]=nursing_ownership_metadata(rec)
            elif key=="irs-eo-bmf-healthcare-organizations":
                from scripts.archive_irs_bmf import discover
                new=discover()
                results[ident]={"state":compare_metadata(old["release"],new,("posting_date","record_count","region_urls")),
                                "publisher_posting_date":new["posting_date"],"publisher_record_count":new["record_count"],
                                "scope":"Publisher posting metadata only; not a new acquisition or checksum comparison."}
            elif key=="ppef-type2-enrollment":
                from scripts.archive_ppef_enrollment import discover
                results[ident]={"state":compare_metadata(old,discover(),("catalog_version","modified","main_file","url","resource_name"))}
            elif key=="osha-enforcement-healthcare-aggregate":
                from scripts.archive_osha_enforcement_coverage import head,URLS
                details={k:metadata_change_evidence(old["sources"][k],head(k),("etag","last_modified","bytes")) for k in URLS}
                checks={k:v["state"] for k,v in details.items()}
                results[ident]={"state":"new_version_review" if "new_version_review" in checks.values() else "metadata_unchanged" if set(checks.values())=={"metadata_unchanged"} else "metadata_review","components":checks,"component_metadata_evidence":details}
            elif key in {"mn-boiler-aggregate","mn-elevator-aggregate"}:
                from scripts.archive_state_equipment_directory import head
                results[ident]=metadata_change_evidence(old,head(old["url"]),("etag","last_modified","bytes"))
            elif key=="il-idph-hospital-directory":
                from scripts.archive_state_equipment_directory import il_metadata,il_rows
                new=il_metadata();_,digest=il_rows(new)
                results[ident]={"state":"metadata_unchanged" if digest==old["sha256"] and new["count"]==old["count"] and new["fields"]==old["fields"] else "new_version_review","publisher_count":new["count"]}
            elif key=="wa-xray-aggregate":
                new=state.wa_metadata();results[ident]={"state":compare_metadata(old,new,("rows_updated_at","view_last_modified","count","fields")),"publisher_count":new["count"]}
            elif key.startswith("il-reportcard-"):
                _,hashes=state.il_records(key.removeprefix("il-reportcard-"))
                results[ident]={"state":"metadata_unchanged" if hashes==old["page_sha256"] else "new_version_review","pages_checked":len(hashes)}
            elif key.startswith("hcris-") or key in {"epa-sdwa-aggregate","epa-frs-healthcare-aggregate","epa-rcra-healthcare-aggregate","epa-npdes-part1-healthcare-aggregate"}:
                if key.endswith("-index"):
                    targets=[k for k,v in forms.TARGETS.items() if "hcris-"+v[0]==key]
                    require(len(targets)==1,"monitor form identity")
                    if forms.discover(targets[0])["url"]!=old["url"]:
                        results[ident]={"state":"new_version_review","reason":"publisher_link_changed"};continue
                new=head_metadata(old["url"])
                results[ident]={"state":compare_metadata(old,new,("etag","last_modified","bytes"))}
            else:
                results[ident]={"state":"metadata_review","reason":"no_qualified_adapter_for_monitor"}
        except Exception as e:results[ident]={"state":"failed",**cms.failure_evidence(e)}
    return results
