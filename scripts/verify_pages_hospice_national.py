"""Verify actual hash-pinned national hospice profiles (local, or ordinary Pages URL)."""
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
from threading import Thread
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PACK = "web/hospice-service-zip-counts.json"
DIRECTORY = "web/public-directory/hospice.json"
ASSETS = {p: sha256((ROOT / p).read_bytes()).hexdigest()
          for p in ("index.html", "web/pages.js", "web/pages.css", PACK, DIRECTORY)}
DATA = json.loads((ROOT / PACK).read_bytes())
ROWS = json.loads((ROOT / DIRECTORY).read_bytes())["records"]
POS = next(r for r in ROWS if r["ccn"] != "001500" and r["ccn"] in DATA["records"])
UNKNOWN = next(r for r in ROWS if r["ccn"] not in DATA["records"])
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "hospice-national-zip-exact"
OUT.mkdir(exist_ok=True)
PANEL = ".hospice-national-zip"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


@contextmanager
def entry(live):
    if live:
        yield "https://jeremyhennessy.github.io/FacilitySignal/"
        return
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/"
        finally:
            server.shutdown()


def profile(base, row, section="services"):
    return base + "#detail?" + urlencode({
        "source": "hospice", "id": row["ccn"], "state": row["state"], "section": section})


def verify():
    assert ASSETS[PACK] == "f3edf9398732d0a1b983fe51663c13a50f7e0d3e31b2ab491d63e6b747531e1d"
    assert DATA["public_hospice_directory_sha256"] == ASSETS[DIRECTORY]
    with entry("--live" in sys.argv) as base, sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in (390, 768, 1024, 1440):
            page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
            response, requests, errors = [], [], []
            page.on("response", lambda res: response.append(res))
            page.on("request", lambda req: requests.append(req.url))
            page.on("pageerror", lambda err: errors.append(str(err)))
            start = base + ("?utm_source=chatgpt.com" if width in (390, 1024) else "")
            page.goto(profile(start, POS, "summary"))
            expect(page.get_by_role("heading", name="Provider identity")).to_be_visible()
            assert not any(PACK in u for u in requests)
            page.get_by_role("link", name="Services & capacity", exact=True).click()
            panel = page.locator(PANEL)
            expect(panel).to_have_attribute("data-evidence", "reported")
            expect(panel.locator("dd")).to_have_text(f'{DATA["records"][POS["ccn"]]:,}')
            for path, digest in ASSETS.items():
                query = "?v=" + digest[:16] if path in ("web/pages.js", "web/pages.css", PACK) else ""
                url = start if path == "index.html" else base + path + query
                hits = [res for res in response if res.url == url and res.ok]
                assert hits and sha256(hits[-1].body()).hexdigest() == digest, path
            assert re.search(r"\b[0-9]{5}\b", panel.inner_text()) is None
            expect(panel.get_by_role("link", name="CMS Hospice ZIP Data")).to_have_attribute(
                "href", "https://data.cms.gov/provider-data/dataset/95rg-2usp")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
            panel.screenshot(path=str(OUT / f"{width}-reported.png"))
            page.go_back()
            expect(page.get_by_role("heading", name="Provider identity")).to_be_visible()
            expect(panel).to_have_count(0)
            page.go_forward()
            expect(panel).to_have_attribute("data-evidence", "reported")
            page.reload()
            expect(panel.locator("dd")).to_have_text(f'{DATA["records"][POS["ccn"]]:,}')
            page.goto(profile(start, UNKNOWN))
            expect(panel).to_have_attribute("data-evidence", "unknown")
            expect(panel.get_by_text("This does not mean zero ZIPs served.", exact=False)).to_be_visible()
            expect(panel.locator("dd")).to_have_count(0)
            panel.screenshot(path=str(OUT / f"{width}-unknown.png"))
            assert not errors and all(urlsplit(url).netloc == urlsplit(base).netloc for url in requests)
            page.close()
        browser.close()
    print("HOSPICE_NATIONAL_ZIP_COUNT_EXACT_BROWSER_PASS", "live" if "--live" in sys.argv else "local")
    print(f"Matched fixture {POS['ccn']} {POS['state']} count {DATA['records'][POS['ccn']]}; unmatched fixture {UNKNOWN['ccn']} {UNKNOWN['state']}")


if __name__ == "__main__":
    verify()
