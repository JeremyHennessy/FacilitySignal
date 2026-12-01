"""End-to-end selected search records, portfolio, comparison, and export.
Uses existing publication-cleared directory packs only."""
import csv,json,os,re,subprocess,time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:8099/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"discovery-portfolio-evidence"
OUT.mkdir(exist_ok=True)
KEY="facilitysignal.public.portfolio.v1"
QUERY="#advanced?source=nursing&state=NY&min=100&max=199&run=1"
data=json.loads((ROOT/"web/public-directory/nursing.json").read_text())
expected={r["ccn"] for r in data["records"] if r["state"]=="NY" and re.fullmatch(r"[0-9]+",str(r.get("capacity"))) and 100<=int(r["capacity"])<=199}
assert len(expected)>25
server=subprocess.Popen(["python","-m","http.server","8099","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urlopen(URL,timeout=2):break
        except OSError:time.sleep(.1)
    else:raise RuntimeError("local server unavailable")
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            context=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=context.new_page();errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(URL+QUERY)
            status=page.locator('.advanced-status[data-complete="true"]')
            status.wait_for()
            assert status.get_attribute("data-total")==str(len(expected))
            origin=urlsplit(page.url).fragment
            sel=page.locator(".advanced-selection")
            checks=page.locator(".advanced-selection-cell input")
            assert checks.count()==25
            expect(sel.get_by_role("button",name="Save selected to portfolio")).to_be_disabled()
            expect(sel.get_by_role("button",name="Save and compare selected")).to_be_disabled()
            checks.nth(0).check();checks.nth(1).check()
            selected_ids=page.locator(".advanced-results tbody tr td:first-child small").all_inner_texts()[:2]
            assert len(set(selected_ids))==2 and set(selected_ids)<=expected
            expect(sel.get_by_role("button",name="Save and compare selected")).to_be_enabled()
            with page.expect_download() as dl:
                sel.get_by_role("button",name="Export selected records (CSV)").click()
            assert dl.value.suggested_filename=="facilitysignal-selected-search-records.csv"
            with open(dl.value.path(),newline="",encoding="utf-8") as f:
                exported=list(csv.DictReader(f))
            assert [r["ccn"] for r in exported]==selected_ids
            assert all(r["source"]=="nursing" and r["state"]=="NY" and r["capacity_unit"]=="Certified beds" and 100<=int(r["reported_numeric_capacity"])<=199 for r in exported)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            if width==390:assert sel.bounding_box()["height"]<320,"Mobile selection actions consume excessive height"
            sel.screenshot(path=str(OUT/f"{width}-selection-controls.png"),animations="disabled")
            page.locator(".advanced-results").screenshot(path=str(OUT/f"{width}-selected-results.png"),animations="disabled")
            sel.get_by_role("button",name="Save selected to portfolio").click()
            expect(sel.get_by_role("status")).to_contain_text("2 new records saved")
            sel.get_by_role("button",name="Save selected to portfolio").click()
            expect(sel.get_by_role("status")).to_contain_text("0 new records saved; 2 already")
            saved=page.evaluate("(key)=>JSON.parse(localStorage.getItem(key))",KEY)
            assert [r["ccn"] for r in saved]==selected_ids and all(set(r)=={"source","state","ccn","name","release"} for r in saved)
            sel.get_by_role("button",name="Save and compare selected").click()
            page.locator('.comparison-table[data-records="2"]').wait_for()
            assert "2 exact published records resolved" in page.locator(".comparison-status").inner_text()
            page.get_by_role("link",name="Back to discovery results").click()
            status.wait_for()
            assert urlsplit(page.url).fragment==origin and checks.count()==25
            assert not any(c.is_checked() for c in checks.all())
            sel.get_by_role("link",name="Open saved portfolio").click()
            expect(page.locator(".portfolio-count")).to_contain_text("2 saved source records")
            page.get_by_role("link",name="Return to discovery results").click()
            status.wait_for()
            assert urlsplit(page.url).fragment==origin
            sel.get_by_role("button",name="Select all eligible on page").click()
            assert all(c.is_checked() for c in checks.all())
            expect(sel.get_by_role("button",name="Save and compare selected")).to_be_disabled()
            sel.get_by_role("button",name="Clear selection").click()
            assert not any(c.is_checked() for c in checks.all())
            # Fail closed on corrupt local storage without breaking selected public CSV.
            page.evaluate("(key)=>localStorage.setItem(key,'{broken')",KEY)
            checks.nth(0).check()
            sel.get_by_role("button",name="Save selected to portfolio").click()
            expect(sel.get_by_role("status")).to_contain_text("Unable to save selection")
            assert page.evaluate("(key)=>localStorage.getItem(key)",KEY)=="{broken"
            page.evaluate("(key)=>localStorage.removeItem(key)",KEY)
            page.get_by_role("link",name="Next",exact=True).click()
            status.wait_for()
            assert "page=2" in page.url and not any(c.is_checked() for c in checks.all())
            assert not errors,errors
            context.close()
        # On partial availability, preserve existing no-export policy.
        context=browser.new_context();page=context.new_page()
        page.route("**/web/public-directory/nursing.json",lambda r:r.fulfill(status=503,body="unavailable"))
        page.goto(URL+"#advanced?source=all&state=NY&run=1")
        page.locator('.advanced-status[data-complete="false"]').wait_for()
        assert page.locator(".advanced-selection").count()==0
        assert page.get_by_role("button",name="Export current page (CSV)").count()==0
        context.close();browser.close()
    print("DISCOVERY_PORTFOLIO_BROWSER_PASS",flush=True)
finally:
    server.terminate();server.wait(timeout=5)
