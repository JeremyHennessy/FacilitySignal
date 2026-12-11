"""R05: bounded aggregate-only Illinois nursing home enforcement report probe.

A published docket marker is not a distinct violation, final order or current fine.
No names, addresses, docket values, narratives, PDF contents or raw HTML are retained.
"""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
from html.parser import HTMLParser
import json
import re
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

URL = "https://dph.illinois.gov/topics-services/health-care-regulation/nursing-homes/violator-quarterly-reports/2026/q2-report.html"
MAX_BYTES = 4 * 1024 * 1024
MAX_BLOCKS = 2000
NAME = re.compile(r"\bFACILITY NAME\s*:", re.I)
DOCKET = re.compile(r"\bDOCKET NUMBER\s*:\s*([^\s]+(?:\s+\d{2}-[A-Z]+\d+)?)", re.I)
DATE = re.compile(r"\bSurvey Date\s*[-–—:]\s*(\d{1,2}/\d{1,2}/\d{4})", re.I)
TYPE = re.compile(r"\bType\s+([A-Z]{1,4})\s+violation\b", re.I)
FINE = re.compile(r"\bA fine of\s+\$\s*[\d,]+(?:\.\d{2})?", re.I)
TOTAL = re.compile(r"\bTotal Fine\s*:\s*\$\s*[\d,]+(?:\.\d{2})?", re.I)
NO_FINE = re.compile(r"\bNo Fine\b", re.I)

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.hidden += 1
        elif not self.hidden and tag in ("p", "div", "br", "li", "tr", "h1", "h2", "h3", "section"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "template") and self.hidden:
            self.hidden -= 1
        elif not self.hidden and tag in ("p", "div", "li", "tr", "h1", "h2", "h3", "section"):
            self.parts.append(" ")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)

def qualify(raw):
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("publisher byte bound")
    p = VisibleText()
    p.feed(raw.decode("utf-8", errors="strict"))
    p.close()
    if p.hidden:
        raise ValueError("unclosed hidden content")
    text = " ".join("".join(p.parts).split())
    if not re.search(r"2nd Quarter Report\s+April\s*[-–—]\s*June 2026", text, re.I):
        raise ValueError("unexpected report edition")
    names = list(NAME.finditer(text))
    if not 1 <= len(names) <= MAX_BLOCKS:
        raise ValueError("facility marker count outside bounds")
    # Use the docket markers as an independent count, not a deduplication key.
    all_dockets = DOCKET.findall(text)
    dockets, years, classes, exceptions = [], Counter(), Counter(), Counter()
    fine = total = no_fine = 0
    before = text[:names[0].start()]
    if DOCKET.search(before) or DATE.search(before) or TYPE.search(before):
        raise ValueError("unassigned leading regulatory markers")
    for i, start in enumerate(names):
        block = text[start.end():names[i+1].start() if i+1 < len(names) else len(text)]
        ds = DOCKET.findall(block)
        dockets.extend(ds)
        if len(ds) != 1:
            exceptions["docket_marker_count_not_one"] += 1
        if any(not re.fullmatch(r"NH\s+\d{2}-[A-Z]+\d+", x, re.I) for x in ds):
            exceptions["unqualified_docket_shape"] += 1
        dates = DATE.findall(block)
        if not dates:
            exceptions["no_survey_date_marker"] += 1
        for value in dates:
            try:
                years[str(datetime.strptime(value, "%m/%d/%Y").year)] += 1
            except ValueError:
                exceptions["invalid_survey_date_marker"] += 1
        kinds = TYPE.findall(block)
        if not kinds:
            exceptions["no_type_marker"] += 1
        for kind in kinds:
            kind = kind.upper()
            classes[kind if kind in ("AA", "A", "B", "C") else "unqualified"] += 1
        fine += len(FINE.findall(block))
        total += len(TOTAL.findall(block))
        no_fine += len(NO_FINE.findall(block))
    if dockets != all_dockets:
        raise ValueError("docket marker reconciliation failed")
    if sum(classes.values()) != len(TYPE.findall(text)):
        raise ValueError("violation marker reconciliation failed")
    if fine != len(FINE.findall(text)) or total != len(TOTAL.findall(text)) or no_fine != len(NO_FINE.findall(text)):
        raise ValueError("fine marker reconciliation failed")
    return {
        "status": "AGGREGATE_DIAGNOSTIC_PASS", "source": URL,
        "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
        "report_edition": "2026-Q2", "facility_header_markers": len(names),
        "docket_markers": len(dockets), "distinct_docket_literals": len(set(dockets)),
        "survey_date_markers": len(DATE.findall(text)),
        "valid_survey_date_markers_by_year": dict(sorted(years.items())),
        "violation_type_mentions": dict(sorted(classes.items())),
        "fine_amount_mentions": fine, "total_fine_mentions": total,
        "explicit_no_fine_mentions": no_fine, "block_exceptions": dict(sorted(exceptions.items())),
        "retained_source_rows": 0, "pdfs_retrieved": 0, "azure_writes": 0,
        "public_promotion": False, "current_compliance_inferences": 0
    }

def acquire():
    req = Request(URL, headers={"Accept": "text/html", "User-Agent": "FacilitySignal research qualification"})
    with urlopen(req, timeout=45) as response:
        final = urlsplit(response.geturl())
        expected = urlsplit(URL)
        if (final.scheme, final.hostname, final.path, final.query) != (expected.scheme, expected.hostname, expected.path, expected.query):
            raise ValueError("unexpected publisher redirect")
        if response.headers.get_content_type() != "text/html":
            raise ValueError("unexpected publisher media type")
        raw = response.read(MAX_BYTES + 1)
    return qualify(raw)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--actual", action="store_true", required=True)
    ap.parse_args()
    try:
        print("IL_NURSING_ENFORCEMENT " + json.dumps(acquire(), sort_keys=True))
    except HTTPError as exc:
        # No fallback or retry after access denial.
        print("IL_NURSING_ENFORCEMENT " + json.dumps({"status": "HTTP_ERROR", "http_status": exc.code, "publisher_downloads": 0, "azure_writes": 0}))
        raise SystemExit(1) from None
