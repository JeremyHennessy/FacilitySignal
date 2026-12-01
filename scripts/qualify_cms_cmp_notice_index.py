"""Bounded, aggregate-only qualification of CMS's separate CMP notice index.

No PDF, amount, person, case linkage, current compliance or source rows retained.
The broader structured enforcement history is handled by archive_cms_hpt_enforcement.
"""
import argparse
from collections import Counter
from datetime import date
import hashlib
from html.parser import HTMLParser
import json
import re
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

URL = "https://www.cms.gov/priorities/key-initiatives/hospital-price-transparency/enforcement-actions"
HEADER = ("Date Action Taken", "Hospital Name", "Effective Date")
MAX_BYTES = 4 * 1024 * 1024
TOKEN = re.compile(r"(\d{4}-\d{2}-\d{2})\s*\(PDF\)", re.I)

def norm(s):
    return " ".join(s.split())

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.stack = []

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            if self.stack:
                self.stack[-1]["bad"] = True
            self.stack.append({"rows": [], "row": None, "cell": None, "bad": False})
        elif self.stack:
            t = self.stack[-1]
            if tag == "tr":
                if t["row"] is not None:
                    t["bad"] = True
                t["row"] = []
            elif tag in ("td", "th"):
                if t["row"] is None or t["cell"] is not None:
                    t["bad"] = True
                if any(k in ("colspan", "rowspan") and v != "1" for k,v in attrs):
                    t["bad"] = True
                t["cell"] = []
            elif tag == "br" and t["cell"] is not None:
                t["cell"].append(" ")

    def handle_data(self, data):
        if self.stack and self.stack[-1]["cell"] is not None:
            self.stack[-1]["cell"].append(data)

    def handle_endtag(self, tag):
        if not self.stack:
            return
        t = self.stack[-1]
        if tag in ("td", "th"):
            if t["row"] is None or t["cell"] is None:
                t["bad"] = True
            else:
                t["row"].append(norm("".join(t["cell"])))
            t["cell"] = None
        elif tag == "tr":
            if t["row"] is None or t["cell"] is not None:
                t["bad"] = True
            else:
                t["rows"].append(tuple(t["row"]))
            t["row"] = None
        elif tag == "table":
            if t["row"] is not None or t["cell"] is not None:
                t["bad"] = True
            self.tables.append(self.stack.pop())

def qualify(raw):
    parser = Tables()
    parser.feed(raw.decode("utf-8", errors="strict"))
    parser.close()
    matches = [t for t in parser.tables if t["rows"] and t["rows"][0] == HEADER]
    if len(matches) != 1 or matches[0]["bad"] or parser.stack:
        raise ValueError("expected exactly one complete native notice table")
    rows = matches[0]["rows"][1:]
    if not rows or len(rows) > 1000:
        raise ValueError("notice table row bound")
    years = Counter()
    effective_years = Counter()
    review = multi = dates = 0
    for row in rows:
        if len(row) != 3 or not row[1]:
            raise ValueError("invalid notice row")
        tokens = TOKEN.findall(row[0])
        if not tokens or TOKEN.sub("", row[0]).strip():
            raise ValueError("unexpected action date vocabulary")
        actions = [date.fromisoformat(s) for s in tokens]
        effective = date.fromisoformat(row[2])
        if row[2] != effective.isoformat() or any(a < effective for a in actions):
            raise ValueError("invalid effective/action date relationship")
        review += bool(re.search(r"\bunder review\b", row[1], re.I))
        multi += len(actions) > 1
        dates += len(actions)
        years.update(str(a.year) for a in actions)
        effective_years[str(effective.year)] += 1
    return {
        "status": "STRUCTURAL_PASS", "source": URL,
        "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
        "notice_index_rows": len(rows), "action_date_mentions": dates,
        "multi_action_date_rows": multi, "under_review_marker_rows": review,
        "action_date_mentions_by_year": dict(sorted(years.items())),
        "effective_date_rows_by_year": dict(sorted(effective_years.items())),
        "retained_source_rows": 0, "pdfs_retrieved": 0,
        "azure_writes": 0, "public_promotion": False
    }

def acquire():
    req = Request(URL, headers={"Accept": "text/html", "User-Agent": "FacilitySignal research qualification"})
    with urlopen(req, timeout=45) as response:
        final = urlsplit(response.geturl())
        if final.scheme != "https" or final.hostname != "www.cms.gov" or final.path != urlsplit(URL).path:
            raise ValueError("unexpected publisher redirect")
        if response.headers.get_content_type() != "text/html":
            raise ValueError("unexpected publisher media type")
        payload = response.read(MAX_BYTES + 1)
    if not payload or len(payload) > MAX_BYTES:
        raise ValueError("publisher byte bound")
    return qualify(payload)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--actual", action="store_true", required=True)
    ap.parse_args()
    print("FACILITYSIGNAL_CMP_NOTICE_INDEX " + json.dumps(acquire(), sort_keys=True))
