"""Browser checks for profile evidence navigation and capacity bands on actual public data."""
import json,os,re,subprocess,time
from pathlib import Path
from urllib.parse import urlencode,urlsplit,parse_qs
from urllib.request import urlopen
from playwright.sync_api import expect as expect_locator,sync_playwright

ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:8096/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"profile-evidence"
OUT.mkdir(exist_ok=True)
def load(key):return json.loads((ROOT/f"web/public-directory/{key}.json").read_text())
def cap(row):
    text=str(row.get("capacity") if row.get("capacity") is not None else "").strip()
    return int(text) if re.fullmatch(r"[0-9]+",text) and int(text)<=9007199254740991 else None
def expected_bands(rows,source):
    ranges=[(0,0),(1,49),(50,99),(100,199),(200,None)] if source=="nursing" else [(0,0),(1,9),(10,19),(20,39),(40,None)]
    result={}
    for lo,hi in ranges:
        label=f"{lo:,}" if lo==hi else f"{lo:,}+" if hi is None else f"{lo:,}–{hi:,}"
        result[label]=sum(1 for r in rows if cap(r) is not None and cap(r)>=lo and (hi is None or cap(r)<=hi))
    result["unknown"]=sum(1 for r in rows if cap(r) is None)
    assert sum(result.values())==len(rows)
    return result

nursing=load("nursing")
dialysis=load("dialysis")
hospital=load("hospital")
irf_fixtures={"673041":"TX","04T084":"AR"}
irf_label="Open this rehabilitation provider on Medicare.gov"
irf_pin="65bbd35e32ff5a1379c30c53c316ebcdee5d1712ee3192df01f9b210aef4f28d"
def irf_route(ccn,state="",section="sources"):
    return "#detail?"+urlencode({"source":"rehabilitation","id":ccn,"state":state,"section":section})
sources={"nursing":nursing["records"],"dialysis":dialysis["records"]}
provider=nursing["records"][0]
hospital_provider=next(r for r in hospital["records"] if r["ccn"]=="200021")
hospital_route={"source":"hospital","id":hospital_provider["ccn"],"state":hospital_provider["state"]}
federal_fixtures=(
    ("10015F","FL","VA facility and services","https://www.va.gov/north-florida-health-care/locations/lake-city-va-medical-center/"),
    ("21007F","MD","Military Health System quality measures","https://health.mil/Military-Health-Topics/Access-Cost-Quality-and-Safety/Patient-Portal-for-MHS-Quality-Patient-Safety-and-Access-Information/See-How-Were-Doing/MTF-Comparer?DmisIds=0067"),
)
def provider_route(ccn,state=None,section="sources"):
    return "#detail?"+urlencode({k:v for k,v in {
        "source":"hospital","id":ccn,"state":state,"section":section
    }.items() if v is not None})
server=subprocess.Popen(["python","-m","http.server","8096","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urlopen(URL,timeout=2):break
        except OSError:time.sleep(.1)
    else:raise RuntimeError("local HTTP unavailable")
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,args=["--no-sandbox"])
        checked=[]
        for width in (390,768,1024,1440):
            page=b.new_page(viewport={"width":width,"height":900})
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            def check():
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                assert not errors,errors
            search="#facilities?"+urlencode({"source":"nursing","state":provider["state"],"field":"id","q":provider["ccn"],"sort":"name_desc","page":1})
            page.goto(URL+search)
            page.locator("tbody tr a").first.wait_for()
            page.locator("tbody tr a").first.click()
            page.get_by_role("heading",name=provider["name"],exact=True).wait_for()
            nav=page.get_by_role("navigation",name="Facility evidence sections")
            assert nav.get_by_role("link",name="Summary").get_attribute("aria-current")=="page"
            page.get_by_role("columnheader",name="Historical citation rows").wait_for()
            assert page.locator(".nursing-care-compare").count()==0
            nav.get_by_role("link",name="Compliance evidence",exact=True).click()
            handoff=page.locator('.nursing-care-compare[data-evidence="source-link"]')
            handoff.wait_for()
            medicare=handoff.get_by_role("link",name="Open this provider on Medicare.gov",exact=True)
            assert medicare.get_attribute("href")==(
                "https://www.medicare.gov/care-compare/details/nursing-home/"+provider["ccn"]+"/view-all/"
            )
            assert medicare.get_attribute("target")=="_blank"
            assert set(medicare.get_attribute("rel").split())=={"noopener","noreferrer"}
            assert medicare.get_attribute("referrerpolicy")=="no-referrer"
            assert "does not establish current compliance or verify a physical site" in handoff.inner_text()
            page.get_by_role("columnheader",name="Historical citation rows").wait_for()
            check()
            page.screenshot(path=str(OUT/f"{width}-nursing-compliance.png"),full_page=True)
            handoff.screenshot(path=str(OUT/f"{width}-nursing-care-compare.png"))
            page.go_back()
            page.get_by_role("columnheader",name="Historical citation rows").wait_for()
            assert nav.get_by_role("link",name="Summary").get_attribute("aria-current")=="page"
            assert page.locator(".nursing-care-compare").count()==0
            page.get_by_role("link",name="Services & capacity",exact=True).click()
            page.get_by_role("heading",name="Reported capacity and service evidence").wait_for()
            assert page.get_by_text("Individual QIES and iQIES service observations",exact=False).count()==1
            page.get_by_role("link",name="Sources & coverage",exact=True).click()
            page.get_by_role("heading",name="Evidence availability for this record").wait_for()
            assert page.get_by_text("Individual relationships not published",exact=True).count()==3
            assert page.get_by_role("link",name="Back to results",exact=True).get_attribute("href")==search
            page.go_back()
            page.get_by_role("heading",name="Reported capacity and service evidence").wait_for()
            page.go_forward()
            page.get_by_role("heading",name="Evidence availability for this record").wait_for()
            page.get_by_role("link",name="Back to results",exact=True).click()
            page.locator("tbody tr").first.wait_for()
            assert urlsplit(page.url).fragment==search[1:]
            assert page.locator("input[name=q]").input_value()==provider["ccn"]
            assert page.locator("select[name=sort]").input_value()=="name_desc"
            # Explicit route and no unsafe return destination.
            h=hospital["records"][0]
            page.goto(URL+"#detail?"+urlencode({"source":"hospital","id":h["ccn"],"state":h["state"],"section":"compliance","return":"https://example.test/"}))
            page.get_by_text("does not contain facility-linked inspection",exact=False).wait_for()
            assert page.locator(".nursing-care-compare").count()==0
            assert page.get_by_role("link",name="Back to directory").get_attribute("href").startswith("#facilities?")
            assert page.locator(".hospital-care-compare").count()==0
            page.goto(URL+"#detail?"+urlencode({**hospital_route,"section":"sources"}))
            page.get_by_role("heading",name=hospital_provider["name"],exact=True).wait_for()
            card=page.locator(".hospital-care-compare[data-evidence=source-link]")
            card.wait_for()
            hospital_link=card.get_by_role("link",name="Open this hospital on Medicare.gov")
            assert hospital_link.get_attribute("href")=="https://www.medicare.gov/care-compare/details/hospital/200021/view-all/"
            assert hospital_link.get_attribute("target")=="_blank"
            assert set(hospital_link.get_attribute("rel").split())=={"noopener","noreferrer"}
            assert hospital_link.get_attribute("referrerpolicy")=="no-referrer"
            assert "not a campus inspection, current compliance finding, or physical-site verification" in card.inner_text()
            check()
            page.screenshot(path=str(OUT/f"{width}-hospital-sources.png"),full_page=True)
            card.screenshot(path=str(OUT/f"{width}-hospital-care-compare.png"))
            page.get_by_role("navigation",name="Facility evidence sections").get_by_role("link",name="Compliance evidence",exact=True).click()
            page.get_by_text("does not contain facility-linked inspection",exact=False).wait_for()
            assert page.locator(".hospital-care-compare").count()==0
            page.go_back()
            card.wait_for()
            page.go_forward()
            page.get_by_text("does not contain facility-linked inspection",exact=False).wait_for()
            assert page.locator(".hospital-care-compare").count()==0
            check()
            # Switch from the real IRF facility directory into the profile and then Sources & coverage.
            for ccn,state in irf_fixtures.items():
                search_irf="#facilities?"+urlencode({"source":"rehabilitation","state":state,"field":"id","q":ccn})
                page.goto(URL+search_irf)
                page.locator("tbody tr a").first.click()
                irf_nav=page.get_by_role("navigation",name="Facility evidence sections")
                irf_nav.get_by_role("link",name="Sources & coverage",exact=True).click()
                quality=page.locator('.irf-care-compare[data-evidence="source-link"]')
                quality.wait_for()
                irf_link=quality.get_by_role("link",name=irf_label,exact=True)
                assert irf_link.get_attribute("href")==(
                    f"https://www.medicare.gov/care-compare/details/inpatient-rehabilitation/{ccn}/view-all/?state={state}"
                )
                assert irf_link.get_attribute("target")=="_blank"
                assert set(irf_link.get_attribute("rel").split())=={"noopener","noreferrer"}
                assert irf_link.get_attribute("referrerpolicy")=="no-referrer"
                assert "does not verify a parent hospital, a physical site, or current compliance" in quality.inner_text()
                check()
                quality.screenshot(path=str(OUT/f"{width}-irf-{ccn}-card.png"),animations="disabled")
                page.screenshot(path=str(OUT/f"{width}-irf-{ccn}-full.png"),full_page=True,animations="disabled")
                page.go_back()
                expect_locator(irf_nav.get_by_role("link",name="Summary")).to_have_attribute("aria-current","page")
                assert page.locator(".irf-care-compare").count()==0
                page.go_forward()
                quality.wait_for()
            for source,state in [("nursing",None),("dialysis","NY")]:
                params={"source":source}
                if state:params["state"]=state
                page.goto(URL+"#capacity?"+urlencode(params))
                page.locator(".capacity-band").first.wait_for()
                rows=[r for r in sources[source] if state is None or r["state"]==state]
                expect=expected_bands(rows,source)
                actual={e.get_attribute("data-band"):int(e.locator("strong").inner_text().replace(",","")) for e in page.locator(".capacity-band").all()}
                assert actual==expect,(source,width,actual,expect)
                band=page.locator('.capacity-band[data-band="1–49"]' if source=="nursing" else '.capacity-band[data-band="10–19"]')
                expected_count=expect["1–49" if source=="nursing" else "10–19"]
                band.click()
                expect_locator(page.locator(".metrics .metric strong").first).to_have_text(f"{expected_count:,}")
                lo,hi=(1,49) if source=="nursing" else (10,19)
                assert page.locator("input[name=min]").input_value()==str(lo)
                assert page.locator("input[name=max]").input_value()==str(hi)
                assert all(lo<=int(v.replace(",",""))<=hi for v in page.locator(".table-wrap").first.locator("tbody tr td:nth-child(3)").all_inner_texts())
                check()
            page.goto(URL+"#capacity?source=nursing&min=100&max=10")
            page.get_by_text("Minimum capacity cannot exceed maximum capacity",exact=False).wait_for()
            page.goto(URL+"#detail?"+urlencode({"source":"nursing","id":provider["ccn"],"state":provider["state"],"section":"sources"}))
            page.get_by_role("heading",name="Evidence availability for this record").wait_for()
            check()
            evidence_table=page.locator(".profile-evidence-table")
            assert evidence_table.count()==1
            assert evidence_table.evaluate("(e)=>e.tabIndex===0&&getComputedStyle(e).overflowX==='auto'")
            assert evidence_table.locator("table").evaluate("(e)=>e.getBoundingClientRect().width>=599")
            if width==390:
                assert evidence_table.evaluate("(e)=>e.scrollWidth>e.clientWidth")
                assert evidence_table.evaluate("(e)=>{e.scrollLeft=100;const moved=e.scrollLeft>0;e.scrollLeft=0;return moved}")
            # Public provider projection only, no new restricted data.
            page.screenshot(path=str(OUT/f"{width}-profile-sources.png"),full_page=True)
            for ccn,state,label,href in federal_fixtures:
                page.goto(URL+provider_route(ccn,state))
                card=page.locator('.federal-hospital-agency[data-evidence="source-link"]')
                card.wait_for()
                link=card.get_by_role("link",name=label,exact=True)
                assert card.get_by_role("link").count()==(2 if ccn=="10015F" else 1)
                evidence=card.locator(".vha-op22-source")
                if ccn=="10015F":
                    assert evidence.get_by_role("heading",name="Historical CMS emergency department measure",exact=True).count()==1
                    copy=evidence.inner_text()
                    assert "Jan. 1 to Dec. 31, 2024" in copy and "footnote 24" in copy
                    assert "administrative parent" in copy and "not a standalone Lake City rate" in copy
                    assert "1%" not in copy and "14125" not in copy and "14,125" not in copy
                    cms=evidence.get_by_role("link",name="Open the filtered CMS OP-22 table",exact=True)
                    target=urlsplit(cms.get_attribute("href"))
                    assert target.scheme=="https" and target.netloc=="data.cms.gov" and target.path=="/provider-data/dataset/ptds-r8im"
                    assert parse_qs(target.query)=={
                        "conditions[0][property]":["facility_id"],"conditions[0][value]":["10015F"],"conditions[0][operator]":["="],
                        "conditions[1][property]":["measure_id"],"conditions[1][value]":["OP-22"],"conditions[1][operator]":["="]
                    }
                    assert cms.get_attribute("referrerpolicy")=="no-referrer"
                else:
                    assert evidence.count()==0
                assert link.get_attribute("href")==href
                assert link.get_attribute("target")=="_blank"
                assert set(link.get_attribute("rel").split())=={"noopener","noreferrer"}
                assert link.get_attribute("referrerpolicy")=="no-referrer"
                assert "separately from Medicare" in card.inner_text()
                page.locator('.hospital-care-compare[data-evidence="unavailable"]').wait_for()
                assert page.get_by_role("link",name="Open this hospital on Medicare.gov").count()==0
                check()
                page.screenshot(path=str(OUT/f"{width}-agency-{ccn}-full.png"),full_page=True)
                card.screenshot(path=str(OUT/f"{width}-agency-{ccn}-card.png"))
            checked.append({"width":width,"profile_sections":True,"return_state":True,"capacity_distribution":True,"nursing_care_compare":True,"hospital_care_compare":True,"irf_care_compare":True,"federal_agency_links":True})
            page.close()
        page=b.new_page()
        # Do not assume that Medicare routes support the directory's alphanumeric identifiers.
        unverified=next(r for r in nursing["records"] if not re.fullmatch(r"[0-9]{6}",r["ccn"]))
        page.goto(URL+"#detail?"+urlencode({"source":"nursing","id":unverified["ccn"],"state":unverified["state"],"section":"compliance"}))
        page.get_by_role("heading",name=unverified["name"],exact=True).wait_for()
        page.locator('.nursing-care-compare[data-evidence="unavailable"]').wait_for()
        assert page.get_by_role("link",name="Open this provider on Medicare.gov").count()==0
        # An otherwise valid profile may render, but a changed source projection cannot supply an external link.
        body=(ROOT/"web/public-directory/nursing.json").read_bytes()
        page.route("**/web/public-directory/nursing.json",lambda request:request.fulfill(
            status=200,content_type="application/json",body=body+b" "
        ))
        params={"source":"nursing","id":provider["ccn"],"state":provider["state"],"section":"compliance"}
        page.goto(URL+"#detail?"+urlencode(params))
        page.get_by_role("heading",name=provider["name"],exact=True).wait_for()
        page.get_by_role("columnheader",name="Historical citation rows").wait_for()
        page.locator('.nursing-care-compare[data-evidence="unavailable"]').wait_for()
        assert page.get_by_role("link",name="Open this provider on Medicare.gov").count()==0
        for bad in ({"state":"TX" if provider["state"]!="TX" else "AK"},{"id":"000000"}):
            page.goto(URL+"#detail?"+urlencode({**params,**bad}))
            page.get_by_text("No matching source record returned.",exact=True).wait_for()
            assert page.locator(".nursing-care-compare").count()==0
        page.close()
        page=b.new_page()
        params={**hospital_route,"section":"sources"}
        page.goto(URL+"#detail?"+urlencode({**params,"id":"010001","state":"AL"}))
        page.locator(".hospital-care-compare[data-evidence=source-link]").wait_for()
        assert page.get_by_role("link",name="Open this hospital on Medicare.gov").get_attribute("href")==(
            "https://www.medicare.gov/care-compare/details/hospital/010001/view-all/"
        )
        page.goto(URL+"#detail?"+urlencode({**params,"state":"FL"}))
        page.get_by_text("No matching source record returned.",exact=True).wait_for()
        assert page.locator(".hospital-care-compare").count()==0
        alpha=next(r for r in hospital["records"] if not re.fullmatch(r"[0-9]{6}",r["ccn"]))
        page.goto(URL+"#detail?"+urlencode({**params,"id":alpha["ccn"],"state":alpha["state"]}))
        page.locator('.hospital-care-compare[data-evidence="unavailable"]').wait_for()
        assert page.get_by_role("link",name="Open this hospital on Medicare.gov").count()==0
        body=(ROOT/"web/public-directory/hospital.json").read_bytes()
        page.route("**/web/public-directory/hospital.json",lambda route:route.fulfill(
            status=200,content_type="application/json",body=body+b" "
        ))
        page.goto(URL+"#detail?"+urlencode(params))
        page.get_by_role("heading",name=hospital_provider["name"],exact=True).wait_for()
        page.locator('.hospital-care-compare[data-evidence="unavailable"]').wait_for()
        assert page.get_by_role("link",name="Open this hospital on Medicare.gov").count()==0
        page.close()
        page=b.new_page()
        page.goto(URL+provider_route("10015F","TX"))
        page.get_by_text("No matching source record returned.",exact=True).wait_for()
        assert page.locator(".federal-hospital-agency").count()==0
        for ccn,state in (("10015F",None),("10015f","FL"),("02013F","AK"),("490130","VA")):
            page.goto(URL+provider_route(ccn,state))
            page.locator(".profile-meta").get_by_text("CCN "+ccn,exact=True).wait_for()
            page.get_by_role("heading",name="Evidence availability for this record").wait_for()
            assert page.locator(".federal-hospital-agency").count()==0
        source=(ROOT/"web/public-directory/hospital.json").read_bytes()
        def broken(route):route.fulfill(status=200,content_type="application/json",body=source+b" ")
        page.route("**/web/public-directory/hospital.json",broken)
        page.goto(URL+provider_route("10015F","FL"))
        page.locator(".profile-meta").get_by_text("CCN 10015F",exact=True).wait_for()
        page.get_by_role("heading",name="Evidence availability for this record").wait_for()
        assert page.locator(".federal-hospital-agency").count()==0
        page.unroute("**/web/public-directory/hospital.json",broken)
        dup=json.loads(source)
        dup["records"][0]=next(x for x in dup["records"] if x["ccn"]=="21007F")
        page.route("**/web/public-directory/hospital.json",lambda route:route.fulfill(
            status=200,content_type="application/json",body=json.dumps(dup)
        ))
        page.goto(URL+provider_route("21007F","MD"))
        page.get_by_text("Multiple source records share the requested identifier",exact=False).wait_for()
        assert page.locator(".federal-hospital-agency").count()==0
        page.close()
        page=b.new_page()
        irf_card=page.locator('.irf-care-compare[data-evidence="unavailable"]')
        for ccn,state in (("04T084","TX"),("000000","AR"),("04T084/view-all","AR")):
            page.goto(URL+irf_route(ccn,state))
            page.get_by_text("No matching source record returned.",exact=True).wait_for()
            assert page.locator(".irf-care-compare").count()==0
        for ccn,state in (("04T084",""),("04t084","AR"),("04R334","AR"),("02TA01","AK")):
            page.goto(URL+irf_route(ccn,state))
            irf_card.wait_for()
            assert page.get_by_role("link",name=irf_label,exact=True).count()==0
        # Leave the public dossier readable when even a one-byte projection change invalidates the link.
        raw=(ROOT/"web/public-directory/rehabilitation.json").read_bytes()
        approved="**/web/public-directory/rehabilitation.json?v="+irf_pin[:16]
        def changed_pin(route):route.fulfill(status=200,content_type="application/json",body=raw+b" ")
        page.route(approved,changed_pin)
        page.goto(URL+irf_route("04T084","AR"))
        irf_card.wait_for()
        page.get_by_role("heading",name="Evidence availability for this record").wait_for()
        assert page.get_by_role("link",name=irf_label,exact=True).count()==0
        page.unroute(approved,changed_pin)
        # Even if the initial profile loads an altered row, the immutable directory must match its full identity.
        duplicate=json.loads(raw)
        cell=next(r for r in duplicate["records"] if r["ccn"]=="04T084")
        altered=json.loads(raw)
        next(r for r in altered["records"] if r["ccn"]=="04T084")["name"]="ALTERED SOURCE NAME"
        lookup="**/web/public-directory/rehabilitation.json"
        def tampered_row(route):route.fulfill(status=200,content_type="application/json",body=json.dumps(altered))
        page.route(lookup,tampered_row)
        page.reload()
        page.get_by_role("heading",name="ALTERED SOURCE NAME",exact=True).wait_for()
        irf_card.wait_for()
        assert page.get_by_role("link",name=irf_label,exact=True).count()==0
        page.unroute(lookup,tampered_row)
        duplicate["records"][next(i for i,r in enumerate(duplicate["records"]) if r["ccn"]!="04T084")]=cell
        page.route(lookup,lambda route:route.fulfill(status=200,content_type="application/json",body=json.dumps(duplicate)))
        page.reload()
        page.get_by_text("Multiple source records share the requested identifier",exact=False).wait_for()
        assert page.locator(".irf-care-compare").count()==0
        page.close()
        b.close()
    (OUT/"report.json").write_text(json.dumps({"public_projection_only":True,"checks":checked},indent=2))
    print("PROFILE_CAPACITY_BROWSER_PASS",json.dumps(checked),flush=True)
finally:
    server.terminate();server.wait(timeout=5)
