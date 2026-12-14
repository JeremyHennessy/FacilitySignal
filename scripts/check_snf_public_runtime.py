"""Exercise the exact public projection before seal and on ordinary Pages URLs.

Read the six-field public file only. Do not retain row or CSV artifacts.
"""
import argparse
import contextlib
import csv
import functools
import http.server
import json
from pathlib import Path
import tempfile
import threading
from urllib.parse import urlencode
from urllib.request import urlopen

from playwright.sync_api import sync_playwright
from build_combined import require
from scripts import qualify_snf_financial_private_browser as checks
from scripts import snf_public_admission as snf
from scripts.regulatory_pages_deployment import URL

WIDTHS = (390, 768, 1024, 1440, 1920, 2560, 3440)


@contextlib.contextmanager
def site(runtime):
    if runtime is None:
        yield URL
        return
    require(runtime.resolve() != snf.ROOT and not (runtime / snf.private.RUNTIME_PATH).exists(),
            "no checkout or private browser tree")
    with tempfile.TemporaryDirectory() as staging:
        (Path(staging) / "FacilitySignal").symlink_to(runtime.resolve(), target_is_directory=True)
        handler = functools.partial(checks.QuietHandler, directory=staging)
        with http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler) as s:
            thread = threading.Thread(target=s.serve_forever, daemon=True)
            thread.start()
            try:
                yield f"http://127.0.0.1:{s.server_port}/FacilitySignal/"
            finally:
                s.shutdown()
                thread.join()


def oracle(base):
    with urlopen(base + snf.PATH, timeout=45) as response:
        require(response.status == 200 and response.geturl() == base + snf.PATH, "ordinary projection URL")
        raw = response.read(snf.FILE["bytes"] + 1)
    snf.validate_public_bytes(raw)
    data = json.loads(raw)["records"]
    nursing = checks.directory(snf.ROOT, "nursing")
    groups, pos, blank, absent, positive, missing = checks.select_cases(data, nursing)
    chain = checks.load(snf.ROOT / "web/nursing-chain-evidence.json",
                        "93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322")
    selected = {(st, ccn) for ccn, st, group in chain["members"] if group == "507" and st == "AZ"}
    period = "2024-01-01/2024-12-31"
    expected = [x for x in data if checks.key(x) in selected and x["period_begin"] + "/" + x["period_end"] == period]
    require(len(selected) == 40 and len(expected) == 37 and len(set(map(checks.key, expected))) == 37,
            "exact member and fiscal scope")
    return data, groups, (pos, blank, absent), (positive, missing), selected, expected, period


def download(page, label):
    with page.expect_download(timeout=45000) as d:
        page.get_by_role("button", name=label, exact=True).click()
    try:
        with d.value.path().open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    finally:
        d.value.delete()


def csv_parity(rows, expected, *, organization=None):
    ref = {r["report_key"]: r for r in expected}
    seen = set()
    for r in rows:
        group = organization is not None
        if group:
            require(r["cms_chain_id"] == "507" and r["reported_jurisdiction_scope"] == "AZ"
                    and r["affiliation_edition"] == "2026-10-28", "organization export identity")
        k = r["report_key" if group else "Report key"]
        if not k:
            require(group and not r["contract_labor_usd"] and
                    r["contract_labor_evidence"] == "not_applicable_no_report", "missing report handling")
            continue
        x = ref[k]
        require(k not in seen and (r["reported_state" if group else "State"], r["ccn" if group else "CCN"]) ==
                checks.key(x) and r["period_begin" if group else "Period begin"] == x["period_begin"]
                and r["period_end" if group else "Period end"] == x["period_end"], "export identity")
        seen.add(k)
        require(r["contract_labor_usd"] == checks.value(x) and r["contract_labor_evidence"] ==
                ("reported_positive" if checks.value(x) else "not_reported") and
                r["contract_labor_projection_sha256"] == checks.SHA and checks.COORD in r["contract_labor_source"],
                "amount, missingness, unit or source drift")
    require(seen == set(ref) and len(seen) == len(expected), "export completeness")
    if organization is not None:
        require(len(rows) == len(organization) and
                {(r["reported_state"], r["ccn"]) for r in rows} == organization, "member scope")
    else:
        require(len(rows) == len(ref), "unexpected export rows")


def inspect(browser, width, base, out, fixtures, query):
    data, groups, (pos, blank, absent), (positive, missing), members, expected, period = fixtures
    ctx = browser.new_context(viewport={"width":width, "height":950}, accept_downloads=True,
                              service_workers="block")
    page = ctx.new_page()
    bad = []
    page.on("pageerror", lambda _: bad.append("script"))
    page.on("request", lambda r: bad.append("private") if "/hcris-financial/" in r.url else None)
    root = base + "product/" + query

    def ready(view):
        page.locator("#content[data-ready=" + view + "]").wait_for(timeout=45000)
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), "document overflow")

    def visit(view, identity=None, **kw):
        params = dict(source="nursing", state=identity[0], ccn=identity[1]) if identity else {}
        page.goto(root + "#" + view + "?" + urlencode({**params, **kw}), wait_until="domcontentloaded")
        ready(view)

    def capture(name, selector):
        if query:
            return
        region = page.locator(selector)
        region.scroll_into_view_if_needed()
        region.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        page.screenshot(path=out / f"{width}-public-snf-{name}.png", animations="disabled")

    try:
        visit("facility", pos)
        checks.check_panel(page, groups[pos])
        checks.check_exact_csv(checks.download(page, "Export exact financial evidence CSV"), groups[pos])
        capture("dossier", "#snf-financial-evidence")
        page.reload()
        ready("facility")
        checks.check_panel(page, groups[pos])
        require(sha_from_browser(page) == checks.SHA, "browser public response")
        if query:
            return
        visit("facility", blank)
        checks.check_panel(page, groups[blank])
        checks.check_exact_csv(checks.download(page, "Export exact financial evidence CSV"), groups[blank])
        capture("blank", "#snf-financial-evidence")
        page.locator("#snf-financial-evidence").get_by_role("link", name=missing["report_key"], exact=True).click()
        ready("historical-report")
        checks.check_panel(page, [missing])
        page.get_by_role("link", name="Back to historical research", exact=True).click()
        ready("facility")
        checks.check_panel(page, groups[blank])
        visit("facility", absent)
        require("Missing is not zero." in page.locator("#snf-financial-evidence").inner_text()
                and not page.locator("#snf-financial-reports").count(), "outside cohort")
        visit("organizations", id="507", state="AZ", historical=1, orgperiod=period)
        csv_parity(download(page, "Export historical member evidence (CSV)"), expected, organization=members)
        capture("members", "#organization-historical-reports")
        for x in expected[:2]:
            visit("facility", checks.key(x))
            page.get_by_role("button", name="Save to portfolio", exact=True).click()
        records = "|".join("nursing:" + ":".join(checks.key(x)) for x in expected[:2])
        visit("compare", records=records, nursing_period=period)
        csv_parity(download(page, "Export Nursing homes fiscal-period comparison"), expected[:2])
        capture("compare", ".panel:has(select[name=nursing_period])")
        page.get_by_role("link", name="Open combined nursing evidence report", exact=True).click()
        ready("compare")
        all_reports = [r for x in expected[:2] for r in groups[checks.key(x)]]
        checks.check_brief(checks.download(page, "Download combined evidence CSV"), all_reports)
        page.get_by_role("link", name="Open shareable public report", exact=True).click()
        ready("compare")
        require("providers=" in page.url and "snf-financial-candidate" not in page.url, "public report scope")
        checks.check_brief(checks.download(page, "Download combined evidence CSV", public_report=True), all_reports)
        visit("facility-brief", pos)
        checks.check_brief(checks.download(page, "Download evidence brief CSV"), groups[pos])
        capture("brief", "#nursing-brief-historical-contract-personnel-expense")
        visit("historical-reports", source="nursing", contract_labor="reported", contract_min="1")
        require(page.get_by_role("heading", name="10,003 matching historical reports", exact=True).count() == 1,
                "positive reports")
        capture("discovery", "form.search-form")
        if width in (390, 1440):
            csv_parity(download(page, "Export matching reports"), [r for r in data if r["contract_labor_usd"]])
            page.locator("select[name=contract_labor]").select_option("missing")
            page.get_by_role("button", name="Search", exact=True).click()
            ready("historical-reports")
            csv_parity(download(page, "Export matching reports"), [r for r in data if r["contract_labor_usd"] is None])
            page.route("**/web/cms-snf-fy2024/contract-personnel.json?*", lambda r:r.fulfill(status=200, body="{}"))
            page.reload()
            ready("historical-reports")
            require("No substitute results shown" in page.locator("main").inner_text()
                    and not page.get_by_role("button", name="Export matching reports").count(), "bad projection fail closed")
    finally:
        ctx.close()
        require(not bad, "unexpected script error or preview path request")


def sha_from_browser(page):
    # A fresh request through the real browser cache must match the ordinary URL readback.
    return page.evaluate("""async path=>{
      const r=await fetch('../'+path);
      if(!r.ok||r.redirected)throw Error('public projection');
      const bytes=await crypto.subtle.digest('SHA-256',await r.arrayBuffer());
      return Array.from(new Uint8Array(bytes),n=>n.toString(16).padStart(2,'0')).join('');
    }""",snf.PATH)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--runtime", type=Path)
    group.add_argument("--live", action="store_true")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    require(args.runtime is None or not args.out.resolve().is_relative_to(args.runtime.resolve()), "separate output")
    args.out.mkdir(parents=True, exist_ok=False)
    with site(args.runtime) as base:
        fixtures = oracle(base)
        with sync_playwright() as p:
            with p.chromium.launch(headless=True) as browser:
                for width in WIDTHS:
                    for query in ("", "?utm_source=chatgpt.com"):
                        inspect(browser, width, base, args.out, fixtures, query)
    receipt = dict(status="PASS", mode="live" if args.live else "prepared", widths=WIDTHS, ordinary_utm_warm=True,
                   snf_puf=snf.LINEAGE, reported_csv=10003, missing_csv=3405, member_reports=37, scoped_members=40)
    (args.out / "public-snf.json").write_text(json.dumps(receipt, sort_keys=True))
    print("SNF_PUBLIC_RUNTIME", json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
