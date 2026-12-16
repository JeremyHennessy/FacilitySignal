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

with sync_playwright() as driver, driver.chromium.launch() as browser:
    for width in (390,1440):
        ctx=browser.new_context(viewport={"width":width,"height":900},service_workers="block")
        page=ctx.new_page()
        observe(page)
        files={}
        def record(response):
            path=urlsplit(response.url).path
            if "/cms-held-factual-asc/shards/" in path and response.status==200:
                files[path.split("/")[-1]]=response
        page.on("response",record)
        with page.expect_response(lambda r:r.url.startswith(ROOT+"product/product.js?")) as response:
            page.goto(ROOT+"product/#hospital-catalog-quality?kind=catalog-asc-quality-facility")
        assert hashlib.sha256(response.value.body()).hexdigest()==PIN
        result=page.locator("#catalog-research-results")
        expect(result.locator("tbody tr")).to_have_count(25,timeout=45000)
        assert len(files)==54
        key="catalog-asc-quality-facility-unmatched-MD.json"
        assert hashlib.sha256(files[key].body()).hexdigest()=="d59c21a2b9ca7fc679da229fd23dbe5b5b66836c1ab02e933da239d4bb027772"
        assert result.locator("a[href^='#facility']").count()==0
        page.screenshot(path=OUT/f"{width}-asc.png")
        print("ASC live verified",width,len(files))
        ctx.close()
