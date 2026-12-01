"""Bounded NYSDOH HFIS two-source diagnostic, no persisted row data."""
import hashlib
import json
import re
from collections import Counter
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from urllib.request import Request, urlopen

HOST = "https://health.data.ny.gov"
SOURCES = {
    "general": ("vn5v-hh5r", ("fac_id", "state")),
    "certification": ("2g9y-7kqm", ("fac_id", "attribute_type", "measure_value", "sub_type", "effective_date")),
}
MAX_ROWS = 100000
MAX_BYTES = 24 * 1024 * 1024

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def load(path, params=None):
    url = HOST + path + ("?" + urlencode(params) if params else "")
    # A denied request terminates the entire run; no retry or alternate route.
    with urlopen(Request(url, headers={"Accept": "application/json", "User-Agent": "FacilitySignal source qualification"}), timeout=60) as response:
        require(response.geturl() == url, "unexpected redirect")
        require(response.headers.get_content_type() == "application/json", "unexpected response type")
        raw = response.read(MAX_BYTES + 1)
    require(0 < len(raw) <= MAX_BYTES, "response bytes outside bound")
    return json.loads(raw), len(raw), hashlib.sha256(raw).hexdigest()

def metadata(doc, dataset, fields):
    require(isinstance(doc, dict) and doc.get("id") == dataset, "dataset identity mismatch")
    require(doc.get("viewType") == "tabular", "not a tabular source")
    cols = {c.get("fieldName"): c for c in doc.get("columns", [])}
    require(set(fields) <= set(cols), "required source fields missing")
    require(cols["fac_id"].get("dataTypeName") == "number", "facility ID type changed")
    require(doc.get("rowsUpdatedAt") is not None, "edition timestamp absent")
    return {"id": dataset, "rows_updated_at": doc["rowsUpdatedAt"],
            "view_last_modified": doc.get("viewLastModified"),
            "fields": {f: cols[f].get("dataTypeName") for f in fields},
            "column_count": len(cols)}

def id_literal(value):
    if value is None or value == "":
        return None
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]{1,16}", str(value)):
        raise ValueError("unqualified facility identifier")
    return str(value)

def profile(rows, fields, kind):
    require(isinstance(rows, list) and 0 < len(rows) <= MAX_ROWS, "row bound exceeded")
    counts, state_counts, number_states, date_states, type_states = (Counter() for _ in range(5))
    missing = 0
    for row in rows:
        require(isinstance(row, dict) and set(row) <= set(fields), "projection field drift")
        ident = id_literal(row.get("fac_id"))
        if ident is None:
            missing += 1
        else:
            counts[ident] += 1
        if kind == "general":
            state = row.get("state")
            state_counts["NY" if state == "NY" else "missing" if not state else "other_literal"] += 1
        else:
            native = row.get("attribute_type")
            type_states[native if native in {"Bed", "Service", "BED", "SERVICE", "Beds", "Services"} else "missing" if not native else "other_literal"] += 1
            v = row.get("measure_value")
            if v is None or v == "":
                number_states["missing"] += 1
            else:
                try:
                    d = Decimal(str(v))
                except InvalidOperation:
                    raise ValueError("non-numeric measure") from None
                require(d.is_finite(), "nonfinite measure")
                number_states["negative" if d < 0 else "zero" if d == 0 else "positive"] += 1
            date = row.get("effective_date")
            date_states["missing" if not date else "timestamp_shape" if re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?", str(date)) else "other_literal"] += 1
    result = {"rows": len(rows), "distinct_native_facility_ids": len(counts),
              "missing_facility_id_rows": missing, "repeated_id_row_excess": sum(counts.values()) - len(counts),
              "state_states": dict(state_counts), "measure_states": dict(number_states),
              "effective_date_shape_states": dict(date_states), "attribute_type_states": dict(type_states)}
    return result, counts

def compare(general, certification):
    shared = general.keys() & certification.keys()
    return {"shared_native_facility_ids": len(shared),
            "general_only_ids": len(general.keys() - certification.keys()),
            "certification_only_ids": len(certification.keys() - general.keys()),
            "general_rows_at_shared_ids": sum(general[k] for k in shared),
            "certification_rows_at_shared_ids": sum(certification[k] for k in shared),
            "confirmed_canonical_properties": 0, "retained_rows": 0, "azure_writes": 0,
            "public_promotion": False}

def count(dataset):
    doc, _, _ = load("/resource/" + dataset + ".json", {"$select": "count(*) as n"})
    require(isinstance(doc, list) and len(doc) == 1 and set(doc[0]) == {"n"}, "count response schema")
    n = int(doc[0]["n"])
    require(0 < n <= MAX_ROWS, "publisher row count outside bound")
    return n

def main():
    observations = {}
    for kind, (dataset, fields) in SOURCES.items():
        before, _, _ = load("/api/views/" + dataset + ".json")
        edition = metadata(before, dataset, fields)
        n = count(dataset)
        rows, size, digest = load("/resource/" + dataset + ".json",
                                  {"$select": ",".join(fields), "$limit": MAX_ROWS + 1, "$order": ":id"})
        result, ids = profile(rows, fields, kind)
        require(len(rows) == n == count(dataset), "count changed or response truncated")
        after, _, _ = load("/api/views/" + dataset + ".json")
        require(edition == metadata(after, dataset, fields), "source edition changed")
        print(json.dumps({"status": "PASS", "kind": kind, "edition": edition,
                          "projection_bytes": size, "projection_sha256": digest,
                          **result, "retained_rows": 0, "azure_writes": 0}, sort_keys=True), flush=True)
        observations[kind] = ids
        del rows
    print(json.dumps({"status": "NATIVE_ID_COMPARISON_PASS", **compare(observations["general"], observations["certification"])}, sort_keys=True))

if __name__ == "__main__":
    main()
