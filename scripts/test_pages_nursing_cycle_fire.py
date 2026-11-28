"""Review the exact surveyed cycle-1 payload and four-size profile behavior."""
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
import json,os
from playwright.sync_api import expect,sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"nursing-cycle-fire"
OUT.mkdir(exist_ok=True)
payload="web/nursing-cycle1-fire-summary.json"
digest="7013f208cc98eee164bb67e52b53289012a8a9b004407fda88c5ced255dca5d8"
D=json.loads((ROOT/payload).read_bytes())["records"]
nursing={r["ccn"]:r for r in json.loads((ROOT/"web/public-directory/nursing.json").read_bytes())["records"]}
fixed={state:next(nursing[k] for k,v in D.items() if
       ("not-reported" if v is None else "reported-zero" if v==0 else "reported-positive")==state)
       for state in ("not-reported","reported-zero","reported-positive")}

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def copyfile(self, source, outputfile):
        try: super().copyfile(source, outputfile)
        except (BrokenPipeError, ConnectionResetError): pass  # superseded Playwright navigation

with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    url=base+payload+"?v="+digest[:16]
    with sync_playwright() as p:
        chrome=p.chromium.launch()
        for w in (390,768,1024,1440):
            page=chrome.new_page(viewport={"width":w,"height":950})
            req=[];errors=[]
            page.on("request",lambda request:req.append(request.url) if "/nursing-cycle1-fire-summary.json" in request.url else None)
            page.on("pageerror",lambda err:errors.append(str(err)))
            def show(row,section="compliance",state=None):
                page.goto(base+"#detail?"+urlencode({"source":"nursing","id":row["ccn"],"state":state or row["state"],"section":section}))
            for state,row in fixed.items():
                before=len(req)
                show(row)
                panel=page.locator(".nursing-cycle-fire")
                expect(panel.locator("summary")).to_be_visible()
                assert len(req)==before
                with page.expect_response(lambda r:r.url==url) as evidence:
                    panel.locator("summary").click()
                expect(panel).to_have_attribute("data-evidence","qualified")
                expect(panel.locator("[data-count-state]")).to_have_attribute("data-count-state",state)
                value=D[row["ccn"]]
                expect(panel.locator("[data-count-state] dd")).to_have_text("Count not reported" if value is None else "0 (reported zero)" if value==0 else f"{value:,}")
                assert evidence.value.ok and sha256(evidence.value.body()).hexdigest()==digest
                expect(panel.get_by_text("October 28, 2026 / October 1, 2026")).to_be_visible()
                expect(panel.get_by_text("not a single standard survey date.",exact=False)).to_be_visible()
                assert panel.get_by_role("link",name="CMS Survey Summary and release information").count()==1
                assert page.get_by_text("Historical citation rows",exact=True).count()==1
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                assert panel.evaluate("(p)=>p.scrollWidth<=p.clientWidth+1")
                if state=="reported-positive":
                    panel.screenshot(path=str(OUT/f"{w}-positive-panel.png"))
            before=len(req)
            show(fixed["reported-positive"],"summary")
            expect(page.get_by_role("heading",name="Provider identity")).to_be_visible()
            assert page.locator(".nursing-cycle-fire").count()==0 and len(req)==before
            row=fixed["reported-positive"]
            show(row,state="NY" if row["state"]!="NY" else "CA")
            expect(page.get_by_text("No matching source record returned.")).to_be_visible()
            assert page.locator(".nursing-cycle-fire").count()==0 and len(req)==before
            page.route("**/web/nursing-cycle1-fire-summary.json?*",lambda r:r.fulfill(status=200,content_type="application/json",body="{}"))
            show(row)
            panel=page.locator(".nursing-cycle-fire")
            panel.locator("summary").click()
            expect(panel).to_have_attribute("data-evidence","unavailable")
            expect(panel.get_by_text("No count or compliance status inferred.",exact=False)).to_be_visible()
            assert panel.locator("[data-count-state]").count()==0 and not errors
            page.close()
            print(w,"cycle states, exact lazy bits, same-state, and tamper failure verified",flush=True)
        chrome.close()
