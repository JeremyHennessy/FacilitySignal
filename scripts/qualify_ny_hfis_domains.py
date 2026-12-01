"""Exact-edition aggregate-only HFIS semantic diagnostics. No source row retrieval."""
import hashlib
import json
import re
from collections import Counter
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HOST = "https://health.data.ny.gov"
MAX_BYTES = 2 * 1024 * 1024
MAX_GROUPS = 2048
PINS = {
    "general": ("vn5v-hh5r", 1795808099, 1795808096, 41, 5978, {"state": "text"}),
    "certification": ("2g9y-7kqm", 1796130160, 1796130102, 11, 45249,
                      {"attribute_type": "text", "sub_type": "text", "measure_value": "number"}),
}
SAFE = {
    "state": {"NY", "New York", "NEW YORK", "New York State", "NEW YORK STATE", "NYS"},
    "attribute_type": {"Bed", "Service", "BED", "SERVICE", "Beds", "Services",
                       "Operating Certificate", "Operating Certificate Number", "Capacity"},
    "sub_type": {"Temporary", "Permanent", "TEMPORARY", "PERMANENT", "T", "P"},
}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def load(path, params=None):
    url = HOST + path + ("?" + urlencode(params) if params else "")
    # No retry or alternate transport after any failed request.
    with urlopen(Request(url, headers={"Accept": "application/json",
                                      "User-Agent": "FacilitySignal source qualification"}), timeout=45) as res:
        need(res.geturl() == url, "redirect refused")
        need(res.headers.get_content_type() == "application/json", "unexpected response type")
        raw = res.read(MAX_BYTES + 1)
    need(0 < len(raw) <= MAX_BYTES, "response size outside bound")
    return json.loads(raw), len(raw), hashlib.sha256(raw).hexdigest()

def edition(doc, pin):
    dataset, rows_updated, modified, column_count, _, required = pin
    need(isinstance(doc, dict) and doc.get("id") == dataset, "metadata identity mismatch")
    cols = {c.get("fieldName"): c.get("dataTypeName") for c in doc.get("columns", [])}
    actual = (doc.get("rowsUpdatedAt"), doc.get("viewLastModified"), len(cols))
    need(actual == (rows_updated, modified, column_count), "exact edition changed; no comparison permitted")
    need(all(cols.get(k) == v for k, v in required.items()), "schema drift")
    return actual

def literal(v, field):
    need(v is None or isinstance(v, str), "nontext category")
    return "missing" if v in (None, "") else v if v in SAFE[field] else "unqualified_other"

def count(v):
    need(not isinstance(v, bool) and re.fullmatch(r"[0-9]+", str(v)) is not None, "invalid count")
    return int(v)

def summarize(rows, fields, expected, measure=False):
    need(isinstance(rows, list) and 0 < len(rows) <= MAX_GROUPS, "group response outside bound")
    allowed = set(fields) | {"n"} | ({"measured"} if measure else set())
    seen = set()
    grouped = Counter()
    measured_by_type = Counter()
    for row in rows:
        need(isinstance(row, dict) and set(row) <= allowed and "n" in row, "aggregate schema drift")
        key = tuple(row.get(f) for f in fields)
        for value, f in zip(key, fields):
            literal(value, f)
        need(key not in seen, "duplicate aggregate group")
        seen.add(key)
        n = count(row["n"])
        need(n > 0, "empty aggregate group")
        safe_key = tuple(literal(v, f) for v, f in zip(key, fields))
        grouped[safe_key] += n
        if measure:
            need("measured" in row, "missing non-null measure count")
            m = count(row["measured"])
            need(m <= n, "invalid measure count")
            measured_by_type[(safe_key[0], "non_null")] += m
            measured_by_type[(safe_key[0], "null")] += n - m
    need(sum(grouped.values()) == expected, "aggregate population mismatch")
    return {
        "source_groups": len(seen),
        "rows_reconciled": expected,
        "safe_category_counts": [{"categories": list(k), "rows": v} for k, v in sorted(grouped.items())],
        "measure_presence_by_safe_type": [{"categories": list(k), "rows": v} for k, v in sorted(measured_by_type.items())],
    }

def main():
    for kind, pin in PINS.items():
        dataset, _, _, _, expected, _ = pin
        before, _, _ = load("/api/views/" + dataset + ".json")
        identity = edition(before, pin)
        fields = ("state",) if kind == "general" else ("attribute_type", "sub_type")
        measure = kind == "certification"
        select = ",".join(fields) + ",count(*) as n" + (",count(measure_value) as measured" if measure else "")
        rows, size, digest = load("/resource/" + dataset + ".json",
                                  {"$select": select, "$group": ",".join(fields), "$limit": MAX_GROUPS + 1})
        result = summarize(rows, fields, expected, measure)
        after, _, _ = load("/api/views/" + dataset + ".json")
        need(edition(after, pin) == identity, "edition changed during query")
        print(json.dumps({"status": "PASS", "kind": kind, "dataset": dataset,
                          "rows_updated_at": identity[0], "query_bytes": size, "query_sha256": digest,
                          **result, "retained_source_rows": 0, "azure_writes": 0,
                          "canonical_property_links": 0, "public_promotion": False}, sort_keys=True), flush=True)

if __name__ == "__main__":
    main()
