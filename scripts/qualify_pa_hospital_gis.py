"""Bounded publisher-side PA hospital GIS qualification; aggregate evidence only."""
import hashlib
import json
import math
from collections import Counter
from urllib.parse import urlencode
from urllib.request import Request, urlopen

URL = "https://mapservices.pasda.psu.edu/server/rest/services/pasda/DepHealth/MapServer/6"
FIELDS = ("OBJECTID", "ID_NUMBER", "CERTAINTY", "LATITUDE", "LONGITUDE")
TYPES = ("esriFieldTypeOID", "esriFieldTypeString", "esriFieldTypeString", "esriFieldTypeDouble", "esriFieldTypeDouble")
MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 1000

def require(condition, message):
    if not condition:
        raise ValueError(message)

def read(path="", **params):
    target = URL + path + "?" + urlencode({"f": "json", **params})
    with urlopen(Request(target, headers={"User-Agent": "FacilitySignal institutional source qualification"}), timeout=30) as response:
        require(response.geturl().startswith(URL + "?") or response.geturl().startswith(URL + "/query?"), "unexpected redirect")
        raw = response.read(MAX_BYTES + 1)
    require(len(raw) <= MAX_BYTES, "response exceeds bound")
    obj = json.loads(raw)
    require(isinstance(obj, dict) and "error" not in obj, "publisher response error")
    return obj, hashlib.sha256(raw).hexdigest(), len(raw)

def contract(meta):
    require(meta.get("name") == "DOH Hospitals 202511", "layer edition changed")
    require(meta.get("geometryType") == "esriGeometryPoint", "geometry type changed")
    fields = {x["name"]: x["type"] for x in meta["fields"]}
    require(all(fields.get(k) == t for k, t in zip(FIELDS, TYPES)), "selected field schema changed")
    return {k: fields[k] for k in FIELDS}

def profile(count, ids, response):
    require(type(count) is int and 0 < count <= MAX_ROWS, "count outside bounded edition")
    require(isinstance(ids, list) and len(ids) == count and all(type(x) is int for x in ids) and len(set(ids)) == count, "OID membership invalid")
    require(not response.get("exceededTransferLimit"), "truncated response")
    rows = response["features"]
    require(len(rows) == count, "row count mismatch")
    seen = set()
    literals = set()
    states = Counter()
    coords = Counter()
    missing_id = 0
    for f in rows:
        a = f["attributes"]
        require(set(a) == set(FIELDS) and "geometry" not in f, "unexpected fields or geometry")
        oid = a["OBJECTID"]
        require(type(oid) is int and oid not in seen, "duplicate or invalid OID")
        seen.add(oid)
        key = a["ID_NUMBER"]
        require(key is None or isinstance(key, str), "invalid native ID")
        if key is None or not key.strip():
            missing_id += 1
        else:
            literals.add(key)
        c = a["CERTAINTY"]
        require(c is None or isinstance(c, str), "invalid certainty type")
        states[c if c in ("00", "01", "04", "99") else ("missing" if c is None or not c.strip() else "unqualified")] += 1
        y, x = a["LATITUDE"], a["LONGITUDE"]
        valid = lambda v: type(v) in (float, int) and math.isfinite(v)
        coords["missing" if y is None or x is None else ("within_broad_pa_bounds" if valid(y) and valid(x) and 39 <= y <= 43 and -81 <= x <= -74 else "unqualified")] += 1
    require(seen == set(ids), "OID membership changed")
    return {"source_observations": count, "distinct_nonblank_id_literals": len(literals), "missing_id_observations": missing_id, "certainty_counts": dict(states), "coordinate_screen_counts": dict(coords)}

def main():
    before, h1, b1 = read()
    schema = contract(before)
    count, h2, b2 = read("/query", where="1=1", returnCountOnly="true")
    ids, h3, b3 = read("/query", where="1=1", returnIdsOnly="true")
    n = count.get("count")
    require(type(n) is int and 0 < n <= MAX_ROWS, "count outside bounded edition")
    rows, h4, b4 = read("/query", where="1=1", outFields=",".join(FIELDS), returnGeometry="false", orderByFields="OBJECTID")
    result = profile(n, ids.get("objectIds"), rows)
    after, h5, b5 = read()
    require(h1 == h5 and schema == contract(after), "metadata edition changed")
    end_ids, h6, b6 = read("/query", where="1=1", returnIdsOnly="true")
    require(set(end_ids.get("objectIds", [])) == set(ids["objectIds"]) and len(end_ids["objectIds"]) == n, "membership changed")
    print(json.dumps({"status":"PASS", "source":URL, "layer":before["name"], "selected_schema":schema, "response_sha256":[h1,h2,h3,h4,h5,h6], "response_bytes":sum((b1,b2,b3,b4,b5,b6)), **result, "retained_rows":0, "azure_writes":0, "property_links":0, "limitation":"metadata and membership stable during observation; not immutable publisher edition; coordinate labels not independent rooftop proof"}, sort_keys=True))

if __name__ == "__main__":
    main()
