"""Verify exact hospital report bookmarks and the independent legacy portfolio."""
import argparse
import json
import os
from collections import defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright
from test_pages_hospital_historical_report import (
    ARTICLE, ASSETS, DIRECTORY, PACK, PINS, ROOT, UNAVAILABLE, WIDTHS,
    Quiet, assert_response, blob, profile,
)
from functools import partial
from http.server import ThreadingHTTPServer
from threading import Thread

STORE = "facilitysignal.public.hospital-report-bookmarks.v1"
LEGACY = "facilitysignal.public.portfolio.v1"
PORTFOLIO = "#saved-portfolio?reports=1"
LIST = ".saved-historical-report-bookmarks"
CONTROLS = ".historical-report-bookmark-controls"
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "hospital-report-bookmarks"


def route(r):
    return {"source": "hospital", "id": r["ccn"], "state": r["state"],
            "section": "services", "report": r["report_key"]}


def record(r, pin=PINS[PACK]):
    return {"source": "hospital", "ccn": r["ccn"], "state": r["state"],
            "report_key": r["report_key"], "pack": pin}


def label(r):
    return f'CMS report {r["report_key"]} · CCN {r["ccn"]} · {r["state"]}'


def put(page, key, data):
    page.evaluate("([k,v])=>localStorage.setItem(k,v)", [key, json.dumps(data)])


def get(page, key):
    return page.evaluate("(k)=>localStorage.getItem(k)", key)


def exact(page, r):
    expect(page.locator(ARTICLE)).to_have_count(1)
    expect(page.locator(ARTICLE)).to_have_attribute("data-report-key", r["report_key"])
    expect(page.locator(f"{ARTICLE} h3")).to_be_focused()
    value = r["measures"]["available_beds_at_period_end"]
    expect(page.locator(f'{ARTICLE} [data-field="available_beds_at_period_end"] dd')).to_have_text(
        "Not reported" if value is None else f"{value:,}"
    )


def unavailable(page):
    expect(page.get_by_text(UNAVAILABLE, exact=True)).to_be_visible()
    expect(page.locator(ARTICLE)).to_have_count(0)
    expect(page.locator(CONTROLS)).to_have_count(0)


def run(base, local):
    pack = blob(PACK)["records"]
    providers = defaultdict(list)
    for row in pack:
        providers[(row["ccn"], row["state"])].append(row)
    older, newer = next(sorted(rows, key=lambda r: r["period_begin"]) for rows in providers.values()
                         if len(rows) == 2 and all(r["measures"]["available_beds_at_period_end"] is not None for r in rows))
    absent_value = next(r for r in pack if r["measures"]["available_beds_at_period_end"] is None)
    rows = blob(DIRECTORY)
    directory = {(r["ccn"], r["state"]): r for r in rows["records"]}
    other = next(r for r in pack if r["ccn"] != older["ccn"])
    legacy = [
        {"source": "hospital", "ccn": r["ccn"], "state": r["state"],
         "name": directory[(r["ccn"], r["state"])]["name"], "release": rows["release"]}
        for r in (older, other)
    ]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in WIDTHS:
            page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
            errs, observed, requests, external = [], [], [], []
            page.on("pageerror", lambda e: errs.append(str(e)))
            page.on("request", lambda req: requests.append(req.url))
            page.on("response", lambda resp: observed.append(resp))
            if local:
                def gate(handler):
                    if urlsplit(handler.request.url).netloc == urlsplit(base).netloc:
                        handler.continue_()
                    else:
                        external.append(handler.request.url)
                        handler.abort()
                page.route("**/*", gate)
            entry = base + ("?utm_source=chatgpt.com" if width in (390, 1024) else "")
            # A legacy bookmarked URL remains usable without a pin; report-specific saves are always pinned.
            page.goto(entry + profile(route(older)))
            exact(page, older)
            for name, digest in ASSETS.items():
                url = entry if name == "index.html" else base + name + "?v=" + digest[:16]
                assert_response(observed, url, digest)
            assert_response(observed, base + PACK + "?v=" + PINS[PACK][:16], PINS[PACK])
            assert_response(observed, base + DIRECTORY, PINS[DIRECTORY])
            assert get(page, STORE) is None and get(page, LEGACY) is None
            put(page, LEGACY, legacy)
            raw_legacy = get(page, LEGACY)
            save = page.get_by_role("button", name="Bookmark this report", exact=True)
            save.press("Enter")
            expect(page.get_by_role("button", name="Report bookmarked", exact=True)).to_be_disabled()
            assert json.loads(get(page, STORE)) == [record(older)]
            page.locator(CONTROLS).screenshot(path=str(OUT / f"{width}-bookmark-control.png"))
            page.reload()
            exact(page, older)
            expect(page.get_by_role("button", name="Report bookmarked", exact=True)).to_be_disabled()
            assert get(page, LEGACY) == raw_legacy
            page.goto(entry + profile(route(newer)))
            exact(page, newer)
            page.get_by_role("button", name="Bookmark this report", exact=True).click()
            assert json.loads(get(page, STORE)) == [record(older), record(newer)]
            page.goto(entry + profile(route(absent_value)))
            exact(page, absent_value)
            page.get_by_role("button", name="Bookmark this report", exact=True).click()
            assert json.loads(get(page, STORE)) == [record(older), record(newer), record(absent_value)]

            requests.clear()
            page.get_by_role("link", name="Open report bookmarks", exact=True).click()
            panel = page.locator(LIST)
            expect(panel).to_have_js_property("open", True)
            expect(panel.get_by_role("link", name=label(older), exact=True)).to_be_visible()
            expect(panel.get_by_role("link", name=label(newer), exact=True)).to_be_visible()
            assert not any(PACK in u for u in requests), "Opening bookmark list loaded report evidence"
            expect(page.locator(".portfolio-count")).to_contain_text("2 saved source records")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            panel.screenshot(path=str(OUT / f"{width}-bookmark-list.png"))
            page.screenshot(path=str(OUT / f"{width}-bookmark-list-full.png"), full_page=True)

            for row in (older, newer, absent_value):
                anchored = panel.get_by_role("link", name=label(row), exact=True)
                q = parse_qs(anchored.get_attribute("href").split("?", 1)[1])
                assert q == {k: [v] for k, v in {**route(row), "report_pack": PINS[PACK], "return": PORTFOLIO}.items()}
                anchored.click()
                exact(page, row)
                page.go_back()
                expect(panel).to_have_js_property("open", True)
                page.go_forward()
                exact(page, row)
                page.get_by_role("link", name="Back to report bookmarks", exact=True).click()
                expect(panel).to_have_js_property("open", True)
                assert urlsplit(page.url).fragment == PORTFOLIO[1:]
            assert get(page, LEGACY) == raw_legacy
            for row in legacy:
                page.get_by_role("checkbox", name=f'Select {row["name"]} ({row["ccn"]}) for comparison').check()
            page.get_by_role("button", name="Compare selected (2 / 4)", exact=True).click()
            expect(page.get_by_role("heading", name="Compare saved facilities", exact=True)).to_be_visible()
            page.go_back()
            panel.get_by_role("button", name="Remove bookmark for " + label(older), exact=True).click()
            expect(panel.get_by_role("link", name=label(older), exact=True)).to_have_count(0)
            assert json.loads(get(page, STORE)) == [record(newer), record(absent_value)]
            assert get(page, LEGACY) == raw_legacy

            if width == 390:
                stale = "0" * 64
                pin_route = {**route(older), "report_pack": PINS[PACK], "return": PORTFOLIO}
                for target in (
                    profile({**pin_route, "report_pack": stale}),
                    profile({**pin_route, "report_pack": ""}),
                    profile({**pin_route, "report": "0"}),
                    profile({**pin_route, "state": "NY" if older["state"] != "NY" else "CA"}),
                    profile({**pin_route, "source": "nursing"}),
                    profile({**pin_route, "report": other["report_key"]}),
                    profile(pin_route) + "&report_pack=" + PINS[PACK],
                    profile({**route(older), "return": PORTFOLIO}),
                ):
                    page.goto(entry + target)
                    unavailable(page)
                if local:
                    pattern = "**/" + PACK + "?*"
                    page.route(pattern, lambda r: r.fulfill(status=200, content_type="application/json", body="{}"))
                    page.goto(entry + profile(pin_route))
                    unavailable(page)
                    page.unroute(pattern)
                page.goto(entry + PORTFOLIO)
                put(page, STORE, [record(older, stale)])
                page.reload()
                expect(panel.get_by_text("Saved edition no longer available", exact=False)).to_be_visible()
                expect(panel.get_by_role("link", name=label(older), exact=True)).to_have_count(0)
                panel.get_by_role("button", name="Remove bookmark for " + label(older), exact=True).click()
                expect(panel.get_by_text("No reports bookmarked.", exact=True)).to_be_visible()
                for invalid in ([record(older), record(older)], [{**record(older), "value": 1}],
                                [{**record(older), "report_key": 7}], [{"bad": True}], "x" * 10001):
                    put(page, STORE, invalid)
                    raw_invalid = get(page, STORE)
                    page.reload()
                    expect(panel.get_by_text("Report bookmarks unavailable.", exact=False)).to_be_visible()
                    expect(page.locator(".portfolio-count")).to_contain_text("2 saved source records")
                    page.goto(entry + profile(route(older)))
                    exact(page, older)
                    expect(page.get_by_role("button", name="Bookmark this report", exact=True)).to_be_disabled()
                    assert get(page, STORE) == raw_invalid
                    page.goto(entry + PORTFOLIO)
                full = [{**record(older), "report_key": str(i + 1)} for i in range(50)]
                put(page, STORE, full)
                page.goto(entry + profile(route(older)))
                expect(page.get_by_text("Bookmark limit reached (50 reports).", exact=True)).to_be_visible()
                assert json.loads(get(page, STORE)) == full
                assert get(page, LEGACY) == raw_legacy
            assert not errs and not external, (width, errs, external)
            page.close()
        browser.close()
    print("HOSPITAL_REPORT_BOOKMARKS_BROWSER_PASS", json.dumps(ASSETS), flush=True)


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
