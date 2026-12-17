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
PIN="5bb5b5ed690884c37ad5830d9c9167d7919e6689dbca9e60a80c698e427887d4"

def observe(page):
    def response(r):
        if r.status >= 400:
            print("HTTP",r.status,urlsplit(r.url).path)
    page.on("response",response)
    page.on("requestfailed",lambda r: print("Request failed",urlsplit(r.url).path,r.failure))
    page.on("pageerror",lambda e: print("Page exception",str(e)[:120]))

with sync_playwright() as driver, driver.chromium.launch() as browser:
    for width in (1440,390,768):
        ctx=browser.new_context(viewport={"width":width,"height":900},service_workers="block")
        page=ctx.new_page()
        observe(page)
        with page.expect_response(lambda r:r.url.startswith(ROOT+"product/product.js?")) as response:
            page.goto(ROOT+"product/#hha-regulatory?state=all")
        assert hashlib.sha256(response.value.body()).hexdigest()==PIN
        scope='#hha-regulatory-history[data-jurisdiction="all"]'
        page.locator(scope+'[data-ready="true"], '+scope+'[data-ready="error"]').wait_for(timeout=120000)
        page.screenshot(path=OUT/f"{width}-hha.png")
        assert page.locator(scope).get_attribute("data-ready")=="true"
        assert page.locator("#hha-results").get_attribute("data-rows")=="134770"
        print("HHA live verified",width,134770)
        ctx.close()
