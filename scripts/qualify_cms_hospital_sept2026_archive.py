"""One dated CMS Hospitals archive acquisition/structural qualification.

Resolve the September 30 2026 archive through the actual official rendered
listing. No guessed paths, annual collection, retry, raw artifact, Azure write
or public promotion. Archive members are hashed; only aggregate CSV shape
and manifest metadata are emitted. This is not historical field admission.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import tempfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import zipfile

from build_combined import require

ROOT = Path(__file__).resolve().parents[1]
PAGE = "https://data.cms.gov/provider-data/archived-data/hospitals"
EDITION = "2026-09-30"
DATE_LABEL = re.compile(r"^0?9\s*/\s*30\s*/\s*2026$")
MAX_BYTES = 20 * 1024 * 1024
MAX_EXPANDED = 300 * 1024 * 1024
MAX_MEMBERS = 250
MAX_CSV_ROWS = 2_000_000
MAX_CSV_COLUMNS = 500


def official_url(url):
    p = urlsplit(url)
    return (p.scheme == "https" and p.netloc == "data.cms.gov"
            and p.path.lower().endswith(".zip") and not p.fragment and not p.query
            and not any(x == ".." for x in p.path.split("/")))


def resolve_candidates(values):
    urls = {urljoin(PAGE, v) for v in values if isinstance(v, str) and v
            and urlsplit(urljoin(PAGE, v)).path.lower().endswith(".zip")}
    require(len(urls) == 1 and all(official_url(v) for v in urls),
            "exact single official ZIP URL")
    return next(iter(urls))


def discover():
    from playwright.sync_api import sync_playwright
    observed = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        context = browser.new_context(accept_downloads=False, service_workers="block")
        # Intercept ZIP requests before transfer; only the subsequent bounded
        # HTTP reader may acquire the chosen file. No third-party trackers.
        def gate(route):
            u = urlsplit(route.request.url)
            if u.scheme == "https" and u.netloc == "data.cms.gov":
                if u.path.lower().endswith(".zip"):
                    observed.append(route.request.url)
                    route.abort()
                else:
                    route.continue_()
            else:
                route.abort()
        context.route("**/*", gate)
        page = context.new_page()
        response = page.goto(PAGE, wait_until="domcontentloaded", timeout=45000)
        require(response is not None and response.status == 200 and page.url == PAGE,
                "exact official archive listing")
        page.get_by_role("heading", name="Hospitals data archives", exact=True).wait_for(timeout=45000)
        label = page.get_by_text(DATE_LABEL, exact=True)
        label.first.wait_for(state="visible", timeout=30000)
        require(label.count() == 1, "unique dated archive label")
        # Select only the smallest visible date-scoped container that has
        # a single actionable control or explicit ZIP link. Never select a
        # year collection, another edition, or an unscoped confirmation.
        locator = label.locator("xpath=ancestor-or-self::*[self::a or self::button or self::li or self::tr or self::div]")
        direct = []
        chosen = None
        for i in range(locator.count() - 1, -1, -1):
            item = locator.nth(i)
            if not item.is_visible():
                continue
            if item.get_by_text(DATE_LABEL, exact=True).count() > 1:
                continue
            info = item.evaluate("""e => ({text:e.innerText,urls:[...(e.matches('a[href]')?[e]:[]),...e.querySelectorAll('a[href]')].map(a=>a.href),dateLabels:(e.innerText.match(/\\d{1,2}\\s*\\/\\s*\\d{1,2}\\s*\\/\\s*\\d{4}/g)||[]).length})""")
            if info["dateLabels"] != 1 or "Download all 2026" in info["text"] or "Snapshot" in info["text"]:
                continue
            direct = [u for u in info["urls"] if urlsplit(u).path.lower().endswith(".zip")]
            if direct:
                return resolve_candidates(direct), "rendered_date_scoped_href"
            controls = item.locator("a,button,[role=button]").filter(visible=True)
            is_control = item.evaluate("e=>e.matches('a,button,[role=button]')")
            if is_control:
                chosen = item
                break
            if controls.count() == 1:
                chosen = controls.first
                break
        require(chosen is not None, "no unique date-scoped archive control")
        # A single date-specific UI action may show the publisher's
        # download notice. Any actual ZIP transfer remains intercepted.
        chosen.click(timeout=10000)
        if not observed:
            confirm = page.get_by_role("button", name="Yes, download", exact=True).filter(visible=True)
            if confirm.count() == 0:
                confirm = page.get_by_role("link", name="Yes, download", exact=True).filter(visible=True)
            confirm.first.wait_for(state="visible", timeout=10000)
            require(confirm.count() == 1, "unique visible publisher download confirmation")
            href = confirm.get_attribute("href")
            if href and urlsplit(urljoin(PAGE, href)).path.lower().endswith(".zip"):
                return resolve_candidates([href]), "publisher_confirmation_href"
            confirm.click(timeout=10000, no_wait_after=True)
        # Wait only for the intercepted download intent, never retry.
        for _ in range(30):
            if observed:
                break
            page.wait_for_timeout(100)
        url = resolve_candidates(observed)
        browser.close()
        return url, "intercepted_date_scoped_download_intent"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def acquire(url, path):
    require(official_url(url), "publisher URL boundary")
    req = Request(url, headers={"Accept": "application/zip,application/octet-stream",
                                "User-Agent": "FacilitySignal historical source qualification"})
    h = hashlib.sha256()
    size = 0
    with build_opener(NoRedirect()).open(req, timeout=120) as res, path.open("xb") as f:
        require(res.status == 200 and res.geturl() == url, "exact archive response")
        length = res.headers.get("Content-Length")
        require(length is None or (length.isdigit() and 0 < int(length) <= MAX_BYTES), "download bound")
        while chunk := res.read(1024 * 1024):
            size += len(chunk)
            require(size <= MAX_BYTES, "compressed archive bound")
            h.update(chunk)
            f.write(chunk)
        require(size > 0 and (length is None or size == int(length)), "complete archive transport")
        return {"url": url, "bytes": size, "sha256": h.hexdigest(),
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
                "etag": res.headers.get("ETag"), "last_modified": res.headers.get("Last-Modified")}


def safe_member(name):
    return (isinstance(name, str) and 0 < len(name) <= 240
            and re.fullmatch(r"[A-Za-z0-9 _.,()&+\-/'\[\]]+", name) is not None
            and not name.startswith("/") and all(x not in ("", ".", "..") for x in name.rstrip("/").split("/")))


def csv_shape(raw):
    # Never output row values or arbitrary strings from the first row.
    # Preserve exact header hash, field count and structural row counts.
    text = io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", errors="strict", newline="")
    reader = csv.reader(text, strict=True)
    first = next(reader, None)
    require(first is not None and 0 < len(first) <= MAX_CSV_COLUMNS, "CSV header bound")
    header_sha = hashlib.sha256(json.dumps(first, ensure_ascii=True, separators=(",", ":")).encode()).hexdigest()
    widths = Counter()
    nulls = Counter()
    rows = 0
    for row in reader:
        rows += 1
        require(rows <= MAX_CSV_ROWS and len(row) <= MAX_CSV_COLUMNS, "CSV row bound")
        widths[str(len(row))] += 1
        if len(row) == len(first):
            for i, cell in enumerate(row, 1):
                if not cell:
                    nulls[str(i)] += 1
    return {"header_fields": len(first), "header_sha256": header_sha, "rows_after_header": rows,
            "row_widths": dict(widths), "blank_cells_by_column": dict(nulls),
            "rectangular_rows": widths.get(str(len(first)), 0),
            "field_values_retained": False}


def inspect(path):
    with zipfile.ZipFile(path) as z:
        items = z.infolist()
        names = [v.filename for v in items]
        require(0 < len(items) <= MAX_MEMBERS and len(names) == len(set(names)), "archive member count")
        require(sum(v.file_size for v in items) <= MAX_EXPANDED, "expanded archive bound")
        require(all(safe_member(v.filename) and not v.flag_bits & 1 and
                    v.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and (v.external_attr >> 16) & 0o170000 != 0o120000 for v in items), "safe archive inventory")
        members = []
        manifests = []
        for v in sorted(items, key=lambda i: i.filename):
            if v.is_dir():
                continue
            raw = z.read(v)
            require(len(raw) == v.file_size, "member byte parity")
            suffix = Path(v.filename).suffix.lower()
            record = {"path": v.filename, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                      "extension": suffix}
            if "manifest" in Path(v.filename).stem.casefold():
                manifests.append(v.filename)
            if suffix == ".csv":
                record["csv_shape"] = csv_shape(raw)
            members.append(record)
        require(manifests, "changed-files archive must contain a publisher manifest")
        require(any(x["extension"] == ".csv" for x in members), "historical CSV inventory")
        return {"member_count": len(members), "expanded_bytes": sum(x["bytes"] for x in members),
                "members": members, "publisher_manifest_members": manifests,
                "csv_members": sum(x["extension"] == ".csv" for x in members),
                "row_values_retained": False, "historical_field_qualification": "pending",
                "manifest_semantic_qualification": "pending", "public_promotion": False}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit", type=Path, required=True)
    args = p.parse_args()
    stage = "preflight"
    try:
        require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT), "isolated fresh audit")
        register = json.loads((ROOT / "research/cms_hospital_historical_discovery_20261203.json").read_text())
        candidates = [x for x in register["editions"] if x["edition"] == EDITION]
        require(register["listing"] == PAGE and len(candidates) == 1
                and candidates[0]["collection_kind"] == "CHANGED_FILES_ARCHIVE"
                and candidates[0]["status"] == "DISCOVERED_OFFICIAL_LISTING_ONLY"
                and candidates[0]["zip_sha256"] is None, "prior discovery, no duplicate pinned acquisition")
        with tempfile.TemporaryDirectory(prefix="hospital-historic-") as td:
            stage = "official_rendered_url_discovery"
            url, method = discover()
            stage = "bounded_exact_archive_transport"
            path = Path(td) / "source.zip"
            meta = acquire(url, path)
            stage = "member_inventory_and_shape"
            inventory = inspect(path)
        result = {"status": "HISTORICAL_ARCHIVE_STRUCTURAL_QUALIFICATION",
                  "edition": EDITION, "collection_kind": "CHANGED_FILES_ARCHIVE", "listing": PAGE,
                  "resolution": method, "source": meta, "inventory": inventory,
                  "publisher_downloads": 1, "raw_archive_retained": False, "azure_writes": 0,
                  "public_promotion": False, "native_live_acceptance": False}
        with args.audit.open("x") as f:
            json.dump(result, f, sort_keys=True, indent=2)
            f.write("\n")
        print("FACILITYSIGNAL_HOSPITAL_HISTORICAL_ARCHIVE", json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        import traceback
        trace = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                 for f in traceback.extract_tb(exc.__traceback__)[-7:]]
        p.exit(1, "Historical hospital archive stopped; " + json.dumps({"stage": stage, "type": type(exc).__name__,
               "http_status": getattr(exc, "code", None), "locations": trace}) + "; no source rows emitted.\n")


if __name__ == "__main__":
    main()
