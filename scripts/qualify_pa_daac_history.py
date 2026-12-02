"""Two new PA DAAC historical editions; aggregate-only, based on PR 317 exact table qualification."""
import hashlib
import json
import re
from collections import Counter
from html.parser import HTMLParser
from urllib.request import Request, urlopen

EDITIONS = (
    ("2026-08", "DAAC Surveys Posted Aug 2026", "https://apps.health.pa.gov/surveyspostedDAAC/DAAC-SurveysPosted_202608.aspx"),
    ("2026-09", "DAAC Surveys Posted Sep 2026", "https://apps.health.pa.gov/surveyspostedDAAC/DAAC-SurveysPosted_202609.aspx"),
)
HEADER = ("Facility Type", "Facility Name", "County", "Survey Category", "Survey Type")
MAX_BYTES = 4 * 1024 * 1024
MAX_ROWS = 1500
ELIGIBLE = {"Hospital", "Ambulatory Surgical Center"}
SURVEY_TYPES = {"Building Safety", "Patient Care"}

def require(ok, message):
    if not ok:
        raise ValueError(message)

def clean(s):
    return " ".join(s.split())

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.tables, self.text = [], [], []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.stack.append({"rows": [], "row": None, "cell": None})
        elif self.stack:
            t = self.stack[-1]
            if tag == "tr":
                require(t["row"] is None, "unfinished table row")
                t["row"] = []
            elif tag in ("td", "th") and t["row"] is not None:
                require(t["cell"] is None, "unfinished table cell")
                a = dict(attrs)
                t["cell"] = {"parts": [], "span": (a.get("colspan", "1"), a.get("rowspan", "1"))}

    def handle_data(self, data):
        self.text.append(data)
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"]["parts"].append(data)

    def handle_endtag(self, tag):
        if not self.stack:
            return
        t = self.stack[-1]
        if tag in ("td", "th") and t["cell"] is not None:
            c = t["cell"]
            t["row"].append((clean("".join(c["parts"])), c["span"]))
            t["cell"] = None
        elif tag == "tr" and t["row"] is not None:
            require(t["cell"] is None, "unfinished table cell at row end")
            t["rows"].append(t["row"])
            t["row"] = None
        elif tag == "table":
            require(t["row"] is None and t["cell"] is None, "unfinished table at end")
            self.tables.append(t["rows"])
            self.stack.pop()

def qualify(raw, month, edition, url):
    require(0 < len(raw) <= MAX_BYTES, "page size outside bound")
    p = Tables()
    p.feed(raw.decode("utf-8-sig", errors="strict"))
    p.close()
    # A legacy SharePoint layout table can be unclosed. Do not accept an
    # incomplete *source* table; require exactly one explicitly closed source
    # table and no target header in an unfinished table. Log only shape counts.
    open_source = sum(any(tuple(x[0] for x in row) == HEADER for row in t["rows"] + ([t["row"]] if t["row"] is not None else [])) for t in p.stack)
    closed_source = sum(any(tuple(x[0] for x in row) == HEADER for row in table) for table in p.tables)
    require(open_source == 0 and closed_source == 1,
            f"source table closure: closed={closed_source}, open={open_source}, unfinished_tables={len(p.stack)}")
    require(edition in clean(" ".join(p.text)), "posting edition not established")
    matching = []
    for table in p.tables:
        headers = [i for i, row in enumerate(table) if tuple(x[0] for x in row) == HEADER]
        if headers:
            require(len(headers) == 1, "ambiguous repeated header")
            matching.append((table, headers[0]))
    require(len(matching) == 1, "exact survey table not unique")
    table, index = matching[0]
    require(all(span == ("1", "1") for _, span in table[index]), "header cell span")
    source_rows = table[index+1:]
    require(0 < len(source_rows) <= MAX_ROWS, "source row count outside bound")
    eligible, kinds, categories, county = Counter(), Counter(), Counter(), Counter()
    occurrences = Counter()
    keys = Counter()
    excluded = 0
    for row in source_rows:
        require(len(row) == 5 and all(span == ("1", "1") for _, span in row), "survey row shape changed")
        typ, name, area, category, kind = (v for v, _ in row)
        require(all((typ, name, area, category, kind)), "missing native survey index field")
        if typ not in ELIGIBLE:
            excluded += 1
            continue
        require(kind in SURVEY_TYPES, "unqualified survey type")
        require(re.fullmatch(r"[A-Z0-9]{1,12}", category) is not None, "unqualified category literal")
        require(re.fullmatch(r"[A-Z][A-Z -]{0,39}", area) is not None, "unqualified county literal")
        eligible[typ] += 1
        kinds[kind] += 1
        categories[category] += 1
        county[area] += 1
        occurrences[(typ, name, area, category, kind)] += 1
        keys[(typ, name, area)] += 1
    n = sum(eligible.values())
    require(n > 0 and n + excluded == len(source_rows) == sum(kinds.values()) + excluded, "count reconciliation")
    return {"status": "PASS", "source": url, "posting_month": month,
            "response_bytes": len(raw), "response_sha256": hashlib.sha256(raw).hexdigest(),
            "source_observations": len(source_rows), "eligible_observations": n,
            "unclosed_non_source_tables": len(p.stack),
            "excluded_other_facility_types": excluded, "facility_type_counts": dict(eligible),
            "survey_type_counts": dict(kinds), "native_category_counts": dict(categories),
            "distinct_county_literals": len(county),
            "distinct_native_name_type_county_tuples": len(keys),
            "single_character_category_rows": sum(v for k, v in categories.items() if len(k) == 1),
            "composite_category_rows": sum(v for k, v in categories.items() if len(k) > 1),
            "repeated_visible_tuple_excess": n - len(occurrences),
            "retained_rows": 0, "survey_documents_requested": 0, "azure_writes": 0,
            "property_links": 0, "limitation": "posting index rows, not distinct inspections, violations, corrections or current status; category code meanings unqualified"}, keys, occurrences

def compare(left, right):
    lk, lo = left
    rk, ro = right
    shared = lk.keys() & rk.keys()
    common_tuples = lo.keys() & ro.keys()
    return {
        "shared_native_name_type_county_tuples": len(shared),
        "left_only_native_name_type_county_tuples": len(lk.keys() - rk.keys()),
        "right_only_native_name_type_county_tuples": len(rk.keys() - lk.keys()),
        "left_posting_rows_at_shared_tuples": sum(lk[k] for k in shared),
        "right_posting_rows_at_shared_tuples": sum(rk[k] for k in shared),
        "shared_full_visible_tuple_literals": len(common_tuples),
        "left_full_tuple_rows_at_shared_literals": sum(lo[k] for k in common_tuples),
        "right_full_tuple_rows_at_shared_literals": sum(ro[k] for k in common_tuples),
        "retained_rows": 0, "property_links": 0, "azure_writes": 0,
        "limitation": "Exact visible text recurrence only. Not verified facility identity, repeated inspection, correction, violation, or current status."
    }

def main():
    results = []
    for month, edition, url in EDITIONS:
        with urlopen(Request(url, headers={"User-Agent": "FacilitySignal institutional source qualification"}), timeout=30) as response:
            require(response.geturl() == url, "unexpected source redirect")
            require(response.headers.get_content_type() == "text/html", "unexpected content type")
            raw = response.read(MAX_BYTES + 1)
        summary, keys, occurrences = qualify(raw, month, edition, url)
        print(json.dumps(summary, sort_keys=True), flush=True)
        results.append((keys, occurrences))
    print(json.dumps({"status": "HISTORICAL_COMPARISON_PASS", **compare(*results)}, sort_keys=True))

if __name__ == "__main__":
    main()
