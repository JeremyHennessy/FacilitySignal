"""Nonpublishing regression: campus identity, proof role and historical edition must stay distinct."""
import argparse
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlparse

FIXTURE=Path(__file__).with_name("va_pittsburgh_campus_reconciliation_20261215.json")


def classify(event, known_campuses):
    """Conservative display preflight. An office field never supplies site evidence."""
    kind=event["kind"]
    verified=event.get("verified_campus")
    if verified is not None and (verified not in known_campuses or
                                 event.get("worksite_proof")!="explicit_primary_project"):
        return "HOLD_WORKSITE_ORIGINAL", None
    if kind=="permit_application":
        return "PERMIT_NOT_AWARD_OR_COOLING_TOWER",verified
    if kind=="funding_announcement":
        return "FUNDING_NOT_AWARD",verified
    if kind!="award_notice":
        return "HOLD_UNSUPPORTED_EVENT_TYPE",None
    try:
        awarded=date.fromisoformat(event["date_awarded"])
        published=date.fromisoformat(event["date_published"])
        if (awarded.isoformat()!=event["date_awarded"] or
            published.isoformat()!=event["date_published"] or published<awarded):
            raise ValueError()
    except (KeyError,TypeError,ValueError):
        return "HOLD_AWARD_DATE",None
    if event["project_class"]=="electronic_health_records":
        return "NON_WATER_AWARD",verified
    return ("AWARD_SEPARATE_EDITION",verified) if verified else ("HOLD_WORKSITE_ORIGINAL",None)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--public-root",type=Path,required=True,help="Read-only restored exact approved runtime")
    args=ap.parse_args()
    f=json.loads(FIXTURE.read_bytes())
    assert f["status"]=="RESEARCH_ONLY_NOT_ADMITTED"
    for k,url in f["sources"].items():
        p=urlparse(url)
        assert p.scheme=="https" and p.hostname in {"www.va.gov","sam.gov","govtribe.com"},k
    paths=f["published_aggregate"]
    raw=(args.public_root/paths["asset"]).read_bytes()
    assert sha256(raw).hexdigest()==paths["sha256"]
    aggregate=json.loads(raw)
    assert aggregate["water"]["quarter"]==paths["water_quarter"]
    assert aggregate["markets"]["va"]["regions"]["PA"]==paths["pa_va_all_industries"]
    assert aggregate["markets"]["va"]["sectors"]["236220"]["regions"]["PA"]==paths["pa_va_236220"]
    assert "236220" in aggregate["industries"] and "238220" in aggregate["industries"]
    campuses={e["campus"]:e for e in f["campuses"]}
    ids={e["federal_pwsid"] for e in f["campuses"]}
    assert len(ids)==len(campuses)==2
    assert len({e["direct_supplier"] for e in f["campuses"]})==2
    for e in f["campuses"]:
        assert e["federal_pwsid"]=="PA"+e["state_pwsid"] and e["observed_in"]=="water"
        assert e["federal_pwsid"].encode() not in raw and e["state_pwsid"].encode() not in raw
    for e in f["fixtures"]:
        status,site=classify(e,campuses)
        assert status==e["expected"],e["id"]
        assert e["water_service_contract"] is False
        if e["kind"]=="award_notice":
            assert e["id"].encode() not in raw
            assert e["date_awarded"][:7]!=paths["market_award_period"]
    chiller, ehr, tank, funding=f["fixtures"]
    assert chiller["source_naics"]=="236220" and chiller["project_class"]=="chiller_capacity_and_controls"
    assert ehr["source_naics"] is None and  classify(ehr,campuses)[1]=="heinz"
    assert classify(tank,campuses)[1]=="heinz" and classify(funding,campuses)[1]=="university_drive"
    bad=deepcopy(chiller);bad.update(verified_campus="heinz",worksite_proof="contracting_office_address")
    assert classify(bad,campuses)==("HOLD_WORKSITE_ORIGINAL",None)
    good=deepcopy(chiller);good.update(verified_campus="university_drive",worksite_proof="explicit_primary_project")
    assert classify(good,campuses)==("AWARD_SEPARATE_EDITION","university_drive")
    bad_date=deepcopy(good);bad_date["date_published"]="2026-10-30"
    assert classify(bad_date,campuses)==("HOLD_AWARD_DATE",None)
    bad_date["date_awarded"]="2026-02-30"
    assert classify(bad_date,campuses)==("HOLD_AWARD_DATE",None)
    print("PITTSBURGH_CAMPUS_PREFLIGHT_PASS: two public PWS identities; four evidence types; false office, edition and date joins refused. No public source admitted.")


if __name__=="__main__":
    main()
