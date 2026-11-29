"""Exercise actual HHA projection, AND filter, CSV and source-linked profiles."""
import csv,hashlib,io,json,os,subprocess,time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
from playwright.sync_api import expect,sync_playwright
ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:8097/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"hha-service-evidence";OUT.mkdir(exist_ok=True)
P=json.loads((ROOT/"web/hha-service-evidence.json").read_text())
OBS=P["records"];FIELDS=P["fields"]
ROWS=json.loads((ROOT/"web/public-directory/home-health.json").read_text())["records"]
def key(r):return r["state"]+":"+r["ccn"]
def actual(r):return OBS[key(r)]
LABEL={"yes":"Reported yes","no":"Reported no","dash_marker":"Unknown (source dash)"}
fixture=next(r for r in ROWS if actual(r)["Nursing Care"]=="dash_marker")
ZIP_FILE="web/home-health-service-zip-counts.json"
ZIP_BYTES=(ROOT/ZIP_FILE).read_bytes()
ZIP_URL=URL+ZIP_FILE+"?v="+hashlib.sha256(ZIP_BYTES).hexdigest()[:16]
ZIP_COUNTS=json.loads(ZIP_BYTES)["records"]
AL_ZIP_QUERY="#hha-services?"+urlencode({"state":"AL","field":"Nursing Care","evidence":"yes","required":"Physical Therapy|Occupational Therapy","min_zip_count":200})
AL_ZIP_EXPECTED={r["ccn"]:ZIP_COUNTS[r["ccn"]] for r in ROWS if r["state"]=="AL" and all(actual(r)[x]=="yes" for x in ("Nursing Care","Physical Therapy","Occupational Therapy")) and ZIP_COUNTS[r["ccn"]]>=200}
assert AL_ZIP_EXPECTED=={"017000":453,"017009":257}

server=subprocess.Popen(["python","-m","http.server","8097","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urlopen(URL,timeout=2):break
        except OSError:time.sleep(.1)
    else:raise RuntimeError("HTTP unavailable")
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            page=b.new_page(viewport={"width":width,"height":900},accept_downloads=True)
            errors=[];requests=[];page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda r:requests.append(r.url))
            def search(**params):
                page.goto(URL+"#hha-services?"+urlencode(params))
                page.locator(".hha-status[data-ready=true]").wait_for()
                return int(page.locator(".hha-status").get_attribute("data-total"))
            assert search()==12409
            assert ZIP_URL not in requests
            for field in FIELDS:
                for state in ("yes","no","dash_marker"):
                    expected=sum(v[field]==state for v in OBS.values())
                    assert search(field=field,evidence=state)==expected
            expected=sum(r["state"]=="NY" and actual(r)["Nursing Care"]=="yes" and actual(r)["Physical Therapy"]=="yes" for r in ROWS)
            assert search(state="NY",field="Nursing Care",evidence="yes",required="Physical Therapy")==expected
            page.locator('input[name=required][value="Occupational Therapy"]').check()
            page.get_by_role("button",name="Apply service filters").click()
            expected2=sum(r["state"]=="NY" and all(actual(r)[x]=="yes" for x in ("Nursing Care","Physical Therapy","Occupational Therapy")) for r in ROWS)
            expect(page.locator(".hha-status[data-ready=true]")).to_have_attribute("data-total",str(expected2))
            assert page.locator("tbody tr").count()==min(25,expected2)
            with page.expect_download() as info:page.get_by_role("button",name="Export current page (CSV)").click()
            exported=list(csv.DictReader(io.StringIO(info.value.path().read_text())))
            assert len(exported)==min(25,expected2)
            assert "distinct_zip_count_in_historical_cms_home_health_service_records" not in exported[0]
            assert all(r["state"]=="NY" and all(r["Offers "+f+" Services"]=="yes" for f in ("Nursing Care","Physical Therapy","Occupational Therapy")) for r in exported)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            assert page.locator(".hha-required label").evaluate_all("(els)=>els.every(e=>getComputedStyle(e).flexDirection==='row'&&e.querySelector('input').getBoundingClientRect().width>=15)")
            assert page.get_by_text("Scroll horizontally to see all six service columns",exact=False).is_visible()
            page.locator(".hha-service-form").screenshot(path=str(OUT/f"{width}-filters.png"))
            page.locator(".hha-results").screenshot(path=str(OUT/f"{width}-results.png"))
            page.locator(".hha-results tbody a").first.click()
            page.locator(".hha-profile[data-evidence=qualified]").wait_for()
            assert page.get_by_role("link",name="Back to results",exact=True).count()==1
            page.get_by_role("link",name="Back to results",exact=True).click()
            page.locator(".hha-status[data-ready=true]").wait_for()
            assert int(page.locator(".hha-status").get_attribute("data-total"))==expected2
            page.goto(URL+"#detail?"+urlencode({"source":"home-health","id":fixture["ccn"],"state":fixture["state"],"section":"services"}))
            page.locator(".hha-profile[data-evidence=qualified]").wait_for()
            for f,value in actual(fixture).items():assert page.locator(f'.hha-profile [data-field="{f}"] dd').inner_text()==LABEL[value]
            page.locator(".hha-profile").screenshot(path=str(OUT/f"{width}-profile.png"))
            page.goto(URL+"#hha-services?"+urlencode({"state":"AL","field":"Nursing Care","evidence":"yes","required":"Physical Therapy|Occupational Therapy"}))
            status=page.locator(".hha-status[data-ready=true]")
            expect(status).to_have_attribute("data-total","99")
            zip_input=page.get_by_label("Minimum historical service ZIP count")
            zip_input.fill("200")
            page.get_by_role("button",name="Apply service filters").click()
            expect(status).to_have_attribute("data-total","2")
            wrap=page.locator(".hha-zip-results")
            rows=wrap.locator("tbody tr")
            assert {r.locator("td").first.locator("small").inner_text():int(r.locator("td").last.inner_text()) for r in rows.all()}==AL_ZIP_EXPECTED
            expect(page.get_by_text("Agency state is reported office state",exact=False)).to_be_visible()
            expect(page.get_by_text("Scroll horizontally to see the historical ZIP count",exact=False)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            scope=page.locator(".hha-zip-filter")
            scope.screenshot(path=str(OUT/f"{width}-zip-control.png"))
            wrap.evaluate("(e)=>e.scrollLeft=e.scrollWidth")
            wrap.screenshot(path=str(OUT/f"{width}-zip-results.png"))
            with page.expect_download() as info:page.get_by_role("button",name="Export current page (CSV)").click()
            exported=list(csv.DictReader(io.StringIO(info.value.path().read_text())))
            assert {r["ccn"]:int(r["distinct_zip_count_in_historical_cms_home_health_service_records"]) for r in exported}==AL_ZIP_EXPECTED
            assert {r["cms_home_health_zip_release"] for r in exported}=={"2026-10-21"}
            assert {r["cms_home_health_zip_source"] for r in exported}=={"https://data.cms.gov/provider-data/dataset/m5eg-upu5"}
            table_url=page.url
            wrap.get_by_role("link",name="ALABAMA DEPARTMENT OF PUBLIC HEALTH HOME CARE",exact=True).click()
            expect(page.locator(".hha-national-zip[data-evidence=reported] dd")).to_have_text("453")
            page.get_by_role("link",name="Back to results",exact=True).click()
            expect(status).to_have_attribute("data-total","2")
            assert zip_input.input_value()=="200" and page.url==table_url
            page.go_back()
            expect(page.locator(".hha-national-zip[data-evidence=reported] dd")).to_have_text("453")
            page.go_back()
            expect(status).to_have_attribute("data-total","2")
            if width==390:
                assert search(state="CA",field="Nursing Care",evidence="yes",required="Physical Therapy|Occupational Therapy",min_zip_count=200)==57
                page.get_by_role("link",name="Next",exact=True).click()
                expect(page.get_by_text("Page 2 ·",exact=False)).to_be_visible()
                assert zip_input.input_value()=="200"
                for invalid in ("0","-1","2e2","1.5","581388"):
                    page.goto(URL+"#hha-services?min_zip_count="+invalid)
                    expect(page.get_by_text("Minimum historical home health ZIP count must be a whole number",exact=False)).to_be_visible()
                    expect(page.locator(".hha-results")).to_have_count(0)
                for code,body in ((503,b"unavailable"),(200,ZIP_BYTES+b" ")):
                    def changed(route):route.fulfill(status=code,content_type="application/json",body=body)
                    page.route(ZIP_URL,changed)
                    page.goto(URL+AL_ZIP_QUERY)
                    page.reload()
                    expect(page.get_by_text("No provider records were evaluated; this is not a zero-result finding.",exact=False)).to_be_visible()
                    expect(page.locator(".hha-status")).to_have_count(0)
                    expect(page.locator(".hha-results")).to_have_count(0)
                    expect(page.get_by_role("button",name="Export current page (CSV)")).to_have_count(0)
                    page.unroute(ZIP_URL,changed)
            page.route("**/web/hha-service-evidence.json?*",lambda route:route.fulfill(status=200,content_type="application/json",body="{}"))
            page.goto(URL+"#hha-services")
            page.get_by_text("Evidence checksum mismatch",exact=False).wait_for()
            assert page.locator(".hha-results").count()==0 and not errors
            page.close()
        b.close()
    print("HHA_SERVICE_BROWSER_PASS",flush=True)
finally:server.terminate();server.wait(timeout=5)
