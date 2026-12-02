"""Current DSHS nursing GIS native identifier grain, aggregate only.
Uses the publisher's downloadable GIS layer, not restricted inspection search.
No raw response, record identifiers, staff/contact fields or geometry retained.
"""
import collections
import json
import re
import urllib.error
from scripts.probe_wa_dshs_nursing_gis import (
    retrieve, edition, checked_count, CURRENT, ITEM, ContractError,
)

IDS = ("nf_license_num", "nf_fed_provider_num")
MAX_CURRENT = 500

def summarize(value, field, expected):
    if field not in IDS:
        raise ContractError("identifier_field")
    rows = value.get("features")
    if not isinstance(rows, list) or value.get("exceededTransferLimit") or len(rows) > MAX_CURRENT:
        raise ContractError("identifier_scope")
    seen = set()
    counts = collections.Counter()
    for row in rows:
        if not isinstance(row, dict) or set(row) != {"attributes"}:
            raise ContractError("identifier_shape")
        a = row["attributes"]
        if not isinstance(a, dict) or set(a) != {field, "n"}:
            raise ContractError("identifier_fields")
        v, n = a[field], a["n"]
        if type(n) is not int or not 0 < n <= MAX_CURRENT:
            raise ContractError("identifier_count")
        if field == IDS[0]:
            if v is not None and type(v) is not int:
                raise ContractError("license_type")
            kind = "NULL" if v is None else "positive_integer" if v > 0 else "nonpositive_integer"
        else:
            if v is not None and not isinstance(v, str):
                raise ContractError("federal_type")
            kind = ("NULL" if v is None else "EMPTY" if v == "" else
                    "six_ascii_digits" if re.fullmatch(r"[0-9]{6}", v) else "other_literal")
        if v in seen:
            raise ContractError("duplicate_group")
        seen.add(v)
        counts["rows"] += n
        counts[kind] += n
        if kind in ("positive_integer", "six_ascii_digits"):
            counts["candidate_distinct"] += 1
            if n > 1:
                counts["candidate_multiple_groups"] += 1
                counts["candidate_rows_in_multiple_groups"] += n
    if counts["rows"] != expected:
        raise ContractError("identifier_population")
    return {k: counts[k] for k in sorted(set(counts) | {
        "candidate_distinct", "candidate_multiple_groups", "candidate_rows_in_multiple_groups"})}

def qualify(fetch=retrieve):
    receipts = {}
    def call(label, path, params):
        data, receipt = fetch(path, params)
        receipts[label] = receipt
        return data
    before = edition(call("metadata_before", "", {"f": "json"}))
    count = checked_count(call("current_count", "/query", {
        "f":"json", "where":CURRENT, "returnCountOnly":"true", "returnGeometry":"false"}))
    if not 0 < count <= MAX_CURRENT:
        raise ContractError("current_bound")
    result = {}
    for field in IDS:
        result[field] = summarize(call(field, "/query", {
            "f":"json", "where":CURRENT, "returnGeometry":"false",
            "groupByFieldsForStatistics":field,
            "outStatistics":json.dumps([{"statisticType":"count","onStatisticField":"OBJECTID",
                "outStatisticFieldName":"n"}], separators=(",",":"))
        }), field, count)
    after = edition(call("metadata_after", "", {"f":"json"}))
    if before != after or receipts["metadata_before"]["sha256"] != receipts["metadata_after"]["sha256"]:
        raise ContractError("edition_changed")
    return {"status":"PASS","layer_item":ITEM,"scope":"current_native_identifier_aggregate_only",
        "edition_milliseconds":list(before),"current_observations":count,"identity_profiles":result,
        "response_evidence":receipts,"retained_rows":0,"confirmed_provider_links":0,
        "confirmed_property_links":0,"azure_writes":0,"public_promotion":False}

def main():
    try:
        print(json.dumps(qualify(), sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code}))
        return 1
    except (ContractError, urllib.error.URLError, TimeoutError) as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc, ContractError) else "transport"}))
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
