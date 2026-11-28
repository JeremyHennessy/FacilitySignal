"""Verify exact historical nursing fire handoff, using retained public evidence only."""
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"nursing-fire-handoff"
OUT.mkdir(exist_ok=True)
CYCLE="web/nursing-cycle1-fire-summary.json"
ASSETS={p:sha256((ROOT/p).read_bytes()).hexdigest() for p in ("index.html","web/pages.js","web/pages.css")}
RAW=(ROOT/CYCLE).read_bytes()
DATA=json.loads(RAW)["records"]
DIR={r["ccn"]:r for r in json.loads((ROOT/"web/public-directory/nursing.json").read_bytes())["records"]}
FIRE={r["ccn"]:r["citation_rows"] for r in json.loads((ROOT/"web/public-directory/nursing-fire.json").read_bytes())["records"]}
EXPECTED={ccn for ccn,r in DIR.items() if r["state"]=="NY" and 100<=int(r["capacity"] or 0)<=199 and FIRE.get(ccn,0)>=10}
assert len(EXPECTED)==175
ZERO=next(DIR[k] for k,v in DATA.items() if v==0 and FIRE.get(k,0)>0)
BLANK=next(DIR[k] for k,v in DATA.items() if v is None)
OTHER=json.loads((ROOT/"web/public-directory/hospital.json").read_bytes())["records"][0]
FILTER={"source":"nursing","state":"NY","min":100,"max":199,"min_fire_rows":10,"run":1}
NEW=".advanced-dated-fire-link"
PANEL=".nursing-cycle-fire"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
    def copyfile(self,source,outputfile):
        try:super().copyfile(source,outputfile)
        except (BrokenPipeError,ConnectionResetError):pass


def detail(base,row,source="nursing",state=None,section="compliance",evidence="cycle1-fire"):
    return base+"#detail?"+urlencode({"source":source,"id":row["ccn"],"state":row["state"] if state is None else state,
                                    "section":section,"evidence":evidence})


with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    url=f"http://127.0.0.1:{server.server_port}/"
    digest=sha256(RAW).hexdigest()
    expected_url=url+CYCLE+"?v="+digest[:16]
    with sync_playwright() as w:
        b=w.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            page=b.new_page(viewport={"width":width,"height":900},service_workers="block")
            network,errors,external=[],[],[]
            def gate(route):
                if urlsplit(route.request.url).netloc==urlsplit(url).netloc:
                    route.continue_()
                else:
                    external.append(True)
                    route.abort()
            page.route("**/*",gate)
            page.on("response",lambda r:network.append(r))
            page.on("pageerror",lambda e:errors.append(str(e)))
            entry=url+("?utm_source=chatgpt.com" if width in (390,1024) else "")
            page.goto(entry+"#advanced?"+urlencode(FILTER))
            expect(page.locator('.advanced-status[data-complete="true"]')).to_have_attribute("data-total","175")
            for asset,asset_digest in ASSETS.items():
                full_url=entry if asset=="index.html" else url+asset+"?v="+asset_digest[:16]
                response=next(r for r in network if r.ok and r.url==full_url)
                assert sha256(response.body()).hexdigest()==asset_digest
            assert not any(r.url==expected_url for r in network)
            expect(page.get_by_text("It is not the multi-cycle count used by these filters.",exact=False)).to_be_visible()
            rows=page.locator(".advanced-results tbody tr")
            expect(rows).to_have_count(25)
            for row in rows.all():
                ccn=row.locator("td:first-child small").inner_text()
                assert ccn in EXPECTED
                assert row.locator("td:nth-child(5)").inner_text()==f"{FIRE[ccn]:,}"
                assert row.locator(NEW+" a").count()==1
                assert "cycle1-fire" not in row.locator("td:first-child a").first.get_attribute("href")
            page.get_by_role("link",name="Next",exact=True).click()
            expect(page.get_by_text("Page 2 ·",exact=False)).to_be_visible()
            origin=urlsplit(page.url).fragment
            row=rows.first
            key=row.locator("td:first-child small").inner_text()
            href=row.locator(NEW+" a").get_attribute("href")
            state=parse_qs(href.split("?",1)[1])
            assert state=={"source":["nursing"],"id":[key],"state":["NY"],"section":["compliance"],
                           "evidence":["cycle1-fire"],"return":["#"+origin]}
            row.locator("td:first-child").screenshot(path=str(OUT/f"{width}-fire-source-link.png"))
            before=sum(r.url==expected_url for r in network)
            with page.expect_response(lambda r:r.url==expected_url) as received:
                row.locator(NEW+" a").click()
            panel=page.locator(PANEL)
            expect(panel).to_have_attribute("data-evidence","qualified")
            value=DATA[key]
            expect(panel.locator("[data-count-state] dd")).to_have_text("0 (reported zero)" if value==0 else f"{value:,}")
            expect(panel.locator("summary")).to_be_focused()
            assert received.value.ok and sha256(received.value.body()).hexdigest()==digest
            assert sum(r.url==expected_url for r in network)==before+1
            assert panel.locator("summary").evaluate("(e)=>e.getBoundingClientRect().top>=0&&e.getBoundingClientRect().top<innerHeight")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            panel.screenshot(path=str(OUT/f"{width}-fire-exact-panel.png"))
            page.screenshot(path=str(OUT/f"{width}-fire-exact-full.png"),full_page=True)
            page.reload()
            expect(panel).to_have_attribute("data-evidence","qualified")
            page.go_back()
            expect(page.get_by_text("Page 2 ·",exact=False)).to_be_visible()
            assert urlsplit(page.url).fragment==origin
            page.go_forward()
            expect(panel).to_have_attribute("data-evidence","qualified")
            page.get_by_role("link",name="Back to results",exact=True).click()
            expect(page.get_by_text("Page 2 ·",exact=False)).to_be_visible()
            assert urlsplit(page.url).fragment==origin
            assert page.locator("input[name=min_fire_rows]").input_value()=="10"

            if width==390:
                normal=entry+"#advanced?"+urlencode({"source":"nursing","state":"NY","run":1})
                page.goto(normal)
                expect(page.locator(".advanced-results")).to_be_visible()
                expect(page.locator(NEW)).to_have_count(0)
                page.locator(".advanced-results tbody tr td:first-child a").first.click()
                expect(page.get_by_role("heading",name="Provider identity")).to_be_visible()
                expect(panel).to_have_count(0)
                page.goto(detail(entry,ZERO))
                expect(panel.locator('[data-count-state="reported-zero"] dd')).to_have_text("0 (reported zero)")
                page.goto(detail(entry,BLANK))
                expect(panel.locator('[data-count-state="not-reported"] dd')).to_have_text("Count not reported")
                before=sum(r.url==expected_url for r in network)
                page.goto(detail(entry,ZERO,evidence="wrong-token"))
                expect(panel.locator("summary")).to_be_visible()
                assert not panel.evaluate("(e)=>e.open")
                page.goto(detail(entry,ZERO,state="NY" if ZERO["state"]!="NY" else "CA"))
                expect(page.get_by_text("No matching source record returned.",exact=True)).to_be_visible()
                expect(panel).to_have_count(0)
                page.goto(detail(entry,OTHER,source="hospital"))
                expect(page.get_by_role("heading",name="Compliance evidence")).to_be_visible()
                expect(panel).to_have_count(0)
                assert sum(r.url==expected_url for r in network)==before
                page.route("**/"+CYCLE+"?*",lambda r:r.fulfill(status=200,content_type="application/json",body="{}"))
                page.goto(detail(entry,ZERO))
                expect(panel).to_have_attribute("data-evidence","unavailable")
                expect(panel.locator("[data-count-state]")).to_have_count(0)
                expect(panel.get_by_text("No count or compliance status inferred.",exact=False)).to_be_visible()
            assert not errors and not external
            page.close()
        b.close()
    server.shutdown()
print("NURSING_FIRE_DATED_HANDOFF_BROWSER_PASS")
