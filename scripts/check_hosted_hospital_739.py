"""Focused public readback. Does not replace the production suite."""
import hashlib
import os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from scripts import check_nursing_review as review

ROOT="https://jeremyhennessy.github.io/FacilitySignal/"
OUT=Path(os.environ["RUNNER_TEMP"])/"public-739"
OUT.mkdir()
PIN="fc59de7cf7d583fca8d8d721844b64beccb50386a44138b9b65f0d153f01f52a"

def observe(page):
    def response(r):
        if r.status >= 400:
            print("HTTP",r.status,urlsplit(r.url).path)
    page.on("response",response)
    page.on("requestfailed",lambda r: print("Request failed",urlsplit(r.url).path,r.failure))
    page.on("pageerror",lambda e: print("Page exception",str(e)[:120]))

class ObservedBrowser:
    def __init__(self,browser):
        self.browser=browser

    def new_context(self,**kwargs):
        ctx=self.browser.new_context(**kwargs)
        ctx.on("page",observe)
        return ctx

def hospital(browser,width):
    ctx=browser.new_context(viewport={"width":width,"height":900},service_workers="block")
    page=ctx.new_page()
    observe(page)
    def capture(locator,name):
        locator.scroll_into_view_if_needed()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        page.screenshot(path=OUT/f"{width}-{name}.png",animations="disabled")
    try:
        for query in ["","?utm_source=chatgpt.com"]:
            base=ROOT+"product/"+query
            with page.expect_response(lambda r:r.url.startswith(ROOT+"product/product.js?")) as response:
                page.goto(base+"#facility?source=hospital&state=AL&ccn=010138")
            assert hashlib.sha256(response.value.body()).hexdigest()==PIN
            panel=page.locator("#hospital-dossier-cmp-links[data-ready=true]")
            for warm in (False,True):
                if warm:
                    page.reload()
                expect(panel.locator("tbody tr")).to_have_count(1,timeout=45000)
                expect(panel.get_by_role("link",name="Action row 5767",exact=True)).to_be_visible()
                link=panel.get_by_role("link",name="Open CMP notice reference 22.1",exact=True)
                expect(link).to_be_visible()
            link.press("Enter")
            expect(page.locator("#cmp-exact-reference").get_by_role("heading",name="Hill Hospital of Sumter County",exact=True)).to_be_visible(timeout=20000)
            page.go_back()
            expect(link).to_be_visible(timeout=20000)
            suffix="-utm" if query else ""
            capture(panel,"linked"+suffix)
            page.goto(base+"#hpt-enforcement?state=AL&case=1388&action=CMP+Notice&q=Hill+Hospital&date=mdy_only")
            actions=page.locator("#hpt-enforcement-results")
            expect(actions.locator("tbody tr")).to_have_count(1,timeout=20000)
            actions.get_by_role("link",name="Open CMS action row 5767",exact=True).press("Enter")
            expect(actions.get_by_text("CMS action row 5767 · CMP Notice",exact=True)).to_be_visible()
            page.go_back()
            expect(page.locator("input[name=hpt_q]")).to_have_value("Hill Hospital")
            expect(actions.locator("tbody tr")).to_have_count(1)
            capture(actions,"returned"+suffix)
        print("Hospital check passed",width)
    finally:
        ctx.close()

with sync_playwright() as driver,driver.chromium.launch() as browser:
    failures=[]
    for check in ("survey","hospital"):
        for width in (390,1440,768,1024,1920,2560,3440):
            print(check,width)
            try:
                if check=="survey":
                    review.surveys(ObservedBrowser(browser),width,ROOT,OUT)
                else:
                    hospital(browser,width)
            except Exception as exc:
                print(type(exc).__name__,str(exc)[:450])
                failures.append((check,width))
    if failures:
        raise RuntimeError(failures)
