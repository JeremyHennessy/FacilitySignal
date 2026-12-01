"""Authorized local NC source-native FID research; no CMS or property joins.

Restore three pinned editions independently. Group only identical qualified
six-digit literals, retain source grain, and never promote private records.
CI reports aggregate completeness and checksum evidence only.
"""
import argparse
import json
import os
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import azure_national_archive as archive
from build_combined import require, readonly
from scripts import audit_azure_archive_inventory as inv, azure_verified_extension as ext
from scripts import qualify_nc_planning_overlap as overlap
from scripts import archive_nc_con_decisions as decisions
from scripts import archive_nc_con_no_review_exemptions as responses
from scripts import archive_nc_recommended_needs as planning

ROOT = Path(__file__).resolve().parents[1]
ORDER = (planning.KEY, decisions.KEY, responses.KEY)
SCOPES = {
    planning.KEY: "2027 draft facility-grain recommended dialysis station quantities; not approved, procured or installed capacity. Area recommendations excluded.",
    decisions.KEY: "January–October 2026 CON decision source observations; no inferred equivalence to recommendations, final project status or installed assets.",
    responses.KEY: "January–October 2026 no-review/exemption response observations; reported request and response, not a finding of current compliance.",
}
DECISION_FIELDS = ("source_ordinal","decision_month","project_id","county","reported_facility_type","application_review_date","decision_date","reported_decision")
RESPONSE_FIELDS = ("source_ordinal","response_month","record_num","county_state","received_date","response_date","reported_request","reported_approved")
PLANNING_FIELDS = ("page","table_row","county_literal","need_literal","unit")


def indexed_history(db, table, fields):
    require(table in ("decisions", "responses") and fields in (DECISION_FIELDS, RESPONSE_FIELDS), "NC FID dossier contract")
    rows = db.execute("SELECT fid,fid_state,"+",".join(fields)+" FROM "+table+" ORDER BY source_ordinal").fetchall()
    overlap.index([(row[2],row[0],row[1]) for row in rows])
    grouped = defaultdict(list)
    for fid,state,*values in rows:
        if state != "single_six_digit_fid":
            continue
        entry = dict(zip(fields, values))
        entry["description_topic_mentions"] = [r[0] for r in db.execute(
            "SELECT topic FROM description_mentions WHERE source_ordinal=? ORDER BY topic",(entry["source_ordinal"],))]
        grouped[fid].append(entry)
    return dict(grouped), [(r[2],r[0],r[1]) for r in rows]


def indexed_planning(db):
    rows = db.execute("SELECT fid_literal,"+",".join(PLANNING_FIELDS)+" FROM facility_recommendations ORDER BY page,table_row").fetchall()
    grouped = defaultdict(list)
    for fid,*values in rows:
        require(isinstance(fid,str) and overlap.FID.fullmatch(fid) and fid not in grouped,"NC FID dossier planning key")
        grouped[fid].append(dict(zip(PLANNING_FIELDS,values)))
    return dict(grouped), [(r[0],r[4]) for r in rows]


def profile(fid, groups, parents):
    require(isinstance(fid,str) and overlap.FID.fullmatch(fid),"NC FID dossier six-digit literal required")
    require(set(groups)==set(parents)==set(ORDER),"NC FID dossier exact source scope")
    return {
        "fid_literal":fid,
        "identity_status":"same_qualified_state_fid_literal_only",
        "sources":[{"archive_key":key,"source_evidence":parents[key],
                    "status":"observed" if fid in groups[key] else "not_observed_in_selected_edition",
                    "scope":SCOPES[key],"observations":groups[key].get(fid,[])} for key in ORDER],
        "project_equivalence":"not_established",
        "cms_provider_identity":"not_established",
        "property_identity":"not_established",
        "installed_capacity":"not_established",
        "current_compliance":"not_established",
        "procurement_intent":"not_established",
        "public_promotion":False,
    }


def qualify(store,root):
    ledger=json.loads(inv.LEDGER.read_text())
    inv.totals(ledger)
    national=ext.national_manifest(store)
    restored={key:overlap.restore(store,national,ledger,root/key,key) for key in ORDER}
    parents={key:{"source_sha256":overlap.PINS[key][0],"completion_receipt_sha256":item[2][1],
                  "publisher_url":item[1]["publisher"]["url"],"checksum_files":len(item[1]["files"])}
             for key,item in restored.items()}
    pp,prec,_=restored[planning.KEY];dp,drec,_=restored[decisions.KEY];rp,rrec,_=restored[responses.KEY]
    areas,facilities=planning.restore_projection(pp,prec["summary"])
    dn,_=decisions.recover(dp,drec["summary"]);rn,_=responses.recover(rp,rrec["summary"])
    require((areas,facilities,dn,rn)==(34,62,121,246),"NC FID dossier source parity")
    with closing(readonly(pp)) as db:p,pr=indexed_planning(db)
    with closing(readonly(dp)) as db:d,dr=indexed_history(db,"decisions",DECISION_FIELDS)
    with closing(readonly(rp)) as db:r,rr=indexed_history(db,"responses",RESPONSE_FIELDS)
    groups=dict(zip(ORDER,(p,d,r)))
    comparison=overlap.compare(pr,dr,rr)
    fids=set().union(*(g.keys() for g in groups.values()))
    counts=Counter();coverage=Counter()
    for fid in sorted(fids):
        item=profile(fid,groups,parents)
        observed=0
        for source in item["sources"]:
            n=len(source["observations"])
            require(bool(n)==(source["status"]=="observed"),"NC FID dossier missingness")
            counts[source["archive_key"]]+=n
            observed+=bool(n)
        coverage[observed]+=1
        require(item["public_promotion"] is False and item["property_identity"]=="not_established",
                "NC FID dossier scope")
    for key,group in groups.items():
        require(counts[key]==sum(map(len,group.values())),"NC FID dossier grouped parity")
    require(counts[planning.KEY]==facilities and counts[decisions.KEY]==dn-sum(comparison["decision_fid_states_unqualified"].values())
            and counts[responses.KEY]==rn-sum(comparison["response_fid_states_unqualified"].values()),"NC FID dossier row coverage")
    require(sum(coverage.values())==len(fids),"NC FID dossier union parity")
    for _,_,(name,digest,head) in restored.values():
        require(ext.read_small(store,name,digest)[2]==head,"NC FID dossier parent changed")
    ext.unchanged(store,national)
    result={"status":"PASS","distinct_observed_fid_literals":len(fids),
            "profiles_checked":len(fids),"source_observations_by_archive":dict(counts),
            "source_coverage_histogram":dict(coverage),"excluded_area_recommendations":areas,
            "excluded_unqualified_decision_fids":comparison["decision_fid_states_unqualified"],
            "excluded_unqualified_response_fids":comparison["response_fid_states_unqualified"],
            "planning_fid_partition":comparison["planning_fid_partition"],
            "parents":parents,"checksum_files":sum(x["checksum_files"] for x in parents.values()),
            "confirmed_projects":0,"confirmed_cms_provider_links":0,"confirmed_properties":0,
            "publisher_downloads":0,"azure_writes":0,"private_profiles_retained_in_ci":0,
            "public_promotion":False,"national_pointer_unchanged":True}
    return result,groups,parents


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--fid",help="Exact six-digit state FID literal; local output only")
    args=p.parse_args()
    require(not args.receipt.exists() and not args.receipt.is_symlink(),"NC FID dossier output exists")
    if args.fid is not None:
        require(overlap.FID.fullmatch(args.fid) is not None,"NC FID dossier six-digit literal required")
        require(os.environ.get("GITHUB_ACTIONS")!="true" and not args.receipt.resolve().is_relative_to(ROOT),
                "NC FID dossier private output must be local and outside repository")
    archive.run_key(os.environ)
    os.umask(0o077)
    store=inv.ReadOnlyAzure(os.environ)
    try:
        with tempfile.TemporaryDirectory(prefix="facilitysignal-nc-fid-") as d:
            result,groups,parents=qualify(store,Path(d))
            output=profile(args.fid,groups,parents) if args.fid is not None else result
            with args.receipt.open("xb") as f:f.write(archive.encode(output))
        print("FACILITYSIGNAL_NC_FID_DOSSIER_WRITTEN" if args.fid is not None else
              "FACILITYSIGNAL_NC_FID_DOSSIERS_VERIFIED "+json.dumps(result,sort_keys=True),flush=True)
    except Exception as exc:
        print("FACILITYSIGNAL_NC_FID_DOSSIER_FAILED",type(exc).__name__,
              str(exc) if type(exc) is ValueError and str(exc).startswith("NC FID dossier ") else "",flush=True)
        raise SystemExit(1) from None
    finally:store.close()


if __name__=="__main__":main()
