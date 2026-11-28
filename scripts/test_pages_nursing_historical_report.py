"""Verify the exact skilled nursing FY2024 report handoff and source boundaries."""
import argparse
import json
import os
from functools import partial
from hashlib import sha256
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

from test_pages_hospital_historical_report import (
    ARTICLE, ASSETS, PANEL, ROOT, UNAVAILABLE, WIDTHS, Quiet, assert_response, profile
)

PACK = "web/hcris-capacity/snf.json"
DIRECTORY = "web/public-directory/nursing.json"
PINS = {
    PACK: "fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f",
    DIRECTORY: "36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce",
}
HOSPITAL_PACK = "web/hcris-capacity/hospital.json"
HOSPITAL_PIN = "48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5"
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "nursing-exact-historical-report"


def retained(path):
    raw = (ROOT / path).read_bytes()
    assert sha256(raw).hexdigest() == PINS[path]
    return json.loads(raw)


def run(base, local):
    rows = retained(PACK)["records"]
    older = next(r for r in rows if r["report_key"] == "1381747")
    newer = next(r for r in rows if r["report_key"] == "1423372")
    assert len(rows) == 13408
    assert {(r["ccn"], r["state"]) for r in (older, newer)} == {("105402", "FL")}
    assert {r["report_key"] for r in rows if (r["ccn"], r["state"]) == ("105402", "FL")} == {"1381747", "1423372"}
    assert older["measures"] == {"available_bed_days": 12696, "available_beds_at_period_end": 138}
    assert newer["measures"] == {"available_bed_days": 50874, "available_beds_at_period_end": 139}
    directory = {r["ccn"]: r for r in retained(DIRECTORY)["records"]}
    name = directory[older["ccn"]]["name"]
    missing = next(r for r in rows if all(v is None for v in r["measures"].values()))
    foreign = next(r for r in rows if r["ccn"] != older["ccn"] and r["state"] == older["state"])
    exact_identity = {"source": "nursing", "id": older["ccn"], "state": older["state"]}
    context = "#facilities?" + urlencode({"source": "nursing", "state": older["state"], "page": 2})
    detail = {**exact_identity, "return": context, "section": "services"}
    route = {**detail, "report": older["report_key"]}
    snf_pack_url = base + PACK + "?v=" + PINS[PACK][:16]

    def assert_selected(page, r):
        panel = page.locator(PANEL)
        expect(panel).to_have_attribute("data-evidence", "qualified")
        expect(panel).to_have_attribute("data-form", "snf")
        expect(panel).to_have_attribute("data-reports", "1")
        expect(panel.locator(ARTICLE)).to_have_count(1)
        item = panel.locator(ARTICLE)
        expect(item).to_have_attribute("data-report-key", r["report_key"])
        heading = item.get_by_role("heading", name=f'Fiscal period {r["period_begin"]} – {r["period_end"]}', exact=True)
        expect(heading).to_be_focused()
        assert heading.evaluate("(e)=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}")
        for field, value in r["measures"].items():
            field_node = item.locator(f'[data-field="{field}"]')
            expect(field_node.locator("dd")).to_have_text("Not reported" if value is None else f"{value:,}")
            expect(field_node).to_have_attribute("data-state", "missing" if value is None else "reported_zero" if value == 0 else "reported_positive")
        expect(panel.get_by_role("link", name="Official CMS cost-report data", exact=True)).to_have_attribute(
            "href", "https://data.cms.gov/provider-compliance/cost-reports/skilled-nursing-facility-cost-report")
        expect(panel.get_by_text("current certified beds are not inferred from these reports", exact=False)).to_be_visible()
        expect(panel.get_by_role("button", name="Bookmark this report", exact=True)).to_be_visible()
        expect(page.get_by_text("Reported capacity and service evidence", exact=True)).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        return panel

    def assert_unavailable(page):
        expect(page.get_by_text(UNAVAILABLE, exact=True)).to_be_visible()
        expect(page.locator(ARTICLE)).to_have_count(0)
        expect(page.get_by_text("Reported capacity and service evidence", exact=True)).to_have_count(0)
        expect(page.locator(".historical-report-bookmark-controls")).to_have_count(0)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in WIDTHS:
            page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
            errors, observed, request_urls, external = [], [], [], []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("request", lambda r: request_urls.append(r.url))
            page.on("response", lambda r: observed.append(r))
            if local:
                def gate(r):
                    if urlsplit(r.request.url).netloc == urlsplit(base).netloc:
                        r.continue_()
                    else:
                        external.append(r.request.url)
                        r.abort()
                page.route("**/*", gate)

            # Ordinary and ChatGPT UTM entry; preserve exact directory return and browser history.
            for query in ("", "?utm_source=chatgpt.com"):
                observed.clear()
                entry = base + query
                page.goto(entry + profile({**exact_identity, "return": context}))
                expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()
                expect(page.locator(ARTICLE)).to_have_count(0)
                page.get_by_role("link", name="Historical FY2024 cost-report capacity", exact=True).click()
                expect(page.locator(ARTICLE)).to_have_count(2)
                for path, digest in ASSETS.items():
                    expected = entry if path == "index.html" else base + path + "?v=" + digest[:16]
                    assert_response(observed, expected, digest)
                assert_response(observed, base + DIRECTORY, PINS[DIRECTORY])
                assert_response(observed, snf_pack_url, PINS[PACK])
                link = page.get_by_role("link", name="Open exact report for 2023-10-01 to 2023-12-31", exact=True)
                assert parse_qs(link.get_attribute("href").split("?", 1)[1]) == {k: [v] for k, v in route.items()}
                if not query:
                    link.locator("xpath=ancestor::article").screenshot(path=str(OUT / f"{width}-nursing-report-link.png"))
                link.press("Enter")
                panel = assert_selected(page, older)
                if not query:
                    panel.screenshot(path=str(OUT / f"{width}-nursing-report-exact.png"))
                    page.screenshot(path=str(OUT / f"{width}-nursing-report-full.png"), full_page=True)
                page.reload()
                assert_selected(page, older)
                page.go_back()
                expect(page.locator(ARTICLE)).to_have_count(2)
                page.go_forward()
                panel = assert_selected(page, older)
                panel.get_by_role("link", name="View all qualified reports for this skilled nursing facility", exact=True).click()
                expect(page.locator(ARTICLE)).to_have_count(2)
                page.get_by_role("link", name="Back to results", exact=True).click()
                assert urlsplit(page.url).fragment == context[1:]

            assert not any(HOSPITAL_PACK in r for r in request_urls), "Nursing journeys must not load the hospital report pack"
            if width == 390:
                page.goto(base + profile({**route, "report": newer["report_key"]}))
                assert_selected(page, newer)
                page.goto(base + profile({**route, "id": missing["ccn"], "state": missing["state"], "report": missing["report_key"]}))
                assert_selected(page, missing)
                for override in (
                    {"report": foreign["report_key"]}, {"report": "0"}, {"state": "NY"}, {"state": ""},
                    {"source": "hospital"}, {"source": "dialysis"}, {"section": "compliance"},
                    {"report": "1e5"}, {"report": ""}, {"report_pack": HOSPITAL_PIN}, {"report_pack": "0" * 64},
                    {"return": "#saved-portfolio?reports=1"},
                ):
                    page.goto(base + profile({**route, **override}))
                    assert_unavailable(page)
                page.goto(base + profile(route) + "&report=" + newer["report_key"])
                assert_unavailable(page)
                if local:
                    pattern = "**/" + PACK + "?*"
                    for code in (200, 404):
                        page.route(pattern, lambda r: r.fulfill(status=code, content_type="application/json", body="{}"))
                        page.goto(base + profile(route))
                        assert_unavailable(page)
                        page.unroute(pattern)
                # An ordinary nursing compliance page is still accessible and never displays a cost-report article.
                page.goto(base + profile({**exact_identity, "section": "compliance"}))
                expect(page.get_by_role("heading", name="Nursing home compliance evidence", exact=True)).to_be_visible()
                expect(page.locator(ARTICLE)).to_have_count(0)
            assert not errors and not external, (width, errors, external)
            page.close()
        browser.close()
    print("NURSING_EXACT_HISTORICAL_REPORT_BROWSER_PASS", json.dumps(ASSETS), flush=True)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Use the ordinary production GitHub Pages URL")
    mode.add_argument("--base", help="Override ordinary deployed URL (default: loopback candidate)")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.live or args.base:
        base = args.base or "https://jeremyhennessy.github.io/FacilitySignal/"
        return run(base.rstrip("/") + "/", False)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/", True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
