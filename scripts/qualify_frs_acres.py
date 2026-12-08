"""FS-179 supplementary FRS ACRES interest view, not program-native Brownfields property inventory.
Count/schema evidence only; never request or retain feature rows or coordinates.
"""
import argparse
import hashlib
import json
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/FRS_INTERESTS_ACRES/FeatureServer"
ITEM = "becec3456e414008ab77b26b640331a8"
LAYER = "FRS_INTERESTS_ACRES"
LIMIT = 2 * 1024 * 1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

def get(path, params):
    url = BASE + path + "?" + urllib.parse.urlencode(params)
    with urllib.request.build_opener(NoRedirect()).open(urllib.request.Request(url, headers={"User-Agent": "FacilitySignal FRS ACRES count qualification", "Accept": "application/json"}), timeout=30) as response:
        final = urllib.parse.urlsplit(response.geturl())
        if final.scheme != "https" or final.netloc != "services.arcgis.com" or final.path.casefold() != urllib.parse.urlsplit(url).path.casefold():
            raise ValueError("redirect_scope")
        raw = response.read(LIMIT + 1)
    if not 0 < len(raw) <= LIMIT:
        raise ValueError("response_bound")
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("response_type")
    if "error" in data:
        code = data["error"].get("code")
        if code in {401, 403, 429}:
            raise urllib.error.HTTPError(url, code, "publisher_denial", {}, None)
        raise ValueError("publisher_error")
    return data

def root_contract(obj):
    if obj.get("serviceItemId") != ITEM or obj.get("tables") != []:
        raise ValueError("service_identity")
    layers = obj.get("layers", [])
    if len(layers) != 1 or layers[0].get("id") != 0 or layers[0].get("name") != LAYER or layers[0].get("geometryType") != "esriGeometryPoint":
        raise ValueError("layer_membership")
    return {"item": ITEM, "layer": LAYER, "id": 0, "geometry": "esriGeometryPoint"}

def layer_contract(obj):
    if obj.get("id") != 0 or obj.get("name") != LAYER or obj.get("geometryType") != "esriGeometryPoint" or obj.get("serviceItemId", ITEM) != ITEM:
        raise ValueError("layer_identity")
    fields = [{k: x.get(k) for k in ("name", "type", "alias", "nullable", "length", "description")} for x in obj["fields"]]
    names = [x["name"] for x in fields]
    if not fields or any(not isinstance(n,str) or not n for n in names) or len(set(names)) != len(names):
        raise ValueError("field_membership")
    oid = obj.get("objectIdField")
    if not oid or not any(x["name"] == oid and x["type"] == "esriFieldTypeOID" for x in fields):
        raise ValueError("oid_schema")
    required = {"REGISTRY_ID": "esriFieldTypeString", "LOCATION_ADDRESS": "esriFieldTypeString", "ACCURACY_VALUE": "esriFieldTypeInteger"}
    if any(not any(f["name"] == k and f["type"] == v for f in fields) for k,v in required.items()):
        raise ValueError("required_field_schema")
    return {"fields": fields, "object_id_field": oid, "editing_info": obj.get("editingInfo"), "geometry_type": obj.get("geometryType")}

def count(obj):
    n = obj.get("count")
    if type(n) is not int or n < 0 or "features" in obj or obj.get("exceededTransferLimit"):
        raise ValueError("invalid_count")
    return n

def run(path, getter=get):
    report = {"source_id":"FS-179", "status":"FAIL", "service": BASE, "catalog":"https://catalog.data.gov/dataset/epa-facility-registry-service-frs-acres", "license":"https://creativecommons.org/publicdomain/zero/1.0/", "grain":"FRS ACRES interest view feature observations; not the full native ACRES property inventory; no current contamination, exposure, risk or remediation attribution", "retained_feature_rows":0, "public_promotion":False}
    try:
        r = root_contract(getter("", {"f":"json"}))
        b = layer_contract(getter("/0", {"f":"json"}))
        params = {"where":"1=1", "returnCountOnly":"true", "returnGeometry":"false", "f":"json"}
        n = count(getter("/0/query", params))
        n2 = count(getter("/0/query", params))
        a = layer_contract(getter("/0", {"f":"json"}))
        if b != a or n != n2 or r != root_contract(getter("", {"f":"json"})):
            raise ValueError("source_drift")
        report.update(status="PASS", feature_count=n, schema=b, schema_sha256=hashlib.sha256(json.dumps(b,sort_keys=True,separators=(",",":")).encode()).hexdigest())
    except urllib.error.HTTPError as e:
        report["failure"] = "HTTP_" + str(e.code)
    except Exception as e:
        report["failure"] = type(e).__name__ + (":" + str(e) if isinstance(e,ValueError) else "")
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("FS179_ACRES_RESULT",json.dumps(report,sort_keys=True))
    return report["status"] == "PASS"

if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",required=True,type=Path)
    raise SystemExit(0 if run(p.parse_args().output) else 1)
