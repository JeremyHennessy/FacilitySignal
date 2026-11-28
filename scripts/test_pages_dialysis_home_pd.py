"""Exercise inert production path and explicitly synthetic display on local Pages.

Synthetic token assignments are never written to disk or represented as evidence.
Only the generic card/caveat, without any facility name or ID, is screenshotted.
"""
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import re
from pathlib import Path
from threading import Thread
from time import sleep
from urllib.parse import urlencode

from playwright.sync_api import expect, sync_playwright

ROOT = Path(os.environ.get("FS_HOME_PD_TEST_ROOT", Path(__file__).resolve().parents[1])).resolve()
JS = (ROOT/"web/pages.js").read_text()
PIN = re.compile(r'^const dialysisHomePdPin=(null|"[0-9a-f]{64}");$', re.MULTILINE)
assert len(PIN.findall(JS)) == 1 and JS.count("const dialysisHomePdPin=") == 1, "Expected exactly one literal null or SHA-256 pin"
BASE = (ROOT/"web/dialysis-service-evidence.json").read_bytes()
DIRECTORY = (ROOT/"web/public-directory/dialysis.json").read_bytes()
P = json.loads(BASE)
ROWS = json.loads(DIRECTORY)["records"]
BY_ID = {r["ccn"]: r for r in ROWS}
IDS = sorted(P["records"])
LINKED, UNAVAILABLE = BY_ID[IDS[0]], BY_ID[IDS[-1]]
UNLINKED = next(r for r in ROWS if r["ccn"] not in P["records"])
HOME = "sp_home_trng_sprt_pd_sw"
SELECTOR = f'[data-field="{HOME}"]'
ERROR = "Home peritoneal dialysis evidence could not be loaded; no service status inferred."
CMS = "https://data.cms.gov/provider-characteristics/hospitals-and-other-facilities/provider-of-services-file-internet-quality-improvement-and-evaluation-system"
ENDPOINT = "**/web/dialysis-home-pd-evidence.json?*"
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp"))/"dialysis-home-pd-synthetic"
OUT.mkdir(exist_ok=True)


def fake_payload():
    records = dict(zip(IDS, ["reported_yes"]*981+["reported_no"]*1197+["not_available"]*16, strict=True))
    return {"format_version": 1, "api_version": "8b2c0a70-7e47-4b0f-a592-e51eb315cead", "registry": "iqies",
            "period": P["period"], "field": HOME, "source_sha256": P["source_sha256"], "dictionary_sha256": P["dictionary_sha256"],
            "public_dialysis_sha256": sha256(DIRECTORY).hexdigest(), "approved_evidence_sha256": sha256(BASE).hexdigest(), "records": records}


def setup(browser, width, release=None, transmitted=None, status=200):
    page = browser.new_page(viewport={"width":width,"height":900})
    hits, errors = [], []
    page.on("request", lambda req: hits.append(req.url) if "/web/dialysis-home-pd-evidence.json?" in req.url else None)
    page.on("pageerror", lambda err: errors.append(str(err)))
    raw = json.dumps(release).encode() if release is not None else None
    literal = json.dumps(sha256(raw).hexdigest()) if raw is not None else "null"
    test_js = PIN.sub(f"const dialysisHomePdPin={literal};", JS)
    page.route("**/web/pages.js?*", lambda route: route.fulfill(content_type="text/javascript", body=test_js))
    if raw is not None:
        page.route(ENDPOINT, lambda route: route.fulfill(status=status, content_type="application/json",
            body=raw if transmitted is None else transmitted))
    return page, hits, errors


def profile(page, url, row, section="services", **changes):
    page.goto(url+"#detail?"+urlencode({"source": "dialysis", "id": row["ccn"], "state": row["state"], "section": section, **changes}))


class QuietHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/web/dialysis-home-pd-evidence.json?v="):
            sleep(3)
            try:
                self.send_error(404)
            except (BrokenPipeError, ConnectionResetError):
                pass
            return
        super().do_GET()

    def log_message(self, *args):
        pass


with ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=str(ROOT))) as server:
    Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as w:
        b = w.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            page, hits, errors = setup(b, width)
            profile(page, url, LINKED)
            expect(page.locator(".dialysis-profile")).to_have_attribute("data-evidence", "corroborated")
            assert not hits and not errors and page.locator(SELECTOR).count() == 0 and page.get_by_text(ERROR, exact=True).count()==0
            page.close()

            page, hits, errors = setup(b, width, fake_payload())
            profile(page, url, LINKED)
            expect(page.locator(SELECTOR+" dd")).to_have_text("Reported yes")
            expect(page.locator(".dialysis-home-pd-scope")).to_contain_text("does not confirm current availability.")
            expect(page.locator(".dialysis-home-pd-scope")).to_contain_text("separate from in-center peritoneal dialysis and onsite home training")
            expect(page.get_by_role("link",name="CMS iQIES source and release information")).to_have_attribute("href",CMS)
            assert page.locator('[data-field="prtnl_dlys_srvc_sw"]').count()==1 and page.locator('[data-field="home_trng_sprt_only_srvc_sw"]').count()==1
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.locator(".dialysis-profile-grid").screenshot(path=str(OUT/f"{width}-generic-synthetic-grid.png"))
            page.locator(".dialysis-home-pd-scope").screenshot(path=str(OUT/f"{width}-generic-synthetic-note.png"))
            page.reload()
            expect(page.locator(SELECTOR+" dd")).to_have_text("Reported yes")
            profile(page, url, UNAVAILABLE, "summary")
            expect(page.locator(SELECTOR+" dd")).to_have_text("Not available")
            assert page.get_by_text(ERROR, exact=True).count()==0
            profile(page, url, BY_ID[IDS[981]])
            expect(page.locator(SELECTOR+" dd")).to_have_text("Reported no")
            page.go_back()
            expect(page.locator(SELECTOR+" dd")).to_have_text("Not available")
            page.go_forward()
            expect(page.locator(SELECTOR+" dd")).to_have_text("Reported no")
            before=len(hits)
            profile(page, url, UNLINKED)
            expect(page.locator(".dialysis-profile")).to_have_attribute("data-evidence", "unlinked")
            assert len(hits)==before and page.locator(SELECTOR).count()==0 and page.get_by_text(ERROR, exact=True).count()==0
            profile(page, url, LINKED, state="AK" if LINKED["state"]!="AK" else "NY")
            expect(page.get_by_text("No matching source record returned.")).to_be_visible()
            assert len(hits)==before and not errors
            page.close()

        for case in ("checksum", "404", "period", "metadata", "outside", "token", "count"):
            x = fake_payload()
            if case=="period":x["period"]="2026"
            if case=="metadata":x["approved_evidence_sha256"]="f"*64
            if case=="outside":x["records"][UNLINKED["ccn"]]=x["records"].pop(LINKED["ccn"])
            if case=="token":x["records"][LINKED["ccn"]]="blank"
            if case=="count":x["records"][LINKED["ccn"]]="reported_no"
            page, hits, errors = setup(b, 390, x, "{}" if case=="checksum" else None, 404 if case=="404" else 200)
            with page.expect_response(lambda response: "/web/dialysis-home-pd-evidence.json?" in response.url):
                profile(page, url, LINKED)
            expect(page.locator(".dialysis-profile[data-evidence=corroborated]")).to_have_attribute("data-home-pd", "unavailable")
            expect(page.locator(SELECTOR)).to_have_count(0)
            expect(page.get_by_text(ERROR, exact=True)).to_be_visible()
            assert hits and not errors
            page.close()

        # An optional fetch is never on the existing profile's critical path.
        page, hits, errors = setup(b, 390, fake_payload())
        page.route(ENDPOINT, lambda route: route.continue_())  # Real delayed response from inert loopback.
        profile(page, url, LINKED)
        expect(page.locator(".dialysis-profile")).to_have_attribute("data-evidence", "corroborated")
        expect(page.locator(".dialysis-profile")).to_have_attribute("data-home-pd", "loading")
        expect(page.locator(".dialysis-profile")).to_have_attribute("data-home-pd", "unavailable")
        expect(page.locator(SELECTOR)).to_have_count(0)
        expect(page.get_by_text(ERROR, exact=True)).to_be_visible()
        assert hits and not errors
        profile(page, url, LINKED, "summary")
        expect(page.locator(".dialysis-profile")).to_have_attribute("data-home-pd", "loading")
        profile(page, url, UNLINKED)
        expect(page.locator(".dialysis-profile")).to_have_attribute("data-evidence", "unlinked")
        page.wait_for_timeout(1900)  # Let the superseded lookup's timeout expire.
        expect(page.get_by_text(ERROR, exact=True)).to_have_count(0)
        expect(page.locator(SELECTOR)).to_have_count(0)
        assert not errors
        page.close()
        b.close()
    server.shutdown()
print("DIALYSIS_HOME_PD_SYNTHETIC_BROWSER_PASS")
