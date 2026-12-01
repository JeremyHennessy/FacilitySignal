"""FS-177: official EPA UST Finder count and schema qualification only."""
import argparse
import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/ArcGIS/rest/services/UST_Finder_Feature_Layer_2eb/FeatureServer"
ITEM = "62eb19dca5134cf0acf78ee29a4173a9"
LAYERS = {0: "Facilities", 1: "Releases", 2: "Facilities_by_County", 3: "Releases_by_County", 4: "USTs"}
LIMIT = 2 * 1024 * 1024

def fetch(path, params):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "FacilitySignal public UST metadata qualification", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        final = urllib.parse.urlsplit(res.geturl())
        if final.scheme != "https" or final.netloc != "services.arcgis.com" or final.path != urllib.parse.urlsplit(url).path:
            raise ValueError("unexpected_redirect")
        data = res.read(LIMIT + 1)
        if not data or len(data) > LIMIT:
            raise ValueError("response_size")
    obj = json.loads(data)
    if not isinstance(obj, dict):
        raise ValueError("response_type")
    if "error" in obj:
        code = obj["error"].get("code")
        if code in (401, 403, 429):
            raise urllib.error.HTTPError(url, code, "publisher_denial", {}, None)
        raise ValueError("publisher_json_error")
    return obj

def service_contract(meta):
    if meta.get("serviceItemId") != ITEM:
        raise ValueError("service_identity")
    entries = meta["layers"] + meta["tables"]
    if len(entries) != len(LAYERS) or {x["id"]: x["name"] for x in entries} != LAYERS:
        raise ValueError("service_membership")
    if {x["id"] for x in meta["tables"]} != {4}:
        raise ValueError("table_grain")
    return {"serviceItemId": ITEM, "layers": LAYERS}

def layer_contract(meta, ident):
    if meta.get("id") != ident or meta.get("name") != LAYERS[ident]:
        raise ValueError("layer_identity")
    fields = [{k: f.get(k) for k in ("name", "type", "alias", "nullable")} for f in meta["fields"]]
    names = {f["name"] for f in fields}
    if not fields or len(names) != len(fields):
        raise ValueError("field_membership")
    oid = meta.get("objectIdField")
    if not oid or not any(f["name"] == oid and f["type"] == "esriFieldTypeOID" for f in fields):
        raise ValueError("oid_schema")
    if ident == 0 and not {"Facility_ID", "Name", "State", "Open_USTs", "Closed_USTs", "TOS_USTs"}.issubset(names):
        raise ValueError("facility_schema")
    return {"id": ident, "name": LAYERS[ident], "object_id_field": oid, "fields": fields,
            "geometry_type": meta.get("geometryType"), "editing_info": meta.get("editingInfo"),
            "relationships": [{k: rel.get(k) for k in ("id", "name", "relatedTableId", "role", "keyField", "cardinality")} for rel in meta.get("relationships", [])]}

def count(obj):
    n = obj.get("count")
    if type(n) is not int or n < 0 or obj.get("exceededTransferLimit") or "features" in obj:
        raise ValueError("invalid_count")
    return n

def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def run(output, getter=fetch, pause=time.sleep):
    report = {"source_id": "FS-177", "service_url": BASE, "service_item": ITEM,
              "status": "FAIL", "layers": [], "retained_feature_rows": 0, "public_promotion": False,
              "scope": "2018-2021 state/territory and October 2025 tribal composite; no current status or healthcare attribution; source-specific reuse review pending"}
    try:
        root = service_contract(getter("", {"f": "json"}))
        for ident in LAYERS:
            path = "/" + str(ident)
            before = layer_contract(getter(path, {"f": "json"}), ident)
            params = {"f": "json", "where": "1=1", "returnCountOnly": "true", "returnGeometry": "false"}
            n = count(getter(path + "/query", params))
            row = {"layer": before, "schema_sha256": digest(before), "count": n}
            if ident == 0:
                q = dict(params, where="UPPER(Name) LIKE '%HOSPITAL%'")
                row["hospital_name_pattern_count"] = count(getter(path + "/query", q))
                if row["hospital_name_pattern_count"] > n:
                    raise ValueError("subset_count")
            after = layer_contract(getter(path, {"f": "json"}), ident)
            if before != after or n != count(getter(path + "/query", params)):
                raise ValueError("layer_drift")
            report["layers"].append(row)
            pause(1)
        if root != service_contract(getter("", {"f": "json"})):
            raise ValueError("service_drift")
        report["status"] = "PASS"
    except urllib.error.HTTPError as e:
        report["failure"] = "HTTP_" + str(e.code)
    except Exception as e:
        report["failure"] = type(e).__name__ + (":" + str(e) if isinstance(e, ValueError) else "")
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, sort_keys=True))
    return report["status"] == "PASS"

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--output", required=True, type=Path)
    raise SystemExit(0 if run(p.parse_args().output) else 1)
