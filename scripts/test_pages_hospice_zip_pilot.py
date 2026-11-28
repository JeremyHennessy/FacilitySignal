"""Exact local four-width hospice ZIP-count profile pilot; no external requests."""
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from threading import Thread
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"hospice-zip-pilot"
OUT.mkdir(exist_ok=True)
DIR="web/public-directory/hospice.json"
RECEIPT="web/hospice-service-zip-pilot-receipt.json?v=150a3d75c0b89474"
PILOT=".hospice-zip-pilot"
F=ROOT/DIR
PIN=sha256(F.read_bytes()).hexdigest()
assert PIN=="3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4"
ASSETS={path:sha256((ROOT/path).read_bytes()).hexdigest() for path in ("index.html","web/pages.js","web/pages.css")}
ROWS=json.loads(F.read_text())["records"]
SAMPLE=next(r for r in ROWS if r["ccn"]=="001500" and r["state"]=="AZ")
PEER=next(r for r in ROWS if r["ccn"]!="001500" and r["state"]=="AZ")
OTHER=json.loads((ROOT/"web/public-directory/hospital.json").read_text())["records"][0]
SOURCE="https://data.cms.gov/provider-data/dataset/95rg-2usp"


def profile(base,row,source="hospice",section="services",state=None):
    return base+"#detail?"+urlencode({"source":source,"id":row["ccn"],"state":state or row["state"],"section":section})


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source,outputfile)
        except (BrokenPipeError,ConnectionResetError):
            pass


with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as w:
        browser=w.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            page=browser.new_page(viewport={"width":width,"height":900},service_workers="block")
            requested,responses,errors,outside=[],[],[],[]
            def local_only(route):
                if urlsplit(route.request.url).netloc!=urlsplit(base).netloc:
                    outside.append("unexpected external request")
                    route.abort()
                else:
                    route.continue_()
            page.route("**/*",local_only)
            page.on("request",lambda req:requested.append(req.url))
            page.on("response",lambda res:responses.append(res))
            page.on("pageerror",lambda err:errors.append(str(err)))
            entry=base+("?utm_source=chatgpt.com" if width in (390,1024) else "")
            page.goto(profile(entry,SAMPLE,section="summary"))
            expect(page.get_by_role("heading",name="Provider identity")).to_be_visible()
            assert page.locator(PILOT).count()==0
            assert requested.count(base+DIR)==1
            for path,digest in ASSETS.items():
                url=entry if path=="index.html" else base+path+"?v="+digest[:16]
                actual=[r for r in responses if r.url==url and r.ok]
                assert actual and sha256(actual[-1].body()).hexdigest()==digest
            requested.clear()
            responses.clear()
            page.get_by_role("link",name="Services & capacity",exact=True).click()
            panel=page.locator(PILOT)
            expect(panel.get_by_role("heading",name="Historical hospice service ZIPs")).to_be_visible()
            expect(panel.locator("dd")).to_have_text("96")
            assert panel.locator("dl dt").all_inner_texts()==["Distinct ZIPs in CMS service records"]
            expect(panel.get_by_text("One-provider evidence pilot · CMS release November 20, 2026",exact=True)).to_be_visible()
            expect(panel.get_by_text("does not establish current availability",exact=False)).to_be_visible()
            expect(panel.get_by_role("link",name="CMS Hospice ZIP Data")).to_have_attribute("href",SOURCE)
            assert re.search(r"\b[0-9]{5}\b",panel.inner_text()) is None
            assert requested.count(base+DIR)==2
            expect(panel.get_by_role("link",name="Dated qualification receipt")).to_have_attribute("href",RECEIPT)
            assert requested.count(base+RECEIPT)==1
            proof=[r for r in responses if r.url==base+RECEIPT and r.ok]
            assert len(proof)==1 and sha256(proof[0].body()).hexdigest()=="150a3d75c0b8947490b6a337451c7d012eb19336b7bdb8ac6162dbcecae19923"
            served=[r for r in responses if r.url==base+DIR and r.ok]
            assert len(served)==2 and all(sha256(r.body()).hexdigest()==PIN for r in served)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            panel.screenshot(path=str(OUT/f"{width}-pilot-panel.png"))
            page.screenshot(path=str(OUT/f"{width}-profile-full.png"),full_page=True)
            page.reload()
            expect(panel.locator("dd")).to_have_text("96")
            page.go_back()
            expect(page.get_by_role("heading",name="Provider identity")).to_be_visible()
            expect(panel).to_have_count(0)
            page.go_forward()
            expect(panel.locator("dd")).to_have_text("96")

            requested.clear()
            page.goto(profile(entry,PEER))
            expect(page.get_by_role("heading",name="Reported capacity and service evidence")).to_be_visible()
            expect(panel).to_have_count(0)
            assert page.locator("[data-hospice-zip-pilot]").count()==0 and requested.count(base+DIR)==1
            assert base+RECEIPT not in requested

            requested.clear()
            page.goto(profile(entry,SAMPLE,state="NY"))
            expect(page.get_by_text("No matching source record returned.")).to_be_visible()
            expect(panel).to_have_count(0)
            assert requested.count(base+DIR)==1

            requested.clear()
            page.goto(profile(entry,OTHER,source="hospital"))
            expect(page.get_by_role("heading",name="Reported capacity and service evidence")).to_be_visible()
            expect(panel).to_have_count(0)
            assert not any(DIR in url for url in requested)
            assert not outside and not errors
            page.close()

        # The unmodified base profile can load but a distinct optional-pin
        # verification failure must hide the exact pilot instead of showing 96.
        page=browser.new_page(viewport={"width":390,"height":900},service_workers="block")
        number=[]
        def drift(route):
            number.append(1)
            if len(number)==1:
                route.continue_()
            else:
                route.fulfill(status=200,content_type="application/json",body='{}')
        page.route("**/"+DIR,drift)
        page.goto(profile(base,SAMPLE))
        expect(page.get_by_role("heading",name="Reported capacity and service evidence")).to_be_visible()
        expect(page.locator('[data-hospice-zip-pilot="unavailable"]')).to_be_visible()
        expect(page.locator(PILOT)).to_have_count(0)
        assert len(number)==2
        page.close()
        page=browser.new_page(viewport={"width":390,"height":900},service_workers="block")
        page.route("**/web/hospice-service-zip-pilot-receipt.json?*",lambda route:route.fulfill(status=200,content_type="application/json",body="{}"))
        page.goto(profile(base,SAMPLE))
        expect(page.locator('[data-hospice-zip-pilot="unavailable"]')).to_be_visible()
        expect(page.locator(PILOT)).to_have_count(0)
        page.close()
        browser.close()
    server.shutdown()
print("HOSPICE_ZIP_COUNT_PILOT_BROWSER_PASS")
