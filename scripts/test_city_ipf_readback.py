import os,hashlib
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright,expect
base='https://jeremyhennessy.github.io/FacilitySignal/'
out=Path(os.environ["RUNNER_TEMP"])/"public-check"
out.mkdir()
require=lambda ok,why: None if ok else (_ for _ in ()).throw(ValueError(why))
def verify_catalog_return(browser, base, width, query, out):
    ctx = browser.new_context(viewport={"width":width,"height":900},service_workers="block")
    try:
        page = ctx.new_page()
        page.on("response",lambda r:print(r.status,urlsplit(r.url).path) if r.status>=400 else None)
        with page.expect_response(lambda r:r.url.startswith(base+"product/product.js?")) as response:
            page.goto(base+"product/"+query+"#hospital-catalog-quality?kind=catalog-ipf-facility&state=NC")
        assert hashlib.sha256(response.value.body()).hexdigest()=="b2f0698648ef9c966b92c216d2cd10169f52eb78483df41f664e4d08a3003a76"
        search = page.locator("input[name=catalog_q]")
        order = page.locator("select[name=catalog_sort]")
        search.fill("MEMORIAL MISSION")
        order.select_option("field:1")
        page.get_by_role("button",name="Apply ASC/IPF filters",exact=True).click()
        row = page.locator("#catalog-research-results tbody tr").filter(has_text="940").first
        link = row.locator("a").first
        expect(link).to_be_visible()
        origin = "#"+urlsplit(page.url).fragment
        require("MEMORIAL+MISSION" in origin and "field%3A1" in origin and
                "ccn=340002" in link.get_attribute("href"),"applied psychiatric catalog search")
        link.click()
        back = page.get_by_role("link",name="Back to research",exact=True).first
        expect(back).to_have_attribute("href",origin)
        back.click()
        expect(search).to_have_value("MEMORIAL MISSION")
        expect(order).to_have_value("field:1")
        expect(link).to_be_visible()
        page.reload()
        expect(link).to_be_visible()
        row.scroll_into_view_if_needed()
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"catalog width")
        page.screenshot(path=out/f"{width}-ipf-return-{'utm' if query else 'ordinary'}.png")
    finally:
        ctx.close()



with sync_playwright() as driver, driver.chromium.launch() as browser:
    for width in (390,768,1024,1440,1920,2560,3440):
        for query in ("","?utm_source=chatgpt.com"):
            verify_catalog_return(browser,base,width,query,out)
