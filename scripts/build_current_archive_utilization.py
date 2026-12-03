"""Reconcile current source-edition utilization against the actual metadata audit.

Preserve historical family dispositions; never equate an archive, prior family
route or current delivery with exact live application acceptance.
The 77 current CMS catalog source fields are mapped using exact archive schemas.
Older per-field semantics remain unresolved unless independently evidenced.
"""
import argparse
from collections import Counter
import hashlib
from pathlib import Path
from urllib.parse import urlencode

import azure_national_archive as a
from build_combined import require
from scripts import audit_current_azure_prefix as audit
from scripts import archive_cms_hospital_reference_hcahps as h

ROOT=audit.ROOT
RESEARCH=ROOT/"research"
AUDIT=RESEARCH/"current_azure_prefix_audit_receipt_20261203.json"
OLD=RESEARCH/"product_data_utilization_20261201.json"
# Exact seven receipts added to the historical ledger after the prior utilization snapshot.
ADDITIONS={
    "epa-nei-2023-native-healthcare":("epa-programs-emissions",None,"Private native emission observations; source-specific reporting and publication qualification remain open."),
    "cms-hpt-enforcement-july-2026":("regulatory-native","hpt-enforcement","Published price-transparency action observations; no current compliance inference."),
    "cms-hpt-cmp-notice-index":("regulatory-native","cmp-notice","Notice index only; monetary penalty or full notice content is not inferred."),
    "cms-public-certification-notices":("regulatory-native","public-notices","Source-native certification notices; preserve program identity and event scope."),
    "cms-qcor-opo-2567":("regulatory-native","opo-regulatory","Separate OPO source identity and historical survey/tag grain."),
    "wa-dshs-nursing-institutional-identity":("state-license-equipment-planning",None,"Private qualified institutional identity evidence; no unqualified property or ownership link."),
    "cms-qcor-cah-structured-fields":("regulatory-native","cah-regulatory","Historical structured CAH observations; no duplicate-event count or current compliance inference."),
}

def catalog_route(d):
    if d["id"]=="xubh-q36u":return "#hospital-quality"
    k=d["archive_evidence"]["scope"]
    view=("hospital-final-catalog" if k.startswith("remaining-") or k=="catalog-data-updates" else
          "hospital-catalog-quality" if k.startswith("catalog-") else
          "hospital-additional-quality" if k.startswith(("pch-","supplemental-")) else
          "hospital-payment" if k.startswith("payment-") else
          "hospital-outpatient-experience" if k.startswith("oas-") else
          "hospital-patient-experience" if k in ("hospital","state","national","dates","footnote") else
          "hospital-clinical" if k in h.CLINICAL_SPECS else None)
    require(view is not None,"unmapped current catalog scope")
    return "#"+view+"?"+urlencode({"kind":k})

def catalog_fields(catalog,d):
    if d["id"]=="xubh-q36u":
        rows=[{"ordinal":f["ordinal"],"field":f["field"],"unit":f["unit"],"grain":f["grain"],
               "measurement_period":f["measurement_period"],"definition_basis":f["meaning"],"missingness":"original source literal and recorded missingness preserved"}
              for f in catalog["hospital_general_fields"]]
    else:
        rows=[{k:f[k] for k in ("ordinal","field","unit","grain","measurement_period","definition_basis","missingness")} for f in h.inventory(d["archive_evidence"]["scope"])]
    require(len(rows)==d["source_columns"] and [f["ordinal"] for f in rows]==list(range(1,len(rows)+1)),"current original field count and order")
    for f in rows:
        name=f["field"]
        f["archive_representation"]="restricted_presence_only" if name=="Telephone Number" else "exact_source_literal"
        hold=None
        if name=="Telephone Number":hold="Institutional telephone presence-only restriction; literal not retained or delivered."
        elif d["id"]=="4jcv-atw7" and name=="NPI":hold="Private ASC NPI; organizational and site identity not qualified."
        elif d["id"]=="bzsr-4my4" and name=="Data Last Updated Details":hold="Narrative field remains entirely withheld."
        f["delivery_disposition"]="WITHHELD" if hold else "QUALIFIED_DELIVERED_LITERAL"
        f["restriction"]=hold
        if d["id"]=="bzsr-4my4" and f["ordinal"] in (1,2):
            f["delivery_disposition"]="QUALIFIED_CELLS_ONLY"
            f["guard_withheld_cells"]=18 if f["ordinal"]==1 else 72
            f["restriction"]="Unchanged metadata guard; withheld is distinct from publisher blank."
        f["native_acceptance"]="WITHHELD" if hold else "SCOPED_SOURCE_LIVE_ACCEPTANCE" if d["live_acceptance_verified"] is True else "DELIVERY_VERIFIED_NATIVE_PENDING"
    require(sum(f["archive_representation"]=="exact_source_literal" for f in rows)==d["retained_exact_literal_fields"],"archive field disposition reconciliation")
    return rows

def build(ledger,catalog,old,pin):
    expected=audit.expected_sources(ledger,catalog)
    require(pin["status"]=="PASS" and pin["artifact_byte_hash_independently_verified"] is True and pin["stable_double_listing"] is True
            and pin["expected_known_source_editions"]==pin["complete_known_source_editions"]==len(expected)
            and pin["missing_known_source_editions"]==pin["complete_unmapped_source_editions"]==pin["incomplete_known_source_editions"]==0
            and hashlib.sha256(a.encode(sorted([k,v] for k,v in expected))).hexdigest()==pin["source_edition_identity_sha256"],
            "exact audited source edition population")
    prior={(f["key"],r["source_sha256"]):f["family"] for f in old["archive_receipt_families"] for r in f["releases"]}
    families={f["id"]:f for f in old["families"]}
    original={(x["key"],x["source_sha256"]):x for x in ledger["receipts"]}
    require(set(prior)<=set(original) and {k[0] for k in set(original)-set(prior)}==set(ADDITIONS),"historical utilization coverage drift")
    dataset_by_identity={}
    for d in catalog["datasets"]:
        if d["id"]=="xubh-q36u":
            p=catalog["hospital_general_archive"];identity=(p["key"],p["source_sha256"])
        else:
            e=d["archive_evidence"];identity=(h.scope(e["scope"])[0],e["source_sha256"])
        require(identity not in dataset_by_identity and identity in expected,"catalog identity uniqueness")
        dataset_by_identity[identity]=d
    leie=catalog["leie_archive"];leie_identity=(leie["key"],leie["source_sha256"])
    require(set(expected)==set(original)|set(dataset_by_identity)|{leie_identity},"all audited source dispositions")
    records=[]
    for identity,info in sorted(expected.items()):
        key,digest=identity;p=info["pins"];base={"source_key":key,"source_sha256":digest,"metadata_state":"COMPLETE_RECEIPT_METADATA_MATCH",
              "metadata_audit_run":pin["workflow_run"],"repository_evidence":info["origins"],"observations":p["observations"]}
        if "files" in p:base["pinned_archive_files"]=p["files"]
        if identity in dataset_by_identity:
            d=dataset_by_identity[identity];fields=catalog_fields(catalog,d)
            live=d["live_acceptance_verified"] is True
            base.update(family="current-cms-hospital-catalog",publisher="CMS",dataset_id=d["id"],title=d["title"],edition=d["released"],
                original_source_columns=d["source_columns"],retained_exact_literal_fields=d["retained_exact_literal_fields"],
                delivery_verified=True,delivery_manifest_sha256=(d.get("delivery_evidence") or {}).get("manifest_sha256"),
                native_status="SCOPED_NATIVE_LIVE_LEGACY_MIRROR" if live else "DELIVERY_VERIFIED_NATIVE_PENDING",
                native_route=catalog_route(d),route_status="LIVE_ACCEPTED" if live else "CANDIDATE_PENDING",
                association_states=(d.get("archive_evidence") or {}).get("association_states"),
                associated_source_rows=d.get("associated_source_rows"),unmatched_source_rows=d.get("unmatched_associations"),
                search_verified=d["search_verified"],export_verified=d["export_verified"],historical_editions=d["historical_editions"],
                independent_live_evidence=d.get("delivery_evidence") if live else None,
                field_inventory=fields,field_semantics_status="Bounded source-column semantics; detailed measure-specific dictionary interpretation not implied.",
                next_action="Historical editions and detailed measure definitions; preserve scoped live acceptance." if live else "Complete native candidate, search/export and actual ordinary/UTM seven-width live gate.")
        elif identity in original:
            p=original[identity]
            if identity in prior:
                family=prior[identity]
                if family=="evidence_bundle_not_publisher":
                    require(p["kind"]=="evidence_bundle","repository evidence grain")
                    base.update(family=family,native_status="REPOSITORY_EVIDENCE_NOT_PUBLISHER_SOURCE",scope="Retained repository data evidence snapshot; not a new source population or publication clearance.")
                else:
                    f=families[family]
                    base.update(family=family,native_status="PRIOR_FAMILY_EVIDENCE_ONLY",prior_routes=f["routes"],
                                prior_family_stages=f["stages"],scope=f["scope"])
            else:
                family,route,scope=ADDITIONS[key]
                base.update(family=family,native_status="ROUTE_PRESENT_EXACT_EDITION_UTILIZATION_RECONCILIATION_PENDING" if route else "PRIVATE_QUALIFICATION_RECONCILIATION_PENDING",
                            native_route="#"+route if route else None,scope=scope)
            base.update(archive_kind=p["kind"],screened_observations=p.get("screened_observations"),archive_run=p["run"],
                        field_inventory_status="Exact field/use/current production reconciliation pending; prior family mapping does not establish every field or release as publicly usable.",
                        next_action="Restore retained archive where needed; reconcile exact field definitions, source associations, restrictions and native workflows before new publication.")
        else:
            base.update(family="oig-institutional-exclusions",publisher="HHS OIG",native_status="PRIVATE_QUALIFICATION_RECONCILIATION_PENDING",
                        scope="Qualified institutional projection; no individual exclusion record disclosure or confirmed provider/property linkage.",
                        field_inventory_status="Full field qualification and native source-specific workflow pending.",next_action="Reconcile permitted institutional source fields and association boundary; no current facility exclusion inference.")
        records.append(base)
    cms=[r for r in records if r["family"]=="current-cms-hospital-catalog"]
    counts=Counter(r["native_status"] for r in records)
    fields=[f for r in cms for f in r["field_inventory"]]
    require(len(records)==len(expected) and len(cms)==77 and len(fields)==sum(d["source_columns"] for d in catalog["datasets"]),"complete source/field mapping")
    return {"format_version":1,"scope":"Exact current audited source-edition utilization matrix; family-level historical routing and current catalog field dispositions only. No new publication or completed wider mandate assertion.",
            "metadata_audit_receipt":str(AUDIT.relative_to(ROOT)),"metadata_audit_run":pin["workflow_run"],
            "prior_utilization":str(OLD.relative_to(ROOT)),"source_edition_count":len(records),"historical_base_layers":pin["historical_base_layers"],
            "unclassified_object_count":pin["unclassified_objects"],"source_edition_status_counts":dict(counts),
            "current_cms_catalog":{"datasets":len(cms),"original_field_count":len(fields),"archive_field_dispositions":dict(Counter(f["archive_representation"] for f in fields)),
                                   "delivery_field_dispositions":dict(Counter(f["delivery_disposition"] for f in fields)),
                                   "guard_withheld_metadata_cells":sum(f.get("guard_withheld_cells",0) for f in fields),
                                   "native_field_dispositions":dict(Counter(f["native_acceptance"] for f in fields))},
            "sources":records}

def main():
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("--output",type=Path,required=True);args=cli.parse_args()
    require(not args.output.exists(),"fresh matrix output")
    result=build(audit.load(audit.LEDGER),audit.load(audit.CATALOG),audit.load(OLD),audit.load(AUDIT))
    with args.output.open("xb") as f:f.write(a.encode(result))
    print("FACILITYSIGNAL_CURRENT_ARCHIVE_UTILIZATION", {k:v for k,v in result.items() if k!="sources"})

if __name__=="__main__":main()
