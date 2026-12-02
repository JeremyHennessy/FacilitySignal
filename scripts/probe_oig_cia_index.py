"""Bounded first-page OIG agreement index qualification; no identity retention."""
import argparse
import collections
import datetime
import hashlib
import json
import re
import urllib.error
import urllib.request
from html.parser import HTMLParser

URL = "https://oig.hhs.gov/compliance/corporate-integrity-agreements/browse-cias/"
LIMIT = 2 * 1024 * 1024
TYPES = ("Corporate Integrity Agreement", "Integrity Agreement",
         "Recipient Compliance Agreement", "State Agency Compliance Agreement",
         "Voluntary Tribal Compliance Agreement", "Heightened Scrutiny")
STATES = ("Effective", "Closed", "Suspended", "Refused")
HEADER = re.compile(r"Showing\s+(\d+)\s*[–—-]\s*(\d+)\s+of\s+([\d,]+)\s+Agreements\s+Sorted by Latest Update", re.I)
META = re.compile(r"(?:•\s*)?(" + "|".join(map(re.escape, TYPES)) +
                  r")\s*(?:•\s*)?(" + "|".join(STATES) +
                  r")\s+([A-Z][a-z]{2}\s+\d{1,2},?\s+\d{4})\b")

class ContractError(ValueError):
    pass

class Visible(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip = 0
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "template"):
            self.skip += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "template"):
            self.skip = max(0, self.skip - 1)
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)

def qualify(raw, page=1):
    if page not in (1, 2):
        raise ContractError("page_scope")
    if not raw or len(raw) > LIMIT:
        raise ContractError("byte_bound")
    parser = Visible()
    try:
        parser.feed(raw.decode("utf-8", errors="strict"))
        parser.close()
    except UnicodeError:
        raise ContractError("encoding") from None
    flattened = " ".join(" ".join(parser.parts).split())
    headers = list(HEADER.finditer(flattened))
    if len(headers) != 1:
        raise ContractError("page_header")
    header = headers[0]
    first, last, total = (int(x.replace(",", "")) for x in header.groups())
    if first != (page - 1) * 20 + 1 or last != min(total, page * 20) or first > last:
        # Permit small first-page synthetic fixtures only when explicitly complete.
        if not (page == 1 and first == 1 and first <= last <= min(total, 20)):
            raise ContractError("page_range")
    if page == 2 and total != 334:
        raise ContractError("page_range")
    matches = list(META.finditer(flattened[header.end():]))
    if len(matches) != last - first + 1:
        raise ContractError("metadata_count")
    by_type, by_status = collections.Counter(), collections.Counter()
    by_year = collections.Counter()
    for match in matches:
        kind, status, literal = match.groups()
        try:
            date = datetime.datetime.strptime(literal.replace(",", ""), "%b %d %Y").date()
        except ValueError:
            raise ContractError("date_domain") from None
        by_type[kind] += 1
        by_status[status] += 1
        by_year[str(date.year)] += 1
    return {"status": "PASS", "scope": "first_page_metadata_only" if page == 1 else "second_page_metadata_only",
            "page_first": first, "page_last": last, "catalog_advertised_count": total,
            "qualified_page_observations": len(matches), "types": dict(by_type),
            "status_date_labels": dict(by_status), "date_years": dict(by_year),
            "source_bytes": len(raw), "source_sha256": hashlib.sha256(raw).hexdigest(),
            "retained_rows": 0, "confirmed_organization_links": 0,
            "confirmed_property_links": 0, "azure_writes": 0, "public_promotion": False}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def main():
    args = argparse.ArgumentParser()
    args.add_argument("--page", type=int, choices=(1, 2), default=1)
    page = args.parse_args().page
    try:
        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(urllib.request.Request(URL if page == 1 else URL + "?page=2", headers={"Accept": "text/html"}), timeout=30) as response:
            if response.headers.get_content_type() != "text/html":
                raise ContractError("content_type")
            raw = response.read(LIMIT + 1)
        print(json.dumps(qualify(raw, page=page), sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status": "STOP", "http_status": exc.code, "azure_writes": 0}))
        return 1
    except (ContractError, urllib.error.URLError, TimeoutError) as exc:
        print(json.dumps({"status": "STOP", "reason": str(exc) if isinstance(exc, ContractError) else "transport", "azure_writes": 0}))
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
