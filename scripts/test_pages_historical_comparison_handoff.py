"""Verify report handoffs and period-specific CSVs from both historical comparisons."""
import argparse
import csv
import json
import os
from functools import partial
from hashlib import sha256
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

from test_pages_hospital_historical_report import ASSETS, ARTICLE, ROOT, WIDTHS, Quiet, assert_response

PORTFOLIO = "facilitysignal.public.portfolio.v1"
PUBLIC = "https://jeremyhennessy.github.io/FacilitySignal/"
EXPORT = "Export this fiscal period (CSV)"
CSV_HEADER = ["facility_name", "ccn", "state", "cms_form", "period_begin", "period_end", "cms_report_id",
              "available_beds_at_period_end", "availability_status", "report_url"]
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "historical-comparison-handoff"
PINS = {
    "hospital": ("hospital", "48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5",
                 3561, ("180009", "KY"), ("360361", "OH")),
    "nursing": ("snf", "fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f",
                13408, ("105402", "FL"), ("105855", "FL")),
}


def route(view, params):
    return "#" + view + "?" + urlencode(params)


def sample(source):
    form, pin, size, *identities = PINS[source]
    pack = f"web/hcris-capacity/{form}.json"
    raw = (ROOT / pack).read_bytes()
    assert sha256(raw).hexdigest() == pin
    data = json.loads(raw)
    rows = data["records"]
    assert len(rows) == len({(r["ccn"], r["state"], r["period_begin"], r["period_end"]) for r in rows}) == size
    shard = json.loads((ROOT / f"web/public-directory/{source}.json").read_bytes())
    chosen = [{**next(r for r in shard["records"] if (r["ccn"], r["state"]) == i)} for i in identities]
    stored = [{"source": source, "release": shard["release"], **{k: r[k] for k in ("ccn", "state", "name")}} for r in chosen]
    by_period = [{r["period_begin"] + " / " + r["period_end"]: r for r in rows if (r["ccn"], r["state"]) == i} for i in identities]
    periods = sorted(by_period[0].keys() & by_period[1].keys())
    assert len(periods) >= 2
    return form, pin, pack, stored, by_period, periods, data


def exact(page, report):
    expect(page.locator(ARTICLE)).to_have_count(1)
    item = page.locator(ARTICLE)
    expect(item).to_have_attribute("data-report-key", report["report_key"])
    expect(item.locator("h3")).to_be_focused()
    for field, value in report["measures"].items():
        expect(item.locator(f'[data-field="{field}"] dd')).to_have_text("Not reported" if value is None else f"{value:,}")


def download_rows(page, button, filename):
    with page.expect_download() as downloaded:
        button.click()
    item = downloaded.value
    assert item.suggested_filename == filename
    with item.path().open(encoding="utf-8", newline="") as f:
        return list(csv.reader(f))


def assert_export(page, panel, source, pin, rows, period):
    form = PINS[source][0]
    start, end = period.split(" / ")
    exported = download_rows(page, panel.get_by_role("button", name=EXPORT, exact=True),
                             f"facilitysignal-historical-{form}-{start}_{end}.csv")
    assert exported[0] == CSV_HEADER and len(exported) == len(rows) + 1
    form_code = "CMS-2552-10" if source == "hospital" else "CMS-2540-10"
    for cells, (provider, report) in zip(exported[1:], rows, strict=True):
        n = report["measures"]["available_beds_at_period_end"]
        value = str(n) if n is not None else ""
        status = "not_reported" if n is None else "reported_zero" if n == 0 else "reported_positive"
        assert cells[:-1] == [provider["name"], report["ccn"], report["state"], form_code,
                              start, end, report["report_key"], value, status]
        url = urlsplit(cells[-1])
        assert (url.scheme, url.netloc, url.path, url.query) == ("https", "jeremyhennessy.github.io", "/FacilitySignal/", "")
        target, query = url.fragment.split("?", 1)
        assert target == "detail"
        assert parse_qs(query) == {k: [v] for k,v in {
            "source": source, "id": report["ccn"], "state": report["state"], "section": "services",
            "report": report["report_key"], "report_pack": pin}.items()}
    return exported[1][CSV_HEADER.index("report_url")]


def run(base, local):
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, args=["--no-sandbox"])
        for width in WIDTHS:
            for source in PINS:
                form, pin, pack, stored, by_period, periods, data = sample(source)
                page = browser.new_page(viewport={"width": width, "height": 900}, service_workers="block")
                responses, requests, errors = [], [], []
                page.on("response", lambda r: responses.append(r))
                page.on("request", lambda r: requests.append(r.url))
                page.on("pageerror", lambda e: errors.append(str(e)))
                entry = base + ("?utm_source=chatgpt.com" if source == "nursing" else "")
                page.goto(entry + "#overview")
                expect(page.get_by_role("heading", name="National overview", exact=True)).to_be_visible()
                for path, digest in ASSETS.items():
                    assert_response(responses, entry if path == "index.html" else base + path + "?v=" + digest[:16], digest)
                page.evaluate("([k,r])=>localStorage.setItem(k,JSON.stringify(r))", [PORTFOLIO, stored])
                page.goto(entry + "#saved-portfolio")
                checks = page.locator(".portfolio-provider-cell input")
                expect(checks).to_have_count(2)
                for checkbox in checks.all():
                    checkbox.check()
                page.get_by_role("button", name="Compare selected (2 / 4)", exact=True).click()
                panel = page.locator(f'.historical-capacity-comparison[data-form="{form}"]')
                expect(panel.locator("summary")).to_be_visible()
                tokens = "|".join(f'{r["source"]}:{r["state"]}:{r["ccn"]}' for r in stored)
                assert not any("/hcris-capacity/" in r for r in requests)
                panel.locator("summary").click()
                expect(panel).to_have_attribute("data-evidence", "qualified")
                assert_response(responses, base + pack + "?v=" + pin[:16], pin)
                control = panel.get_by_role("combobox", name="Shared fiscal period")
                expect(control).to_have_value(periods[-1])
                assert_export(page, panel, source, pin, [(r, by_period[i][periods[-1]]) for i,r in enumerate(stored)], periods[-1])
                history_length = page.evaluate("history.length")
                assert "history_period" not in urlsplit(page.url).fragment  # opening a panel does not persist a default
                control.select_option(periods[0])
                period = periods[0]
                params = {"records": tokens, "history_source": source, "history_period": period}
                back = route("compare", params)
                # No report link has been opened; reload must retain the explicit selection anyway.
                assert parse_qs(urlsplit(page.url).fragment.split("?", 1)[1]) == {k: [v] for k,v in params.items()}
                assert page.evaluate("history.length") == history_length
                page.reload()
                expect(control).to_have_value(period)
                expect(panel.locator("summary")).to_be_focused()
                assert urlsplit(page.url).query == urlsplit(entry).query
                panel.screenshot(path=str(OUT / f"{width}-{form}-selected.png"))
                url = assert_export(page, panel, source, pin, [(r, by_period[i][period]) for i,r in enumerate(stored)], period)
                with browser.new_context(viewport={"width":width,"height":900},service_workers="block") as clean:
                    fresh = clean.new_page()
                    # By default evaluate the exact exported public hash on the candidate's loopback origin.
                    fresh.goto(url if base == PUBLIC else base + "#" + urlsplit(url).fragment)
                    exact(fresh, by_period[0][period])
                    assert fresh.evaluate("(k)=>localStorage.getItem(k)", PORTFOLIO) is None
                    expect(fresh.get_by_role("link", name="Back to comparison", exact=True)).to_have_count(0)
                    fresh.screenshot(path=str(OUT / f"{width}-{form}-csv-destination.png"), full_page=True)
                    if width == 390:
                        fresh.goto(entry + back)
                        expect(fresh.get_by_text("Select 2–4 distinct records from your saved portfolio.", exact=True)).to_be_visible()
                        expect(fresh.locator(".historical-capacity-comparison")).to_have_count(0)
                if width == 390:
                    standard = download_rows(page, page.get_by_role("button", name="Export comparison CSV", exact=True),
                                             "facilitysignal-facility-comparison.csv")
                    assert standard[0] == ["Evidence field"] + [f'{r["name"]} · {r["ccn"]}' for r in stored]
                    assert "Reported capacity" in {row[0] for row in standard}
                    assert "available_beds_at_period_end" not in standard[0]
                links = panel.locator(".detail-grid dt a")
                expect(links).to_have_count(2)
                for index, link in enumerate(links.all()):
                    href = dict(parse_qs(urlsplit(link.get_attribute("href")).fragment.split("?", 1)[1]))
                    r = stored[index]
                    report = by_period[index][period]
                    expect(link).to_have_accessible_name(f'Open exact CMS report {report["report_key"]} for {r["name"]} · {r["state"]}')
                    expected = {"source": source, "state": r["state"], "id": r["ccn"], "section": "services",
                                "report": report["report_key"], "report_pack": pin}
                    assert {k: v for k,v in href.items() if k != "return"} == {k: [v] for k,v in expected.items()}
                    assert parse_qs(href["return"][0].split("?", 1)[1]) == {k: [v] for k,v in params.items()}
                links.first.press("Enter")
                exact(page, by_period[0][period])
                page.screenshot(path=str(OUT / f"{width}-{form}-report-full.png"), full_page=True)
                page.go_back()
                expect(control).to_have_value(period)
                expect(panel.locator("summary")).to_be_focused()
                assert parse_qs(urlsplit(page.url).fragment.split("?", 1)[1]) == {k: [v] for k,v in params.items()}
                page.go_forward()
                exact(page, by_period[0][period])
                page.get_by_role("link", name="Back to comparison", exact=True).click()
                expect(control).to_have_value(period)
                expect(panel.locator("summary")).to_be_focused()
                page.reload()
                expect(control).to_have_value(period)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                page.screenshot(path=str(OUT / f"{width}-{form}-restored-full.png"), full_page=True)
                if width == 390:
                    wrong = "2024-02-01 / 2024-02-02"
                    page.goto(entry + route("compare", {**params, "history_period": wrong}))
                    expect(panel).to_have_attribute("data-evidence", "period-unavailable")
                    expect(panel.get_by_text("No substitute period shown.", exact=False)).to_be_visible()
                    expect(panel.locator(".detail-grid dt a")).to_have_count(0)
                    expect(panel.get_by_role("button", name=EXPORT, exact=True)).to_have_count(0)
                    control.select_option(period)
                    expect(panel).to_have_attribute("data-evidence", "qualified")
                    expect(panel.locator(".detail-grid dt a")).to_have_count(2)
                    if local:
                        # Exercise explicit zero versus unreported without altering any repository data.
                        for index,value in enumerate((None,0)):
                            by_period[index][period]["measures"]["available_beds_at_period_end"] = value
                        state_raw = json.dumps(data).encode()
                        state_pin = sha256(state_raw).hexdigest()
                        state_js = (ROOT / "web/pages.js").read_text().replace(pin,state_pin,1)
                        js_pattern, pack_pattern = "**/web/pages.js?*", "**/" + pack + "?*"
                        page.route(js_pattern, lambda r: r.fulfill(content_type="text/javascript", body=state_js))
                        page.route(pack_pattern, lambda r: r.fulfill(content_type="application/json", body=state_raw))
                        page.goto(entry + "#overview")
                        page.reload()
                        page.goto(entry + back)
                        expect(panel).to_have_attribute("data-evidence", "qualified")
                        assert_export(page, panel, source, state_pin, [(r, by_period[i][period]) for i,r in enumerate(stored)], period)
                        page.unroute(js_pattern)
                        page.unroute(pack_pattern)

                        # A byte-qualified synthetic pack has two different keys for one identical fiscal period.
                        a, b = (by_period[0][k] for k in periods[:2])
                        b["period_begin"], b["period_end"] = a["period_begin"], a["period_end"]
                        raw = json.dumps(data).encode()
                        fake = sha256(raw).hexdigest()
                        js = (ROOT / "web/pages.js").read_text().replace(pin, fake, 1)
                        page.route("**/web/pages.js?*", lambda r: r.fulfill(content_type="text/javascript", body=js))
                        page.route("**/" + pack + "?*", lambda r: r.fulfill(content_type="application/json", body=raw))
                        page.goto(entry + "#overview")
                        page.reload()
                        page.goto(entry + back)
                        expect(panel).to_have_attribute("data-evidence", "ambiguous-period")
                        expect(panel.get_by_text("No report or values selected.", exact=False)).to_be_visible()
                        expect(panel.locator(".detail-grid dt a")).to_have_count(0)
                        expect(panel.get_by_role("button", name=EXPORT, exact=True)).to_have_count(0)
                assert not errors, (width, source, errors)
                page.close()
        browser.close()
    print("HCRIS_HISTORICAL_COMPARISON_HANDOFF_BROWSER_PASS", json.dumps(ASSETS), flush=True)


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
