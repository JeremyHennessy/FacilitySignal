"""Bounded inspection of public CMS hospital archive HTML dependency metadata.

One exact document GET, no redirects, script execution, dependency requests,
archive transfers, or Azure access. Never emit HTML, inline scripts, or query values.
"""
import argparse
from collections import Counter
from html.parser import HTMLParser
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

PAGE = "https://data.cms.gov/provider-data/archived-data/hospitals"
ROOT = Path(__file__).resolve().parents[1]
MAX_HTML = 512 * 1024
MAX_REFS = 64
SAFE_HOST = re.compile(r"[a-zA-Z0-9.-]{1,253}")
SAFE_PATH = re.compile(r"/[A-Za-z0-9._~/-]{0,511}")
ARCHIVE = re.compile(r"\.(?:zip|csv|xlsx?|tar|gz|7z)(?:$|/)", re.I)

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def reference(value, kind):
    require(isinstance(value, str) and 0 < len(value) <= 2048, "dependency reference bound")
    p = urlsplit(urljoin(PAGE, value))
    if (p.scheme != "https" or not p.hostname or not SAFE_HOST.fullmatch(p.hostname)
            or p.username is not None or p.password is not None or p.port not in (None, 443)
            or not SAFE_PATH.fullmatch(p.path) or ARCHIVE.search(p.path)
            or any(x in (".", "..") for x in p.path.split("/"))):
        return {"kind": kind, "status": "withheld_reference_shape"}
    host = p.hostname.lower()
    return {"kind": kind, "status": "declared_not_fetched",
            "origin": "https://" + host, "path": p.path,
            "same_origin": host == "data.cms.gov",
            "query_present": bool(p.query), "fragment_present": bool(p.fragment)}

class Dependencies(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.refs = []
        self.inline_count = 0
        self.base_count = 0
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "base":
            self.base_count += 1
        if tag == "script":
            value = attrs.get("src")
            if not value:
                self.inline_count += 1
                return
            kind = "script"
        elif tag == "link" and "stylesheet" in (attrs.get("rel") or "").lower().split():
            value, kind = attrs.get("href"), "stylesheet"
            if not value:
                return
        else:
            return
        require(len(self.refs) < MAX_REFS, "dependency count bound")
        ref = reference(value, kind)
        ref.update({"integrity_present": bool(attrs.get("integrity")),
                    "crossorigin_present": "crossorigin" in attrs,
                    "async_present": "async" in attrs, "defer_present": "defer" in attrs,
                    "module": (attrs.get("type") or "").lower() == "module"})
        self.refs.append(ref)

def analyze(raw):
    require(0 < len(raw) <= MAX_HTML, "document byte bound")
    p = Dependencies()
    p.feed(raw.decode("utf-8", errors="strict"))
    p.close()
    require(p.base_count == 0, "unexpected base URL; no reference inference")
    require(bool(p.refs), "no explicit script/style references")
    counts = Counter(x["kind"] + ":" +
                     ("same_origin" if x.get("same_origin") else "other_origin"
                      if x["status"] == "declared_not_fetched" else "withheld")
                     for x in p.refs)
    return {"document_sha256": hashlib.sha256(raw).hexdigest(), "document_bytes": len(raw),
            "declared_dependencies": p.refs, "dependency_counts": dict(sorted(counts.items())),
            "inline_script_count": p.inline_count, "base_count": p.base_count}

def observe():
    request = Request(PAGE, headers={"Accept": "text/html", "User-Agent": "FacilitySignal source qualification"})
    with build_opener(NoRedirect()).open(request, timeout=45) as response:
        require(response.status == 200 and response.geturl() == PAGE, "exact document response")
        require(response.headers.get_content_type() == "text/html", "document media type")
        raw = response.read(MAX_HTML + 1)
    return {"status": "PUBLIC_HTML_DEPENDENCY_METADATA_OBSERVED",
            "listing": PAGE, "http_status": 200, **analyze(raw),
            "document_requests": 1, "dependency_requests": 0, "archive_downloads": 0,
            "azure_writes": 0, "public_promotion": False,
            "scope": "Declared public script/style references only. No necessity, safety, or rendering-causality inference."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit", required=True, type=Path)
    args = p.parse_args()
    try:
        require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT), "fresh isolated audit")
        result = observe()
        with args.audit.open("x", encoding="utf-8") as f:
            json.dump(result, f, sort_keys=True, indent=2)
            f.write("\n")
        print("CMS_HOSPITAL_ARCHIVE_DEPENDENCY_METADATA", json.dumps(result, sort_keys=True), flush=True)
    except Exception as e:
        p.exit(1, "Metadata inspection stopped: " + type(e).__name__ + "; no source content emitted.\n")

if __name__ == "__main__":
    main()
