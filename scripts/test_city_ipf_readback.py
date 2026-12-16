"""Focused public readback. Does not replace the production suite."""
import hashlib
import os
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright, expect
from scripts import check_nursing_review as review

ROOT="https://jeremyhennessy.github.io/FacilitySignal/"
OUT=Path(os.environ["RUNNER_TEMP"])/"public-check"
OUT.mkdir()
PIN="df29d25dcc6285a2ce17d8e0905a5dc3b08c08a09a8777be4132f9d80e0e4cfd"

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

with sync_playwright() as driver, driver.chromium.launch() as browser:
    failures=[]
    for width in (390,1440,768,1024,1920,2560,3440):
        print("Survey",width)
        try:
            review.surveys(ObservedBrowser(browser),width,ROOT,OUT)
        except Exception as exc:
            print(type(exc).__name__,str(exc)[:360])
            failures.append(("survey",width))
        ctx=browser.new_context(viewport={"width":width,"height":900},service_workers="block")
        page=ctx.new_page()
        observe(page)
        try:
            with page.expect_response(lambda r:r.url.startswith(ROOT+"product/product.js?")) as response:
                page.goto(ROOT+"product/#dialysis-services")
            assert hashlib.sha256(response.value.body()).hexdigest()==PIN
            expect(page.get_by_role("heading",name="2,194 matching source records")).to_be_visible(timeout=30000)
            page.screenshot(path=OUT/f"{width}-dialysis.png")
            page.goto(ROOT+"product/#hospital-catalog-quality?kind=catalog-asc-quality-facility")
            expect(page.locator("#catalog-research-results tbody tr")).to_have_count(25,timeout=45000)
            page.screenshot(path=OUT/f"{width}-asc.png")
        except Exception as exc:
            print(type(exc).__name__,str(exc)[:360])
            failures.append(("clinical",width))
        finally:
            ctx.close()
    if failures:
        raise RuntimeError(failures)
