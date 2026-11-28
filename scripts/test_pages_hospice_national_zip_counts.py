"""Local browser verification of national count-only UI using in-memory synthetic counts."""
from collections import defaultdict
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from threading import Thread
from time import sleep
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"hospice-national-zip-synthetic"
OUT.mkdir(exist_ok=True)
DIR="web/public-directory/hospice.json"
ASSUMED_PIN="3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4"
PACK="web/hospice-service-zip-counts.json"
PILOT_RECEIPT="web/hospice-service-zip-pilot-receipt.json"
SOURCE="https://data.cms.gov/provider-data/dataset/95rg-2usp"
ROOT_JS=(ROOT/"web/pages.js").read_text()
PIN=re.compile(r'^const hospiceNationalZipPin=(null|"[0-9a-f]{64}");$', re.MULTILINE)
assert len(PIN.findall(ROOT_JS))==1 and ROOT_JS.count("const hospiceNationalZipPin=")==1
RAW_DIR=(ROOT/DIR).read_bytes()
assert sha256(RAW_DIR).hexdigest()==ASSUMED_PIN
ROWS=json.loads(RAW_DIR)["records"]
IDS=sorted(r["ccn"] for r in ROWS)
BY_ID={r["ccn"]:r for r in ROWS}
SAMPLE=BY_ID["001500"]
OTHER=json.loads((ROOT/"web/public-directory/hospital.json").read_text())["records"][0]
PANEL=".hospice-national-zip"
NO_MATCH="Unknown: no matched service ZIP records in this CMS release. This does not mean zero ZIPs served."


def synthetic():
    # Fake values only, except the already-published pilot anchor 96; never
    # persist this derivative or take provider-name screenshots for it.
    roster=[k for k in IDS if k!="001500"][:5789]
    low,extra=divmod(258138-96,len(roster))
    return {"format_version":1,"dataset":"95rg-2usp","publisher_release":"2026-11-20","publisher_modified":"2026-11-05",
            "source_sha256":"0e53dd46581968b23d11bd2e2a04ea8a62c33d5cd4396b0424ddc3aff0c54598",
            "public_hospice_directory_sha256":ASSUMED_PIN,"source_rows":278274,"qualified_provider_count":5790,
            "qualified_distinct_provider_zip_rows":258138,"unmatched_directory_count":680,
            "records":{"001500":96,**{k:low+int(i<extra) for i,k in enumerate(roster)}}}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        # This endpoint is handled by synthetic browser interception. Only
        # timeout tests delegate to the slow loopback fault; no disk reads.
        if self.path.startswith("/"+PACK+"?"):
            sleep(3)
            try:
                self.send_error(404)
            except (BrokenPipeError,ConnectionResetError):
                pass
        else:
            super().do_GET()


def profile(base,row,source="hospice",section="services",state=None):
    return base+"#detail?"+urlencode({"source":source,"id":row["ccn"],"state":state or row["state"],"section":section})


def setup(browser,width,base,fixture=None,body=None,delay=False,http_status=200):
    page=browser.new_page(viewport={"width":width,"height":900},service_workers="block")
    errors,external,requests,seen=[],[],defaultdict(int),[]
    raw=json.dumps(fixture,separators=(",",":")).encode() if fixture is not None else None
    digest=sha256(raw).hexdigest() if raw is not None else None
    js=PIN.sub(f"const hospiceNationalZipPin={json.dumps(digest)};",ROOT_JS)
    host=urlsplit(base).netloc
    def route_asset(route):
        url=urlsplit(route.request.url)
        if url.scheme!="http" or url.netloc!=host:
            external.append(True)
            route.abort()
            return
        requests[url.path]+=1
        if url.path=="/web/pages.js":
            route.fulfill(content_type="text/javascript",body=js)
        elif url.path=="/"+PACK and not delay:
            assert digest is not None and url.query=="v="+digest[:16], "Unexpected sidecar request/pin"
            route.fulfill(status=http_status,content_type="application/json",body=body if body is not None else raw)
        else:
            route.continue_()
    page.route("**/*",route_asset)
    page.on("pageerror",lambda err:errors.append(str(err)))
    page.on("response",lambda r:seen.append(r) if urlsplit(r.url).path=="/"+PACK else None)
    return page, requests, errors, external, seen


with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    fixture=synthetic()
    full=fixture["records"]
    matched=next(BY_ID[k] for k in full if k!="001500")
    unknown=next(BY_ID[k] for k in IDS if k not in full)
    with sync_playwright() as w:
        browser=w.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            entry=base+("?utm_source=chatgpt.com" if width in (390,1024) else "")
            page,req,errors,external,seen=setup(browser,width,base)
            page.goto(profile(entry,SAMPLE))
            expect(page.locator(".hospice-zip-pilot dd")).to_have_text("96")
            assert req["/"+PILOT_RECEIPT]==1 and req["/"+PACK]==0
            page.goto(profile(entry,matched))
            expect(page.get_by_role("heading",name="Reported capacity and service evidence")).to_be_visible()
            expect(page.locator(PANEL)).to_have_count(0)
            assert req["/"+PILOT_RECEIPT]==1 and req["/"+PACK]==0 and not errors and not external
            page.close()

            page,req,errors,external,seen=setup(browser,width,base,fixture)
            page.goto(profile(entry,SAMPLE,section="summary"))
            expect(page.get_by_role("heading",name="Provider identity")).to_be_visible()
            assert req["/"+PACK]==0
            page.get_by_role("link",name="Services & capacity",exact=True).click()
            panel=page.locator(PANEL+'[data-evidence="reported"]')
            expect(panel.locator("dd")).to_have_text("96")
            assert page.locator(".hospice-zip-pilot").count()==0 and req["/"+PILOT_RECEIPT]==0 and req["/"+PACK]==1
            assert seen[-1].ok and sha256(seen[-1].body()).hexdigest()==sha256(json.dumps(fixture,separators=(",",":")).encode()).hexdigest()
            page.go_back()
            expect(page.get_by_role("heading",name="Provider identity")).to_be_visible()
            expect(page.locator(PANEL)).to_have_count(0)
            page.go_forward()
            expect(panel.locator("dd")).to_have_text("96")
            page.goto(profile(entry,matched))
            expect(panel.locator("dd")).to_have_text(str(full[matched["ccn"]]))
            expect(panel.get_by_role("link",name="CMS Hospice ZIP Data")).to_have_attribute("href",SOURCE)
            assert panel.locator("a").count()==1 and re.search(r"\b[0-9]{5}\b",panel.inner_text()) is None
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            panel.screenshot(path=str(OUT/f"{width}-synthetic-count-panel.png"))
            page.reload()
            expect(panel.locator("dd")).to_have_text(str(full[matched["ccn"]]))
            page.goto(profile(entry,unknown))
            empty=page.locator(PANEL+'[data-evidence="unknown"]')
            expect(empty.get_by_text(NO_MATCH,exact=True)).to_be_visible()
            assert empty.locator("dd").count()==0
            empty.screenshot(path=str(OUT/f"{width}-synthetic-unknown-panel.png"))
            base_hits=req["/"+PACK]
            page.goto(profile(entry,SAMPLE,state="NY"))
            expect(page.get_by_text("No matching source record returned.",exact=True)).to_be_visible()
            expect(page.locator(PANEL)).to_have_count(0)
            page.goto(profile(entry,OTHER,source="hospital"))
            expect(page.get_by_role("heading",name="Reported capacity and service evidence")).to_be_visible()
            expect(page.locator(PANEL)).to_have_count(0)
            assert req["/"+PACK]==base_hits and req["/"+PILOT_RECEIPT]==0 and not errors and not external
            page.close()

        for case in ("checksum","404","metadata","source-pin","unknown-cohort","wrong-sum","zero","raw-field","array","wrong-pilot","timeout"):
            fixture=synthetic()
            if case=="metadata":fixture["unmatched_directory_count"]=679
            if case=="source-pin":fixture["source_sha256"]="0"*64
            if case=="unknown-cohort":fixture["records"]["ZZZZZZ"]=fixture["records"].pop(matched["ccn"])
            if case=="wrong-sum":fixture["records"][matched["ccn"]]+=1
            if case=="zero":fixture["records"][matched["ccn"]]=0
            if case=="raw-field":fixture["service_zips"]=["12345"]
            if case=="array":fixture["records"]=[1,2]
            if case=="wrong-pilot":fixture["records"]["001500"]=95
            page,req,errors,external,seen=setup(browser,390,base,fixture, body="{}" if case=="checksum" else None,
                                              delay=case=="timeout",http_status=404 if case=="404" else 200)
            page.goto(profile(base,SAMPLE))
            expect(page.get_by_role("heading",name="Reported capacity and service evidence")).to_be_visible()
            expect(page.locator('[data-hospice-national-zip="unavailable"]')).to_be_visible()
            expect(page.locator(PANEL)).to_have_count(0)
            expect(page.locator(".hospice-zip-pilot dd")).to_have_text("96")
            expect(page.get_by_text(NO_MATCH,exact=True)).to_have_count(0)
            assert req["/"+PACK]==1 and req["/"+PILOT_RECEIPT]==1 and not errors and not external
            page.close()
        browser.close()
    server.shutdown()
print("HOSPICE_NATIONAL_ZIP_COUNT_SYNTHETIC_BROWSER_PASS")
