"""Check exact hospital HCRIS report links through the application entry point."""
import argparse
import json
import os
from collections import defaultdict
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PACK = "web/hcris-capacity/hospital.json"
DIRECTORY = "web/public-directory/hospital.json"
WIDTHS = (390, 768, 1024, 1440)
PANEL = ".historical-capacity-profile"
ARTICLE = ".historical-capacity-report"
UNAVAILABLE = "Requested historical report unavailable. No substitute report or values shown."
PINS = {
    PACK: "48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5",
    DIRECTORY: "222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a",
}
ASSETS = {k: sha256((ROOT / k).read_bytes()).hexdigest()
          for k in ("index.html", "web/pages.js", "web/pages.css")}


def blob(path):
    raw = (ROOT / path).read_bytes()
    if path in PINS:
        assert sha256(raw).hexdigest() == PINS[path]
    return json.loads(raw)


def profile(params):
    return "#detail?" + urlencode(params)


def assert_response(responses, url, digest):
    observed = [r for r in responses if r.ok and r.url == url]
    assert observed and sha256(observed[-1].body()).hexdigest() == digest, url


def run(base, out, local):
    pack = blob(PACK)["records"]
    by_provider = defaultdict(list)
    for row in pack:
        by_provider[(row["ccn"], row["state"])].append(row)
    _, reports = next((key, sorted(rows, key=lambda r: r["period_begin"])) for key, rows in by_provider.items()
                      if len(rows) == 2 and all(r["measures"]["available_beds_at_period_end"] is not None for r in rows)
                      and rows[0]["measures"] != rows[1]["measures"])
    older, newer = reports
    ccn, state = older["ccn"], older["state"]
    directory = {(r["ccn"], r["state"]): r for r in blob(DIRECTORY)["records"]}
    name = directory[(ccn, state)]["name"]
    ret = "#facilities?" + urlencode({"source": "hospital", "state": state})
    route = {"source": "hospital", "id": ccn, "state": state, "section": "services", "return": ret}
    exact = {**route, "report": older["report_key"]}
    pack_url = base + PACK + "?v=" + PINS[PACK][:16]
    label = "Open exact report for " + older["period_begin"] + " to " + older["period_end"]

    def assert_exact(page, selected):
        panel = page.locator(PANEL)
        expect(panel).to_have_attribute("data-evidence", "qualified")
        expect(panel).to_have_attribute("data-reports", "1")
        expect(page.locator(ARTICLE)).to_have_count(1)
        entry = panel.locator(ARTICLE)
        expect(entry).to_have_attribute("data-report-key", selected["report_key"])
        heading = entry.get_by_role("heading", name="Fiscal period " + selected["period_begin"]
                                                    + " – " + selected["period_end"], exact=True)
        expect(heading).to_be_focused()
        assert heading.evaluate("(e)=>{const r=e.getBoundingClientRect();return r.top>=0&&r.bottom<=innerHeight}")
        value = selected["measures"]["available_beds_at_period_end"]
        cell = entry.locator('[data-field="available_beds_at_period_end"]')
        expect(cell.locator("dd")).to_have_text("Not reported" if value is None else f"{value:,}")
        expect(cell).to_have_attribute("data-state", "missing" if value is None else "reported_zero" if value == 0 else "reported_positive")
        assert "not inferred from these reports" in panel.inner_text()
        expect(page.get_by_text("Reported capacity and service evidence", exact=True)).to_have_count(0)
        expect(panel.get_by_role("link", name="Official CMS cost-report data", exact=True)).to_have_attribute(
            "href", "https://data.cms.gov/provider-compliance/cost-reports/hospital-provider-cost-report")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        return panel

    def assert_unavailable(page):
        expect(page.get_by_text(UNAVAILABLE, exact=True)).to_be_visible()
        expect(page.locator(ARTICLE)).to_have_count(0)
        expect(page.get_by_text("Reported capacity and service evidence", exact=True)).to_have_count(0)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in WIDTHS:
            page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
            errors, responses, blocked = [], [], []

            def gate(handler):
                if urlsplit(handler.request.url).netloc == urlsplit(base).netloc:
                    handler.continue_()
                else:
                    blocked.append(handler.request.url)
                    handler.abort()

            if local:
                page.route("**/*", gate)
            page.on("response", lambda response: responses.append(response))
            page.on("pageerror", lambda error: errors.append(str(error)))
            for query in ("", "?utm_source=chatgpt.com"):
                entry = base + query
                responses.clear()
                page.goto(entry + profile(route))
                expect(page.get_by_role("heading", name=name, exact=True)).to_be_visible()
                expect(page.locator(ARTICLE)).to_have_count(2)
                assert_response(responses, entry, ASSETS["index.html"])
                for path in ("web/pages.js", "web/pages.css"):
                    assert_response(responses, base + path + "?v=" + ASSETS[path][:16], ASSETS[path])
                assert_response(responses, pack_url, PINS[PACK])
                assert_response(responses, base + DIRECTORY, PINS[DIRECTORY])
                link = page.get_by_role("link", name=label, exact=True)
                href = link.get_attribute("href")
                assert parse_qs(href.split("?", 1)[1]) == {k: [v] for k, v in exact.items()}, href
                if not query:
                    link.locator("xpath=ancestor::article").screenshot(path=str(out / f"{width}-report-link.png"))
                link.press("Enter")
                panel = assert_exact(page, older)
                if not query:
                    panel.screenshot(path=str(out / f"{width}-exact-report.png"))
                    page.screenshot(path=str(out / f"{width}-exact-report-full.png"), full_page=True)
                page.reload()
                assert_exact(page, older)
                page.go_back()
                expect(page.locator(ARTICLE)).to_have_count(2)
                page.go_forward()
                panel = assert_exact(page, older)
                panel.get_by_role("link", name="View all qualified reports for this hospital", exact=True).click()
                expect(page.locator(ARTICLE)).to_have_count(2)
                page.get_by_role("link", name="Back to results", exact=True).click()
                assert urlsplit(page.url).fragment == ret[1:]

            if width == 390:
                absent = next(iter(sorted(set(str(n) for n in range(1, 20)) - {r["report_key"] for r in pack})))
                foreign = next(r for r in pack if r["ccn"] != ccn and r["state"] == state)
                wrong_state = "NY" if state != "NY" else "CA"
                for override in ({"report": absent}, {"report": foreign["report_key"]}, {"state": wrong_state},
                                 {"state": ""}, {"source": "nursing"}, {"section": "summary"},
                                 {"report": ""}, {"report": "1e5"}, {"report": "0" + older["report_key"]}):
                    page.goto(base + profile({**exact, **override}))
                    assert_unavailable(page)
                page.goto(base + profile(exact) + "&report=" + newer["report_key"])
                assert_unavailable(page)
                page.goto(base + profile(exact) + "&id=" + exact["id"])
                assert_unavailable(page)
                if local:
                    for status, body in ((200, "{}"), (404, "Not found")):
                        pattern = "**/" + PACK + "?*"
                        page.route(pattern, lambda r: r.fulfill(status=status, content_type="application/json", body=body))
                        # A direct reload also exercises the source checks for a cold restored/bookmarked hash.
                        page.goto(base + profile(exact))
                        assert_unavailable(page)
                        page.unroute(pattern)
                missing = next(r for r in pack if r["measures"]["available_beds_at_period_end"] is None)
                page.goto(base + profile({**exact, "id": missing["ccn"], "state": missing["state"], "report": missing["report_key"]}))
                assert_exact(page, missing)
                page.goto(base + profile({"source": "hospital", "id": ccn, "state": state}))
                expect(page.get_by_role("heading", name="Provider identity", exact=True)).to_be_visible()
                expect(page.locator(ARTICLE)).to_have_count(0)
                snf = blob("web/hcris-capacity/snf.json")["records"][0]
                page.goto(base + profile({"source": "nursing", "id": snf["ccn"], "state": snf["state"], "section": "services"}))
                expect(page.locator(ARTICLE).first).to_be_visible()
                expect(page.get_by_role("link", name="Open exact report", exact=False).first).to_be_visible()
                expect(page.get_by_role("button", name="Bookmark this report", exact=True)).to_have_count(0)
            assert not errors and not blocked, (width, errors, blocked)
            page.close()
        browser.close()
    print("HOSPITAL_EXACT_HISTORICAL_REPORT_BROWSER_PASS", json.dumps(ASSETS), flush=True)


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", help="Exact public release URL (default: serve this candidate on loopback)")
    args = parser.parse_args()
    out = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "hospital-historical-report"
    out.mkdir(parents=True, exist_ok=True)
    if args.base:
        return run(args.base.rstrip("/") + "/", out, False)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/", out, True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
