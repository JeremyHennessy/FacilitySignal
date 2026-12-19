"""Read-only browser acceptance for existing public FY2024 hospital CSV links.

Run only on an admitted public restored runtime or on the post-deployment app.
This does not restore or publish data, and is not a replacement for release QA.
"""
import argparse
import csv
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

WIDTHS = (390, 768, 1024, 1440, 1920, 2560, 3440)
REPORT, CCN, STATE = "813805", "030036", "AZ"
BEGIN, END, AMOUNT = "2024-01-01", "2024-12-31", "9403783"
KEYS = ("ccn", "state", "report_key", "period_begin", "period_end")
LONG = "Export all matching costs CSV"
WIDE = "Export all 38 measures for matching reports"
FORBIDDEN = re.compile(r"blob\.core\.windows\.net|/hcris-financial/|private-accounting", re.I)


def exact_link(row, base):
    u, b = urlsplit(row["report_url"]), urlsplit(base)
    assert (u.scheme, u.netloc, u.path, u.query) == (b.scheme, b.netloc, b.path, ""), "outer browser query or wrong app location"
    view, sep, query = u.fragment.partition("?")
    expected = {"source": "hospital", "state": row["state"], "ccn": row["ccn"], "report": row["report_key"]}
    fields = parse_qsl(query, keep_blank_values=True, strict_parsing=True)
    assert view == "historical-report" and sep and Counter(k for k, _ in fields) == Counter(expected.keys()) and dict(fields) == expected, "ambiguous or wrong report link"
    return row["report_url"]


def validate(long, wide, base):
    assert len(long) == len(wide) == 82, "expected exact restored Arizona cohort"
    a = {r["report_key"]: r for r in long}
    b = {r["report_key"]: r for r in wide}
    assert a.keys() == b.keys() and len(a) == 82
    for key, r in a.items():
        w = b[key]
        assert all(r[k] == w[k] for k in KEYS)
        assert r["metric"] == "maintenance" and r["value_usd"] == w["maintenance_usd"]
        assert exact_link(r, base) == exact_link(w, base)
    r = a[REPORT]
    assert [r[k] for k in KEYS] == [CCN, STATE, REPORT, BEGIN, END]
    assert (r["value_usd"], r["status"]) == (AMOUNT, "reported_positive")
    return r["report_url"]


def browser_case(browser, base, width, tag, product_pin, out):
    context = browser.new_context(viewport={"width": width, "height": 960}, accept_downloads=True, service_workers="block")
    page = context.new_page()
    page.set_default_timeout(60000)
    errors = []
    page.on("pageerror", lambda _: errors.append("page script failure"))
    page.on("request", lambda r: errors.append("held data request") if FORBIDDEN.search(r.url) else None)

    def ready(view):
        page.locator(f'main[data-ready="{view}"]').wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), "horizontal overflow"

    def download(label):
        with page.expect_download() as response:
            button = page.get_by_role("button", name=label, exact=True)
            button.focus()
            page.keyboard.press("Enter")
        with open(response.value.path(), encoding="utf-8", newline="") as data:
            return list(csv.DictReader(data, strict=True))

    try:
        script = re.compile(r"/product/product\.js\?v=" + product_pin[:16] + r"$")
        search = base + tag + "#historical-reports?" + urlencode({"source":"hospital", "finance":"maintenance", "state":STATE})
        with page.expect_response(lambda r: script.search(r.url) is not None) as script_response:
            page.goto(search, wait_until="domcontentloaded")
        assert sha256(script_response.value.body()).hexdigest() == product_pin
        ready("historical-reports")
        page.reload(wait_until="domcontentloaded")
        ready("historical-reports")
        long, wide = download(LONG), download(WIDE)
        assert page.url == search, "export changed browser query or search context"
        target = validate(long, wide, base)
        page.get_by_role("heading", name="82 matching cost reports", exact=True).first.scroll_into_view_if_needed()
        page.screenshot(path=out/f"{width}-{bool(tag)}-fiscal-search.png",animations="disabled")
        page.goto(target, wait_until="domcontentloaded")
        ready("historical-report")
        assert page.get_by_role("heading", name=f"Historical cost report {REPORT}", exact=True).is_visible()
        detail = page.get_by_role("region", name="Hospital costs and property balances", exact=True)
        amount = detail.get_by_text("$9,403,783", exact=True)
        amount.wait_for()
        amount.scroll_into_view_if_needed()
        page.screenshot(path=out/f"{width}-{bool(tag)}-fiscal-report.png",animations="disabled")
        page.goto(target.replace("state=AZ", "state=NM"), wait_until="domcontentloaded")
        ready("error")
        assert page.get_by_role("button", name="Export exact report", exact=True).count() == 0
        page.go_back(wait_until="domcontentloaded")
        ready("historical-report")
        assert page.url == target and page.get_by_role("heading", name=f"Historical cost report {REPORT}", exact=True).is_visible()
        page.go_back(wait_until="domcontentloaded")
        ready("historical-reports")
        assert page.url == search, "portable link lost the original financial search on Back"
        page.go_forward(wait_until="domcontentloaded")
        ready("historical-report")
        assert page.url == target
        return {"width":width, "tagged":bool(tag), "rows_per_csv":len(long), "exact_report":REPORT, "wrong_state_refused":True, "back_forward":True}
    finally:
        context.close()
        assert not errors, errors


def main():
    from playwright.sync_api import sync_playwright
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--product-sha256", required=True)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    u = urlsplit(args.base)
    canonical = args.base == "https://jeremyhennessy.github.io/FacilitySignal/product/"
    loopback = u.hostname in ("127.0.0.1", "localhost", "::1") and u.path == "/FacilitySignal/product/" and not (u.fragment or u.query or u.username or u.password) and u.scheme == "http"
    assert canonical or loopback, "canonical app or its read-only local restore required"
    assert re.fullmatch(r"[a-f0-9]{64}", args.product_sha256)
    args.out.mkdir(parents=True, exist_ok=False)
    with sync_playwright() as p, p.chromium.launch() as browser:
        cases = [browser_case(browser,args.base,width,tag,args.product_sha256,args.out)
                 for width in WIDTHS for tag in ("","?utm_source=qualification")]
    (args.out/"fiscal-csv-links.json").write_text(json.dumps({"product_sha256":args.product_sha256,"cases":cases},indent=2)+"\n")


if __name__ == "__main__":
    main()
