"""Verify actual CMS home-health count-only addition, with loopback fault injection."""
from contextlib import contextmanager
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
from threading import Thread
from urllib.parse import urlencode,urlsplit

from playwright.sync_api import expect,sync_playwright

ROOT=Path(__file__).resolve().parents[1]
PACK="web/home-health-service-zip-counts.json"
DIR="web/public-directory/home-health.json"
PANEL=".hha-national-zip"
ASSETS={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in ("index.html","web/pages.js","web/pages.css",PACK,DIR)}
DATA=json.loads((ROOT/PACK).read_bytes())
ROWS=json.loads((ROOT/DIR).read_bytes())["records"]
SAMPLE=next(r for r in ROWS if r["ccn"]=="027002")
PEER=next(r for r in ROWS if DATA["records"][r["ccn"]]>1 and r["state"]!=SAMPLE["state"])
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"home-health-national-zip"
OUT.mkdir(exist_ok=True)

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

@contextmanager
def entry(live):
    if live:
        yield "https://jeremyhennessy.github.io/FacilitySignal/"
        return
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as httpd:
        Thread(target=httpd.serve_forever,daemon=True).start()
        try:
            yield f"http://127.0.0.1:{httpd.server_port}/"
        finally:
            httpd.shutdown()

def profile(base,row,section="services",source="home-health",state=None):
    return base+"#detail?"+urlencode(dict(source=source,id=row["ccn"],state=state or row["state"],section=section))

def run():
    live="--live" in sys.argv
    assert ASSETS[PACK]=="e69a8ed6b73825728a958a2d877f670aca62b4495faf0922d79649fa0bdf47db"
    assert DATA["public_home_health_directory_sha256"]==ASSETS[DIR]
    assert set(DATA["records"])=={r["ccn"] for r in ROWS}
    with entry(live) as base, sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            p=browser.new_page(viewport={"width":width,"height":900},service_workers="block")
            responses,requests,errors=[],[],[]
            p.on("response",lambda r:responses.append(r))
            p.on("request",lambda r:requests.append(r.url))
            p.on("pageerror",lambda e:errors.append(str(e)))
            start=base+("?utm_source=chatgpt.com" if width in (390,1024) else "")
            p.goto(profile(start,SAMPLE,"summary"))
            expect(p.get_by_role("heading",name="Provider identity")).to_be_visible()
            assert not any(PACK in url for url in requests)
            p.get_by_role("link",name="Services & capacity",exact=True).click()
            panel=p.locator(PANEL)
            expect(panel.locator("dd")).to_have_text("1")
            expect(p.locator(".hha-profile")).to_have_attribute("data-evidence","qualified")
            for f,digest in ASSETS.items():
                uri=start if f=="index.html" else base+f+("?v="+digest[:16] if f in (PACK,"web/pages.js","web/pages.css") else "")
                rs=[r for r in responses if r.url==uri and r.ok]
                assert rs and sha256(rs[-1].body()).hexdigest()==digest,f
            expect(panel.get_by_role("link",name="CMS Home Health Care ZIP Codes")).to_have_attribute("href","https://data.cms.gov/provider-data/dataset/m5eg-upu5")
            assert re.search(r"\b[0-9]{5}\b",panel.inner_text()) is None
            assert p.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            panel.screenshot(path=str(OUT/f"{width}-sample.png"))
            p.go_back()
            expect(p.get_by_role("heading",name="Provider identity")).to_be_visible()
            expect(panel).to_have_count(0)
            p.go_forward()
            expect(panel.locator("dd")).to_have_text("1")
            p.reload()
            expect(panel.locator("dd")).to_have_text("1")
            p.goto(profile(start,PEER))
            expect(panel.locator("dd")).to_have_text(f'{DATA["records"][PEER["ccn"]]:,}')
            panel.screenshot(path=str(OUT/f"{width}-peer.png"))
            count=sum(PACK in url for url in requests)
            p.goto(profile(start,SAMPLE,state="FL"))
            expect(p.get_by_text("No matching source record returned.",exact=True)).to_be_visible()
            expect(panel).to_have_count(0)
            p.goto(profile(start,{"ccn":"001500","state":"AZ"},source="hospice"))
            expect(p.locator(".hospice-national-zip dd")).to_have_text("96")
            expect(panel).to_have_count(0)
            assert sum(PACK in url for url in requests)==count and not errors
            assert all(urlsplit(u).netloc==urlsplit(base).netloc for u in requests)
            p.close()
        if not live:
            for case in ("missing","corrupt"):
                p=browser.new_page(viewport={"width":390,"height":900})
                p.route("**/"+PACK+"?*",lambda r:r.fulfill(status=404 if case=="missing" else 200,content_type="application/json",body="{}"))
                p.goto(profile(base,SAMPLE))
                expect(p.get_by_text("Historical home health service ZIP evidence unavailable. No count inferred.",exact=True)).to_be_visible()
                expect(p.locator(PANEL)).to_have_count(0)
                expect(p.locator(".hha-profile")).to_have_attribute("data-evidence","qualified")
                p.close()
        browser.close()
    print("HHA_NATIONAL_ZIP_COUNT_BROWSER_PASS", "live" if live else "local", PEER["ccn"], DATA["records"][PEER["ccn"]])

if __name__=="__main__":
    run()
