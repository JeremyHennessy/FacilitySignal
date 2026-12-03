"""Supplemental seven-width top-of-detail capture of exact #507 product candidate."""
import hashlib,json,subprocess,time,os,csv
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["RUNNER_TEMP"])/"hospital-finding-top"
OUT.mkdir(exist_ok=True)
PINS={"index.html":"8cde5cbb4bf953e4fcbcc2b9d10ca1b808d97f3e4561ebff744231aa8c37606f",
      "product.js":"9bf2cda26b58d5ecfc6d7fe114658f1a794b4b2eaab5a3fb46828bf48b1e7b04",
      "product.css":"4eb383e632f01c5db16987379b1d65b72569d827ce6a7a45d0961239a5bbdbbf"}
for f,h in PINS.items():assert hashlib.sha256((ROOT/"product"/f).read_bytes()).hexdigest()==h
pack=ROOT/"web/cms-qcor-hospital"
manifest=json.loads((pack/"manifest.json").read_bytes())
raw=(pack/"shards/AK-0.json").read_bytes()
assert hashlib.sha256(raw).hexdigest()==manifest["shards"]["AK-0"]["sha256"]
record=json.loads(raw)["records"]["020006"]
r=next(x for x in record["rows"] if x[7]=="tag")
group=[x for x in record["rows"] if x[1:3]==r[1:3]]
assert len(record["directory_sources"])==1
base="http://127.0.0.1:8120/product/"
server=subprocess.Popen(["python","-m","http.server","8120","--bind","127.0.0.1"],cwd=ROOT,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urlopen(base,timeout=2):break
        except OSError:time.sleep(.1)
    else:raise RuntimeError("local server unavailable")
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        results=[]
        for width in [390,768,1024,1440,1920,2560,3440]:
            ctx=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=ctx.new_page()
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(base+"#hospital-regulatory?state=AK&ccn=020006&kind=tag")
            expect(page.locator('main[data-ready="hospital-regulatory"]')).to_be_visible(timeout=30000)
            page.locator("#hospital-qcor-results tbody tr").first.get_by_role("link",name=str(r[0]),exact=True).click()
            expect(page.locator('main[data-ready="hospital-finding"]')).to_be_visible(timeout=30000)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            for label,value in (("CMS certification number (CCN)","020006"),("Survey event ID",r[1]),
                                ("Survey date",r[2]),("Reported tag",r[4])):
                assert page.locator("#hospital-finding-record .facts div").filter(
                    has=page.get_by_text(label,exact=True)).locator("dd").inner_text()==value
            page.evaluate("window.scrollTo(0,0)")
            page.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
            page.screenshot(path=str(OUT/f"{width}-top.png"),animations="disabled")
            page.locator("#hospital-finding-record").screenshot(path=str(OUT/f"{width}-record.png"),animations="disabled")
            page.get_by_role("heading",name="What the published tag describes").scroll_into_view_if_needed()
            page.screenshot(path=str(OUT/f"{width}-description.png"),animations="disabled")
            event=page.locator("#hospital-finding-event")
            assert event.locator("tbody tr").count()==min(25,len(group))
            with page.expect_download() as dl:
                event.get_by_role("button",name="Export exact survey-key records").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:
                rows=list(csv.DictReader(f))
            assert len(rows)==len(group)
            assert [x["source_ordinal"] for x in rows]==[str(y[0]) for y in group]
            event.scroll_into_view_if_needed()
            page.screenshot(path=str(OUT/f"{width}-event.png"),animations="disabled")
            page.get_by_role("link",name="Back to matching QCOR records",exact=True).click()
            expect(page.locator('main[data-ready="hospital-regulatory"]')).to_be_visible(timeout=30000)
            assert page.locator('select[name=qcor_kind]').input_value()=="tag"
            assert not errors,errors
            results.append({"width":width,"source_row":r[0],"survey_rows":len(group),
                            "record_parity":True,"survey_export_parity":True,"back_filter":True,
                            "document_overflow":False})
            ctx.close()
        browser.close()
    (OUT/"report.json").write_text(json.dumps({"status":"PASS","source_candidate":"29b7f61f0c4503fc4f8328d862c58863506c0081",
                "asset_sha256":PINS,"source_manifest_sha256":hashlib.sha256((pack/"manifest.json").read_bytes()).hexdigest(),
                "checks":results,"scope":"Supplemental candidate screenshot capture, not production"},indent=2)+"\n")
finally:
    server.terminate()
    server.wait(timeout=5)
