"""Bounded count/schema-only review of an official IHS public map view.
No facility rows, geometry, addresses, identifiers, or field domains requested.
Not the FS-014 workbook; this is a separate dated source candidate.
"""
import hashlib
import json
import re
from collections import Counter
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen, HTTPRedirectHandler, build_opener

SOURCE = "https://maps.ihs.gov/hostserver/rest/services/Hosted/IHS_Health_Facilities_DEC_2024_view/FeatureServer/70"
MAX_BYTES = 2 * 1024 * 1024

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def get_json(path, params):
    require(path in ("", "/query"), "unapproved endpoint")
    req = Request(SOURCE + path + "?" + urlencode(params), headers={"Accept":"application/json", "User-Agent":"FacilitySignal bounded source qualification"})
    with build_opener(NoRedirect()).open(req, timeout=30) as response:
        require(response.status == 200, "unexpected HTTP status")
        raw = response.read(MAX_BYTES + 1)
        require(0 < len(raw) <= MAX_BYTES, "response byte bound")
    value = json.loads(raw)
    require(isinstance(value, dict) and "error" not in value, "publisher error or invalid response")
    return value, {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()}

def schema(value):
    require(value.get("id") == 70 and value.get("name") == "IHS Health Facilities DEC_2024", "layer identity drift")
    fields = value.get("fields")
    require(isinstance(fields, list) and 0 < len(fields) <= 300, "field list bound")
    names = [f.get("name") for f in fields]
    require(all(isinstance(n,str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,127}",n) for n in names) and len(set(names))==len(names), "field identifiers invalid")
    types = [f.get("type") for f in fields]
    require(all(isinstance(t,str) and re.fullmatch(r"esriFieldType[A-Za-z]+",t) for t in types), "field type drift")
    require(types.count("esriFieldTypeOID") == 1, "object identifier domain")
    # No names, domain values or geographic extent leave the runner.
    signature = hashlib.sha256(json.dumps([(f["name"],f["type"]) for f in fields],separators=(",",":")).encode()).hexdigest()
    return {"field_count":len(fields),"type_counts":dict(Counter(types)),"schema_sha256":signature}

def count(value):
    require(set(value) == {"count"} and type(value["count"]) is int and 0 < value["count"] <= 100000, "count response drift")
    return value["count"]

def qualify(fetch=get_json):
    a, ah = fetch("", {"f":"json"})
    sa = schema(a)
    c, ch = fetch("/query", {"f":"json","where":"1=1","returnCountOnly":"true","returnGeometry":"false"})
    n = count(c)
    b, bh = fetch("", {"f":"json"})
    require(schema(b) == sa, "schema changed during count request")
    return {"status":"PASS","source":SOURCE,"source_candidate":"FS-014-related separate IHS map edition","edition_label":"DEC_2024","schema":sa,"publisher_feature_count":n,"metadata_before":ah,"count_response":ch,"metadata_after":bh,"retained_source_rows":0,"geometry_requested":False,"canonical_links":0,"public_promotion":False,"reuse_review":"pending","limits":["Count describes the publisher view, not unique/current facilities.","No row-level access, source workbook equivalence, property attribution, or reuse determination."]}

if __name__=="__main__":
    print(json.dumps(qualify(),sort_keys=True))
