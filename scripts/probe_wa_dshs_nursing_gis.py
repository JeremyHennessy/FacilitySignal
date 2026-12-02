"""Bounded Washington DSHS nursing facility GIS aggregate qualification.

Separate public downloadable GIS service, not the DOH/DSHS inspection search.
No record identifiers, coordinates, staff names, report URLs or payload retention.
"""
import collections
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request

LAYER = "https://services2.arcgis.com/WW3T8U6q5EkZ9U3n/ArcGIS/rest/services/Long_Term_Care_Nursing_Homes_view/FeatureServer/1"
ITEM = "08be3e4013f845748c0c838236d9d675"
LIMIT = 1024 * 1024
CURRENT = "GDLArchiveDate IS NULL"
ARCHIVED = "GDLArchiveDate IS NOT NULL"
FIELDS = {"OBJECTID": "esriFieldTypeOID", "nf_Loc_Type": "esriFieldTypeString",
          "Has_reports": "esriFieldTypeString", "GDLArchiveDate": "esriFieldTypeDate",
          "nf_license_num": "esriFieldTypeSmallInteger", "nf_fed_provider_num": "esriFieldTypeString",
          "gcGrade": "esriFieldTypeString"}
REPORT_VALUES = (None, "", "Y", "N", "Yes", "No", "YES", "NO", "0", "1")


class ContractError(ValueError):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def retrieve(path, params):
    if path not in ("", "/query"):
        raise ContractError("path")
    url = LAYER + path + "?" + urllib.parse.urlencode(params)
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=30) as response:
        if response.geturl() != url:
            raise ContractError("redirect")
        raw = response.read(LIMIT + 1)
    if not raw or len(raw) > LIMIT:
        raise ContractError("byte_bound")
    try:
        value = json.loads(raw)
    except (UnicodeError, ValueError):
        raise ContractError("json") from None
    if not isinstance(value, dict) or "error" in value:
        raise ContractError("publisher_error")
    return value, {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def edition(meta):
    if (meta.get("id") != 1 or meta.get("name") != "Long Term Care Nursing Homes"
            or meta.get("geometryType") != "esriGeometryPoint"
            or meta.get("objectIdField") != "OBJECTID"):
        raise ContractError("layer_identity")
    if meta.get("serviceItemId") not in (None, ITEM):
        raise ContractError("item_identity")
    fields = {f.get("name"): f.get("type") for f in meta.get("fields", []) if isinstance(f, dict)}
    if any(fields.get(k) != v for k, v in FIELDS.items()):
        raise ContractError("schema")
    edits = meta.get("editingInfo") or {}
    stamp = tuple(edits.get(k) for k in ("lastEditDate", "schemaLastEditDate", "dataLastEditDate"))
    if any(type(x) is not int or x <= 0 for x in stamp):
        raise ContractError("edition_stamp")
    return stamp


def checked_count(value):
    count = value.get("count")
    if type(count) is not int or count < 0 or count > 100000:
        raise ContractError("count")
    return count


def grouped(value):
    features = value.get("features")
    if not isinstance(features, list) or value.get("exceededTransferLimit") or len(features) > 30:
        raise ContractError("group_scope")
    seen = set()
    by_type, by_report = collections.Counter(), collections.Counter()
    total = 0
    for feature in features:
        if not isinstance(feature, dict) or set(feature) != {"attributes"}:
            raise ContractError("group_shape")
        a = feature["attributes"]
        if not isinstance(a, dict) or set(a) != {"nf_Loc_Type", "Has_reports", "n"}:
            raise ContractError("group_fields")
        typ, report, n = a["nf_Loc_Type"], a["Has_reports"], a["n"]
        if typ not in ("NF", "IM", None, "") or report not in REPORT_VALUES:
            raise ContractError("group_domain")
        if type(n) is not int or n <= 0 or n > 100000 or (typ, report) in seen:
            raise ContractError("group_count")
        seen.add((typ, report))
        by_type[typ if typ not in (None, "") else ("NULL" if typ is None else "EMPTY")] += n
        by_report[report if report not in (None, "") else ("NULL" if report is None else "EMPTY")] += n
        total += n
    return total, dict(by_type), dict(by_report)


def qualify(fetch=retrieve):
    evidence = {}
    def call(label, path, params):
        result, receipt = fetch(path, params)
        evidence[label] = receipt
        return result
    before = edition(call("metadata_before", "", {"f": "json"}))
    counts = {}
    for label, condition in (("current", CURRENT), ("archived", ARCHIVED), ("all", "1=1")):
        counts[label] = checked_count(call(label, "/query", {
            "f": "json", "where": condition, "returnCountOnly": "true", "returnGeometry": "false"}))
    if counts["current"] + counts["archived"] != counts["all"]:
        raise ContractError("archive_partition")
    totals = grouped(call("current_groups", "/query", {
        "f": "json", "where": CURRENT, "returnGeometry": "false",
        "groupByFieldsForStatistics": "nf_Loc_Type,Has_reports",
        "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID",
                                      "outStatisticFieldName": "n"}], separators=(",", ":"))}))
    if totals[0] != counts["current"]:
        raise ContractError("group_reconciliation")
    if edition(call("metadata_after", "", {"f": "json"})) != before:
        raise ContractError("edition_changed")
    return {"status": "PASS", "scope": "aggregate_only", "layer_item": ITEM,
            "edition_milliseconds": list(before), "counts": counts,
            "current_native_types": totals[1], "current_report_markers": totals[2],
            "response_evidence": evidence, "retained_rows": 0,
            "confirmed_property_links": 0, "azure_writes": 0, "public_promotion": False}


def main():
    try:
        print(json.dumps(qualify(), sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status": "STOP", "http_status": exc.code}))
        return 1
    except (ContractError, urllib.error.URLError, TimeoutError) as exc:
        print(json.dumps({"status": "STOP", "reason": str(exc) if isinstance(exc, ContractError) else "transport"}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
