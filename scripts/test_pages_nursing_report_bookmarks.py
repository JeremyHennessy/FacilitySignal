"""Exercise version-pinned skilled nursing report bookmarks and legacy isolation."""
import argparse
import json
import os
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from test_pages_hospital_historical_report import ASSETS, ROOT, WIDTHS, Quiet, assert_response, profile
from test_pages_hospital_report_bookmarks import CONTROLS, LEGACY, LIST, PORTFOLIO, STORE, exact, get, label, put, unavailable
from test_pages_nursing_historical_report import DIRECTORY, HOSPITAL_PIN, PACK, PINS, retained

NURSING_STORE = "facilitysignal.public.nursing-report-bookmarks.v1"
HOSPITAL = f'{LIST} [data-source="hospital"]'
NURSING = f'{LIST} [data-source="nursing"]'
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "nursing-report-bookmarks"


def record(s, r, pin):
    return {"source": s, "ccn": r["ccn"], "state": r["state"], "report_key": r["report_key"], "pack": pin}


def route(s, r):
    return {"source": s, "id": r["ccn"], "state": r["state"], "section": "services", "report": r["report_key"]}


def run(base, local):
    data = retained(PACK)["records"]
    older = next(r for r in data if r["report_key"] == "1381747")
    newer = next(r for r in data if r["report_key"] == "1423372")
    blank = next(r for r in data if all(v is None for v in r["measures"].values()))
    assert {(r["ccn"], r["state"]) for r in (older, newer)} == {("105402", "FL")}
    hospital = json.loads((ROOT / "web/hcris-capacity/hospital.json").read_bytes())["records"][0]
    hospital_record = record("hospital", hospital, HOSPITAL_PIN)
    legacy_pack = retained(DIRECTORY)
    legacy_source = next(r for r in legacy_pack["records"] if r["ccn"] == older["ccn"] and r["state"] == older["state"])
    legacy = [{"source": "nursing", "ccn": older["ccn"], "state": older["state"],
               "name": legacy_source["name"], "release": legacy_pack["release"]}]
    make = lambda row: record("nursing", row, PINS[PACK])
    detail = lambda row: route("nursing", row)
    stale = "0" * 64
    pinned = {**detail(older), "report_pack": PINS[PACK], "return": PORTFOLIO}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in WIDTHS:
            entry = base + ("?utm_source=chatgpt.com" if width in (390, 1024) else "")
            page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
            responses, requests, errors, external = [], [], [], []
            page.on("response", lambda r: responses.append(r))
            page.on("request", lambda r: requests.append(r.url))
            page.on("pageerror", lambda e: errors.append(str(e)))
            if local:
                def gate(r):
                    if urlsplit(r.request.url).netloc == urlsplit(base).netloc:
                        r.continue_()
                    else:
                        external.append(r.request.url)
                        r.abort()
                page.route("**/*", gate)

            page.goto(entry + profile(detail(older)))
            exact(page, older)
            for path, digest in ASSETS.items():
                assert_response(responses, entry if path == "index.html" else base + path + "?v=" + digest[:16], digest)
            assert_response(responses, base + PACK + "?v=" + PINS[PACK][:16], PINS[PACK])
            assert_response(responses, base + DIRECTORY, PINS[DIRECTORY])
            put(page, STORE, [hospital_record])
            put(page, LEGACY, legacy)
            hospital_before, facility_before = get(page, STORE), get(page, LEGACY)
            assert get(page, NURSING_STORE) is None
            page.screenshot(path=str(OUT / f"{width}-nursing-bookmark-ready-full.png"), full_page=True)
            page.get_by_role("button", name="Bookmark this report", exact=True).press("Enter")
            expect(page.get_by_role("button", name="Report bookmarked", exact=True)).to_be_disabled()
            assert json.loads(get(page, NURSING_STORE)) == [make(older)]
            page.locator(CONTROLS).screenshot(path=str(OUT / f"{width}-nursing-bookmark-control.png"))
            page.reload()
            exact(page, older)
            expect(page.get_by_role("button", name="Report bookmarked", exact=True)).to_be_disabled()
            for row in (newer, blank):
                page.goto(entry + profile(detail(row)))
                exact(page, row)
                page.get_by_role("button", name="Bookmark this report", exact=True).click()
            assert json.loads(get(page, NURSING_STORE)) == [make(r) for r in (older, newer, blank)]
            requests.clear()
            page.get_by_role("link", name="Open report bookmarks", exact=True).click()
            panel, hospital_group, nursing_group = page.locator(LIST), page.locator(HOSPITAL), page.locator(NURSING)
            expect(panel).to_have_js_property("open", True)
            expect(hospital_group.get_by_role("link", name=label(hospital), exact=True)).to_be_visible()
            expect(nursing_group.get_by_role("link", name=label(older), exact=True)).to_be_visible()
            expect(nursing_group.get_by_role("link", name=label(newer), exact=True)).to_be_visible()
            assert not any("hcris-capacity/" in u for u in requests)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            panel.screenshot(path=str(OUT / f"{width}-both-bookmark-groups.png"))
            page.screenshot(path=str(OUT / f"{width}-bookmark-portfolio-full.png"), full_page=True)
            for row in (older, newer, blank):
                anchor = nursing_group.get_by_role("link", name=label(row), exact=True)
                query = parse_qs(anchor.get_attribute("href").split("?", 1)[1])
                assert query == {k: [v] for k, v in {**detail(row), "report_pack": PINS[PACK], "return": PORTFOLIO}.items()}
                anchor.click()
                exact(page, row)
                expect(page.get_by_role("button", name="Report bookmarked", exact=True)).to_be_disabled()
                page.go_back()
                expect(panel).to_have_js_property("open", True)
                page.go_forward()
                exact(page, row)
                page.get_by_role("link", name="Back to report bookmarks", exact=True).click()
                expect(panel).to_have_js_property("open", True)
            nurse_index = nursing_group.get_by_role("button", name="Remove bookmark for " + label(newer), exact=True)
            nurse_index.click()
            expect(nursing_group.get_by_role("link", name=label(newer), exact=True)).to_have_count(0)
            assert json.loads(get(page, NURSING_STORE)) == [make(older), make(blank)]
            assert get(page, STORE) == hospital_before and get(page, LEGACY) == facility_before

            if width == 390:
                hospital_group.get_by_role("link", name=label(hospital), exact=True).click()
                exact(page, hospital)
                page.get_by_role("link", name="Back to report bookmarks", exact=True).click()
                for change in ({"report_pack": HOSPITAL_PIN}, {"report_pack": stale}, {"state": "NY"}, {"source": "hospital"},
                               {"report": "0"}, {"section": "summary"}):
                    page.goto(entry + profile({**pinned, **change}))
                    unavailable(page)
                page.goto(entry + profile(pinned) + "&report_pack=" + PINS[PACK])
                unavailable(page)
                if local:
                    pattern = "**/" + PACK + "?*"
                    page.route(pattern, lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    page.goto(entry + profile(pinned))
                    unavailable(page)
                    page.unroute(pattern)
                page.goto(entry + PORTFOLIO)
                put(page, NURSING_STORE, [record("nursing", older, stale)])
                page.reload()
                expect(nursing_group.get_by_text("Saved edition no longer available", exact=False)).to_be_visible()
                expect(nursing_group.get_by_role("link", name=label(older), exact=True)).to_have_count(0)
                expect(hospital_group.get_by_role("link", name=label(hospital), exact=True)).to_be_visible()
                page.goto(entry + profile(detail(older)))
                page.get_by_role("button", name="Bookmark this report", exact=True).click()
                assert json.loads(get(page, NURSING_STORE)) == [record("nursing", older, stale), make(older)]
                page.goto(entry + PORTFOLIO)
                for invalid in ([hospital_record], [make(older), make(older)], [{**make(older), "capacity": 0}]):
                    put(page, NURSING_STORE, invalid)
                    raw_invalid = get(page, NURSING_STORE)
                    page.reload()
                    expect(nursing_group.get_by_text("Report bookmarks unavailable.", exact=False)).to_be_visible()
                    expect(hospital_group.get_by_role("link", name=label(hospital), exact=True)).to_be_visible()
                    page.goto(entry + profile(detail(older)))
                    expect(page.get_by_role("button", name="Bookmark this report", exact=True)).to_be_disabled()
                    assert get(page, NURSING_STORE) == raw_invalid
                    page.goto(entry + PORTFOLIO)
                put(page, STORE, [make(older)])
                bad_hospital = get(page, STORE)
                put(page, NURSING_STORE, [make(older)])
                page.reload()
                expect(hospital_group.get_by_text("Report bookmarks unavailable.", exact=False)).to_be_visible()
                expect(nursing_group.get_by_role("link", name=label(older), exact=True)).to_be_visible()
                nursing_group.get_by_role("button", name="Remove bookmark for " + label(older), exact=True).click()
                expect(nursing_group.get_by_text("No skilled nursing reports bookmarked.", exact=True)).to_be_visible()
                assert get(page, STORE) == bad_hospital
                full = [{**make(older), "report_key": str(n)} for n in range(1, 51)]
                put(page, NURSING_STORE, full)
                page.goto(entry + profile(detail(older)))
                expect(page.get_by_text("Bookmark limit reached (50 reports).", exact=True)).to_be_visible()
                assert json.loads(get(page, NURSING_STORE)) == full
                assert get(page, LEGACY) == facility_before
            assert not errors and not external, (width, errors, external)
            page.close()
        browser.close()
    print("NURSING_REPORT_BOOKMARKS_BROWSER_PASS", json.dumps(ASSETS), flush=True)


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live", action="store_true", help="Use the ordinary production GitHub Pages URL")
    mode.add_argument("--base", help="Override ordinary deployed URL (default: loopback candidate)")
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.base or args.live:
        return run((args.base or "https://jeremyhennessy.github.io/FacilitySignal/").rstrip("/") + "/", False)
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(ROOT))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            run(f"http://127.0.0.1:{server.server_port}/", True)
        finally:
            server.shutdown()


if __name__ == "__main__":
    main()
