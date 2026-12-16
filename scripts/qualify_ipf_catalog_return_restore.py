"""Branch-only Chromium qualification for the exact public IPF catalog return (#746)."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit
from playwright.sync_api import expect, sync_playwright
from scripts import qualify_building_source_row_link_restore as sealed

ROOT=Path(__file__).resolve().parents[1]
PIN="b2f0698648ef9c966b92c216d2cd10169f52eb78483df41f664e4d08a3003a76"
INDEX_BLOB="ae744104aaccea3d502b85b21144d01a2870a731"
CAT="#hospital-catalog-quality?"
IPF=CAT+urlencode(dict(kind="catalog-ipf-facility",state="NC"))
ASC=CAT+urlencode(dict(kind="catalog-asc-quality-facility",state="MD"))
SOURCE="web/cms-hospital-catalog/shards/catalog-ipf-facility-matched-NC.json"
ASC_SOURCE="web/cms-held-factual-asc/shards/catalog-asc-quality-facility-unmatched-MD.json"

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*_):
        pass

def fields(hash_value):
    return parse_qs(hash_value.split("?",1)[1])

def location(page):
    return page.evaluate("location.hash")

def main():
    gate=sealed.gate
    gate.require(os.environ.get("GITHUB_EVENT_NAME")=="pull_request"
                 and not os.environ.get("AZURE_STORAGE_KEY"),"public read-only qualification")
    sealed.apply_exact_profile()
    out=Path(os.environ["RUNNER_TEMP"])
    captures=out/"ipf-catalog-return-746"
    captures.mkdir()
    with TemporaryDirectory(dir=out) as folder:
        site=Path(folder)
        before=gate.restore(out/"portfolio-sealed"/"artifact.tar",site)
        js=(ROOT/"product/product.js").read_bytes()
        index=(ROOT/"product/index.html").read_bytes()
        gate.require(hashlib.sha256(js).hexdigest()==PIN and
            hashlib.sha1(("blob "+str(len(index))+"\0").encode()+index).hexdigest()==INDEX_BLOB
            and ("product.js?v="+PIN[:16]).encode() in index,"exact JS and HTML candidate")
        src=json.loads((site/SOURCE).read_bytes())
        row=next(r for r in src["rows"] if r[0]==940)
        values=[src["dictionary"][i] for i in row[1:]]
        gate.require("340002" in values and any("MEMORIAL MISSION" in v.upper() for v in values),
                     "raw ordinal 940 matches exact reported CCN and facility")
        for rel,raw in (("product/index.html",index),("product/product.js",js)):
            (site/rel).write_bytes(raw)
        after=gate.inventory(site)
        gate.require(set(before)==set(after) and
            {k for k in before if before[k]!=after[k]}=={"product/index.html","product/product.js"},
            "only two overlays")
        records=[]
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=site)) as server:
            runner=Thread(target=server.serve_forever,daemon=True)
            runner.start()
            origin=f"http://127.0.0.1:{server.server_port}"
            try:
                with sync_playwright() as pw,pw.chromium.launch() as browser:
                    for w in gate.WIDTHS:
                        ctx=browser.new_context(viewport=dict(width=w,height=900),service_workers="block")
                        page=ctx.new_page()
                        catalog=page.locator("main[data-ready=hospital-catalog-quality] #catalog-research-results")
                        result=catalog.locator("tbody tr").filter(has=page.get_by_role("button",name="View ASC/IPF source row 940",exact=True))
                        dossier=page.locator("main[data-ready=facility] .dossier-header")
                        back=page.get_by_role("link",name="Back to research",exact=True)
                        pin=origin+"/"+SOURCE+"?v="+before[SOURCE][:16]
                        try:
                            with page.expect_response(lambda r:urlsplit(r.url).path=="/product/product.js") as resp, page.expect_response(pin) as source:
                                page.goto(origin+"/product/"+IPF)
                            gate.require(hashlib.sha256(resp.value.body()).hexdigest()==PIN
                                       and hashlib.sha256(source.value.body()).hexdigest()==before[SOURCE],
                                       "served exact script and source")
                            expect(catalog).to_be_visible(timeout=30000)
                            page.locator('input[name="catalog_q"]').fill("MEMORIAL MISSION")
                            page.locator('select[name="catalog_sort"]').select_option("field:1")
                            page.get_by_role("button",name="Apply ASC/IPF filters").click()
                            expect(result).to_be_visible()
                            filtered=location(page)
                            gate.require(fields(filtered).get("q")==["MEMORIAL MISSION"] and
                                         fields(filtered).get("sort")==["field:1"],"applied filter in URL")
                            view=result.get_by_role("button",name="View ASC/IPF source row 940",exact=True)
                            view.click()
                            expect(catalog.get_by_role("heading",name="ASC/IPF source record 940",exact=True)).to_be_visible()
                            gate.require(location(page)==filtered and page.evaluate(
                                "document.documentElement.scrollWidth<=innerWidth+1"),"source details preserve bookmark")
                            page.screenshot(path=captures/f"{w}-source.png",animations="disabled")
                            provider=result.locator('a[href^="#facility?"]')
                            href=provider.get_attribute("href")
                            gate.require(fields(href).get("ccn")==["340002"] and
                                         fields(href).get("return")==[filtered],"exact dossier and nested return")
                            provider.click()
                            expect(dossier).to_be_visible(timeout=30000)
                            expect(dossier).to_contain_text("340002")
                            expect(back).to_have_attribute("href",filtered)
                            page.go_back()
                            expect(result).to_be_visible(timeout=30000)
                            gate.require(location(page)==filtered,"native back")
                            page.go_forward()
                            expect(dossier).to_contain_text("340002",timeout=30000)
                            back.click()
                            expect(result).to_be_visible(timeout=30000)
                            gate.require(location(page)==filtered,"explicit dossier return")
                            page.goto(origin+"/product/?utm_source=chatgpt.com"+filtered)
                            expect(result).to_be_visible(timeout=30000)
                            page.reload()
                            expect(result).to_be_visible(timeout=30000)
                            expect(page.locator('input[name="catalog_q"]')).to_have_value("MEMORIAL MISSION")
                            expect(page.locator('select[name="catalog_sort"]')).to_have_value("field:1")
                            page.screenshot(path=captures/f"{w}-warm.png",animations="disabled")
                            page.goto(origin+"/product/"+ASC)
                            expect(catalog.locator("tbody tr").first).to_be_visible(timeout=30000)
                            expect(catalog.locator('a[href^="#facility?"]')).to_have_count(0)
                            expect(catalog.locator("tbody tr").first).to_contain_text("Unlinked")
                            records.append(dict(width=w,ordinal=940,state="NC",ccn="340002",filtered=filtered,
                                                unlinked_asc=True,warm_reload=True))
                        finally:
                            ctx.close()
            finally:
                server.shutdown()
                runner.join()
        gate.require(len(records)==7,"all seven release widths")
        (captures/"report.json").write_text(json.dumps(dict(status="PASS",scope="candidate",
            records=records,product_sha256=PIN,source_tar=gate.TAR,source_sha256=before[SOURCE],
            asc_sha256=before[ASC_SOURCE],public_promotion=False),sort_keys=True)+"\n")

if __name__=="__main__":
    main()
