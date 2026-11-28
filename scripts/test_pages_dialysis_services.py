"""Validate actual public dialysis evidence, filters, profile navigation and failures."""
import hashlib,json,os,subprocess,time
from pathlib import Path
from urllib.parse import parse_qs,urlencode,urlsplit
from urllib.request import urlopen
from playwright.sync_api import expect,sync_playwright
ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:8097/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"dialysis-service-evidence";OUT.mkdir(exist_ok=True)
P=json.loads((ROOT/"web/dialysis-service-evidence.json").read_text())["records"]
ROWS=json.loads((ROOT/"web/public-directory/dialysis.json").read_text())["records"]
BY_ID={r["ccn"]:r for r in ROWS}
linked=next(r for r in ROWS if r["ccn"] in P)
unlinked=next(r for r in ROWS if r["ccn"] not in P)
def station_ids(state=""):
    return {ccn for ccn,record in P.items() if (not state or BY_ID[ccn]["state"]==state)
            and record["dlys_stn_cnt"]["state"]=="reported_count" and record["dlys_stn_cnt"]["count"]>=20}
def combined_ids(state=""):
    return {ccn for ccn in station_ids(state) if P[ccn]["prtnl_dlys_srvc_sw"]["state"]=="reported_yes"}
assert (len(station_ids()),len(combined_ids()),len(station_ids("NY")),len(combined_ids("NY")))==(800,45,53,2)
minimum={"field":"dlys_stn_cnt","evidence":"reported_count","min":"20"}
combined={**minimum,"require_peritoneal":"yes"}
pd_label="Also require in-center peritoneal dialysis"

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
            page=b.new_page(viewport={"width":width,"height":900})
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            def search(**params):
                page.goto(URL+"#dialysis-services?"+urlencode(params))
                page.locator(".dialysis-status[data-ready=true]").wait_for()
                return int(page.locator(".dialysis-status").get_attribute("data-total"))
            assert search()==2194
            assert search(field="hmdlys_srvc_sw",evidence="reported_yes")==2043
            assert search(field="prtnl_dlys_srvc_sw",evidence="reported_yes")==126
            assert search(field="home_trng_sprt_only_srvc_sw",evidence="reported_yes")==802
            assert search(field="hmdlys_srvc_sw",evidence="reported_no")==135
            assert search(field="hmdlys_srvc_sw",evidence="not_available")==16
            assert search(evidence="unlinked")==5277
            assert search(evidence="all")==7471
            assert search(field="dlys_stn_cnt",evidence="reported_count")==2178
            assert search(**minimum)==800
            pd=page.get_by_role("combobox",name=pd_label,exact=True)
            assert pd.is_visible() and pd.input_value()==""
            pd.select_option("yes")
            page.get_by_role("button",name="Apply service filters").click()
            page.locator(".dialysis-pd-scope").wait_for()
            assert page.locator(".dialysis-status[data-ready=true]").get_attribute("data-total")=="45"
            assert "require_peritoneal=yes" in page.url
            assert "Both are Q3 2026 iQIES observations; no current availability is inferred." in page.locator(".dialysis-pd-scope").inner_text()
            table=page.locator(".dialysis-results")
            first_ids={v for v in table.locator("tbody tr td:first-child small").all_inner_texts()}
            assert len(first_ids)==25 and first_ids<=combined_ids()
            page.get_by_role("link",name="Next",exact=True).click()
            page.get_by_text("Page 2 ·",exact=False).wait_for()
            page.locator(".dialysis-pd-scope").wait_for()
            page_two={v for v in table.locator("tbody tr td:first-child small").all_inner_texts()}
            assert len(page_two)==20 and (first_ids|page_two)==combined_ids() and not first_ids&page_two
            assert parse_qs(urlsplit(page.url).fragment.split("?",1)[1])["require_peritoneal"]==["yes"]
            return_route=urlsplit(page.url).fragment
            table.locator("tbody tr a").first.click()
            page.locator(".dialysis-profile[data-evidence=corroborated]").wait_for()
            page.go_back()
            page.get_by_text("Page 2 ·",exact=False).wait_for()
            assert urlsplit(page.url).fragment==return_route and pd.input_value()=="yes"
            page.go_forward()
            page.get_by_role("link",name="Back to results",exact=True).click()
            page.get_by_text("Page 2 ·",exact=False).wait_for()
            assert urlsplit(page.url).fragment==return_route
            assert search(state="NY",**minimum)==53
            assert search(state="NY",**combined)==2
            assert set(table.locator("tbody tr td:first-child small").all_inner_texts())==combined_ids("NY")
            assert table.locator("tbody tr td:nth-child(5)").all_inner_texts()==["Reported yes","Reported yes"]
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.screenshot(path=str(OUT/f"{width}-combined-full.png"),full_page=True,animations="disabled")
            page.locator(".dialysis-service-form").screenshot(path=str(OUT/f"{width}-combined-filters.png"),animations="disabled")
            table.evaluate("(t)=>{t.scrollLeft=t.scrollWidth}")
            table.screenshot(path=str(OUT/f"{width}-combined-results.png"),animations="disabled")
            page.locator("select[name=field]").select_option("hmdlys_srvc_sw")
            assert pd.is_hidden() and page.locator("select[name=require_peritoneal]").is_disabled()
            page.locator("select[name=field]").select_option("dlys_stn_cnt")
            assert pd.is_visible() and pd.input_value()==""
            page.locator("select[name=evidence]").select_option("not_available")
            assert pd.is_hidden()
            if width==390:
                # Select an actual unlinked and an actual known-identity unavailable case; both fail the AND.
                def unique(r):return sum(r["name"].lower() in x["name"].lower() for x in ROWS if x["state"]==r["state"])==1
                for candidate in (
                    next(r for r in ROWS if r["ccn"] not in P and unique(r)),
                    next(r for r in ROWS if P.get(r["ccn"],{}).get("dlys_stn_cnt",{}).get("state")=="not_available" and unique(r)),
                ):
                    tests={"field":"dlys_stn_cnt","evidence":"all","state":candidate["state"],"q":candidate["name"]}
                    assert search(**tests)==1
                    assert search(**tests,require_peritoneal="yes")==0
                    page.get_by_text("No provider records match the filters.",exact=True).wait_for()
                    assert page.get_by_text("Approved iQIES station counts and Care Compare station counts are distinct",exact=False).count()==1
                for invalid in ({"field":"hmdlys_srvc_sw","require_peritoneal":"yes"},
                                {"field":"dlys_stn_cnt","evidence":"not_available","require_peritoneal":"yes"},
                                {"field":"dlys_stn_cnt","require_peritoneal":"no"}):
                    page.goto(URL+"#dialysis-services?"+urlencode(invalid))
                    page.get_by_text("The combined peritoneal dialysis filter requires numeric iQIES station evidence",exact=False).wait_for()
                    assert page.locator(".dialysis-results").count()==0
            expected=sum(v["dlys_stn_cnt"]["state"]=="reported_count" and 10<=v["dlys_stn_cnt"]["count"]<=20 for v in P.values())
            assert search(field="dlys_stn_cnt",evidence="reported_count",min="10",max="20")==expected
            regional=sum(r["state"]=="NY" and P.get(r["ccn"],{}).get("hmdlys_srvc_sw",{}).get("state")=="reported_yes" for r in ROWS)
            assert search(state="NY",field="hmdlys_srvc_sw",evidence="reported_yes")==regional
            page.locator("select[name=state]").select_option("")
            page.get_by_role("button",name="Apply service filters").click()
            expect(page.locator(".dialysis-status[data-ready=true]")).to_have_attribute("data-total","2043")
            page.locator(".dialysis-results").screenshot(path=str(OUT/f"{width}-results.png"))
            page.locator(".dialysis-service-form").screenshot(path=str(OUT/f"{width}-filters.png"))
            page.locator(".dialysis-results tbody a").first.click()
            page.locator(".dialysis-profile[data-evidence=corroborated]").wait_for()
            assert page.get_by_role("link",name="Back to results",exact=True).count()==1
            page.get_by_role("link",name="Back to results",exact=True).click()
            expect(page.locator(".dialysis-status[data-ready=true]")).to_have_attribute("data-total","2043")
            for row,status in [(linked,"corroborated"),(unlinked,"unlinked")]:
                page.goto(URL+"#detail?"+urlencode({"source":"dialysis","id":row["ccn"],"state":row["state"],"section":"services"}))
                page.locator(f".dialysis-profile[data-evidence={status}]").wait_for()
                if status=="corroborated":
                    for field,obs in P[row["ccn"]].items():
                        labels={"reported_yes":"Reported yes","reported_no":"Reported no","not_available":"Not available"}
                        value=f'{obs["count"]:,}' if obs["state"]=="reported_count" else labels[obs["state"]]
                        assert page.locator(f'[data-field="{field}"] dd').inner_text()==value
                else:assert page.locator(".dialysis-profile-grid").count()==0
                page.locator(".dialysis-profile").screenshot(path=str(OUT/f"{width}-{status}.png"))
            page.route("**/web/dialysis-service-evidence.json?*",lambda route:route.fulfill(status=200,content_type="application/json",body="{}"))
            page.goto(URL+"#dialysis-services?"+urlencode(combined))
            page.get_by_text("Evidence checksum mismatch",exact=False).wait_for()
            assert page.locator(".dialysis-results").count()==0
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            assert not errors,errors
            page.close()
        b.close()
    print("DIALYSIS_SERVICE_BROWSER_PASS",flush=True)
finally:server.terminate();server.wait(timeout=5)
