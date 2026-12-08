"""Bounded publisher metadata probe: IHS Standard Code Book facility table.

This is an administrative code set, NOT a count of clinical sites. Never retain
table rows, names, contact information, location information or identifiers.
No data export, authentication, retries, Azure, or public data pack changes.
"""
import argparse
import hashlib
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, HTTPRedirectHandler, build_opener

URL = "https://www.ihs.gov/scb/standard-code-book-tables/facility/"
MAX_BYTES = 4_000_000
HEADERS = ("ASUFAC Code", "Area", "Service Unit", "Facility", "Facility Type",
           "Location Type", "Bed Count", "Status", "APC Flag", "ITU Code")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch():
    req = Request(URL, headers={"Accept":"text/html", "User-Agent":"FacilitySignal public metadata qualification"})
    with build_opener(NoRedirect()).open(req, timeout=45) as response:
        if response.status != 200 or response.geturl() != URL:
            raise ValueError("publisher response identity")
        if response.headers.get_content_type() != "text/html":
            raise ValueError("unexpected publisher content type")
        raw = response.read(MAX_BYTES + 1)
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("publisher response byte bound")
    return raw


class MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.header_rows = []
        self.row = None
        self.header = None
        self.text_window = ""
        self.counts = set()
        self.ignored = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignored += 1
        if self.ignored:
            return
        if tag == "tr":
            self.row = []
        elif tag == "th" and self.row is not None:
            self.header = []

    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.ignored:
            self.ignored -= 1
            return
        if self.ignored:
            return
        if tag == "th" and self.header is not None:
            self.row.append(" ".join(" ".join(self.header).split()))
            self.header = None
        elif tag == "tr" and self.row is not None:
            if self.row:
                self.header_rows.append(tuple(self.row))
            self.row = None

    def handle_data(self, data):
        if self.ignored:
            return
        if self.header is not None:
            self.header.append(data)
        # Transient window only; no publisher text is returned or logged.
        self.text_window = (self.text_window + " " + " ".join(data.split()))[-160:]
        for count in re.findall(r"There are ([0-9][0-9,]*) matches\b", self.text_window):
            self.counts.add(int(count.replace(",", "")))


def qualify(raw):
    if not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("publisher response byte bound")
    parser = MetadataParser()
    parser.feed(raw.decode("utf-8", errors="strict"))
    parser.close()
    if parser.header_rows.count(HEADERS) != 1:
        raise ValueError("exact facility codebook header not found uniquely")
    if len(parser.counts) != 1 or not 0 < next(iter(parser.counts)) <= 100_000:
        raise ValueError("publisher count missing, conflicting or outside bound")
    return {
        "status": "PASS",
        "source": URL,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "publisher_reported_code_count": next(iter(parser.counts)),
        "headers": list(HEADERS),
        "response_bytes": len(raw),
        "response_sha256": hashlib.sha256(raw).hexdigest(),
        "grain": "administrative facility code observations, not clinical sites",
        "retained_source_rows": 0,
        "canonical_links": 0,
        "public_promotion": False,
        "reuse_review": "pending source-specific review",
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    result = qualify(fetch())
    with args.receipt.open("x", encoding="utf-8") as out:
        json.dump(result, out, indent=2, sort_keys=True)
        out.write("\n")


if __name__ == "__main__":
    main()
