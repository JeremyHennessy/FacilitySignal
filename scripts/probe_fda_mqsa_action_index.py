"""Bounded FDA MQSA public index diagnostic. No linked reports or rows retained."""
import hashlib
import json
import re
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener

URL = "https://www.fda.gov/radiation-emitting-products/mammography-quality-standards-act-mqsa-and-mqsa-program/mqsa-reports-and-safety-notifications"
LIMIT = 2_000_000
HEADINGS = {
    "Mammography Facilities with Revoked MQSA Certificates": "revocation_index",
    "Safety Notifications": "safety_notification_index",
    "Mammography Facility Adverse Event and Action Reports": "action_index",
}

class Index(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.section = None
        self.heading = None
        self.anchor = None
        self.seen = set()
        self.counts = {v: 0 for v in HEADINGS.values()}
        self.action = {"individual_report_links": 0, "annual_collection_links": 0, "other_links": 0}
        self.external = 0

    def handle_starttag(self, tag, attrs):
        if tag == "footer":
            self.section = None
        if tag == "h2":
            self.heading = []
        if tag == "a" and self.section:
            self.anchor = [dict(attrs).get("href", ""), []]

    def handle_data(self, data):
        if self.heading is not None:
            self.heading.append(data)
        if self.anchor is not None:
            self.anchor[1].append(data)

    def handle_endtag(self, tag):
        if tag == "main":
            self.section = None
        if tag == "h2" and self.heading is not None:
            label = " ".join("".join(self.heading).split())
            self.section = HEADINGS.get(label)
            if self.section:
                if self.section in self.seen:
                    raise ValueError("duplicate_section")
                self.seen.add(self.section)
            self.heading = None
        if tag == "a" and self.anchor is not None:
            href, parts = self.anchor
            self.anchor = None
            label = " ".join("".join(parts).split())
            if not href or not label or href.startswith("#") or not self.section:
                return
            self.counts[self.section] += 1
            if urlsplit(href).hostname not in (None, "www.fda.gov", "fda.gov"):
                self.external += 1
            if self.section == "action_index":
                if re.match(r"^\d{4} Mammography Facility Adverse Event and Action Reports", label):
                    self.action["annual_collection_links"] += 1
                elif re.match(r"^Mammography Facility Adverse Event and Action Report\b", label):
                    self.action["individual_report_links"] += 1
                else:
                    self.action["other_links"] += 1

def qualify(raw):
    if len(raw) > LIMIT:
        raise ValueError("byte_bound")
    parser = Index()
    parser.feed(raw.decode("utf-8"))
    parser.close()
    if parser.seen != set(HEADINGS.values()) or not all(parser.counts.values()):
        raise ValueError("section_contract")
    if not parser.action["individual_report_links"] or not parser.action["annual_collection_links"]:
        raise ValueError("action_grain_contract")
    return {"status": "PASS", "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "section_link_occurrences": parser.counts, "action_link_types": parser.action,
            "external_link_occurrences": parser.external, "linked_reports_requested": 0,
            "retained_source_rows": 0, "azure_writes": 0, "public_promotion": False}

class SamePublisher(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        if parts.scheme != "https" or parts.hostname not in ("www.fda.gov", "fda.gov"):
            raise ValueError("redirect_scope")
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def main():
    req = Request(URL, headers={"User-Agent": "FacilitySignal research diagnostic", "Accept": "text/html", "Accept-Encoding": "identity"})
    with build_opener(SamePublisher()).open(req, timeout=30) as response:
        if response.status != 200 or response.headers.get_content_type() != "text/html":
            raise ValueError("response_contract")
        raw = response.read(LIMIT + 1)
    print("FACILITYSIGNAL_MQSA_INDEX " + json.dumps(qualify(raw), sort_keys=True))

if __name__ == "__main__":
    main()
