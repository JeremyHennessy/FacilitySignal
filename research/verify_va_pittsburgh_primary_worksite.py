"""Offline qualification of primary-campus attribution; never admits a public source."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

here = Path(__file__).parent
x = json.loads((here / "va_pittsburgh_primary_worksite_20261215.json").read_bytes())
old = json.loads((here / x["supersedes"]).read_bytes())

def bind_campus(award, proof, sources, campuses):
    """Campus only, joined by TWO exact keys, never by street or city."""
    if (proof.get("source_event") != "original_presolicitation"
            or proof.get("support_level") != "campus_only"
            or proof.get("primary_source") != "worksite_notice"
            or urlparse(sources.get(proof["primary_source"], "")).hostname != "sam.gov"
            or proof.get("verified_building") is not None
            or tuple(proof.get("join_keys", ())) != ("notice_id", "project_id")
            or proof.get("verified_campus") not in campuses
            or any(not award.get(key) or award[key] != proof.get(key)
                   for key in ("notice_id", "project_id"))
            or not proof.get("published_place_of_performance")):
        return None
    return proof["verified_campus"]

assert x["status"] == old["status"] == "RESEARCH_ONLY_NOT_ADMITTED"
proof, award = x["worksite_proof"], x["fixtures"][0]
sites = {z["campus"]: z for z in x["campuses"]}
assert x["campuses"] == old["campuses"]
assert x["fixtures"][1:] == old["fixtures"][1:]
assert award["verified_campus"] == bind_campus(award, proof, x["sources"], sites) == "university_drive"
assert award["award_notice_worksite_status"] == "not reported"
assert proof["reported_zip"] == "15240" and award["contracting_office_city_state_zip"].endswith("15215")
assert award["water_service_contract"] is False
assert award["award_reported_total_usd"] == 26009451 and award["reported_amount_type"] == "base_and_all_options"
assert x["worksite_original_check"]["status"] == old["worksite_original_check"]["status"]
for key, value in [("notice_id", "OTHER"), ("project_id", "OTHER"),
                   ("verified_campus", "fuzzy_match"), ("primary_source", "award"),
                   ("source_event", "contracting_office"), ("verified_building", "8"),
                   ("published_place_of_performance", "")]:
    bad = {**proof, key: value}
    assert bind_campus(award, bad, x["sources"], sites) is None, key
bad_source = {**x["sources"], "worksite_notice": "https://secondary.example/record"}
assert bind_campus(award, proof, bad_source, sites) is None
paths = x["published_aggregate"]
raw = Path(sys.argv[1]).read_bytes()
assert sha256(raw).hexdigest() == paths["sha256"]
assert json.loads(raw)["markets"]["va"]["regions"]["PA"] == paths["pa_va_all_industries"]
assert all(r["id"].encode() not in raw for r in x["fixtures"])
assert all(c["federal_pwsid"].encode() not in raw for c in sites.values())
assert x["published_aggregate"] == old["published_aggregate"]
assert award["date_awarded"][:7] != paths["market_award_period"]
print("PASS: primary dual-key campus join, 8 negative controls, frozen aggregate unchanged; no public admission.")
