"""Actual public projection tests; no new publisher downloads."""
import csv,io,json,os,re,subprocess,time
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import urlopen
from playwright.sync_api import expect,sync_playwright
ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:8099/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"advanced-research-evidence"
OUT.mkdir(exist_ok=True)
manifest=json.loads((ROOT/"web/public-directory/manifest.json").read_text())
sources={k:json.loads((ROOT/f"web/public-directory/{k}.json").read_text()) for k in manifest["sources"] if not k.startswith("nursing-")}
def cap(r):
    v=str(r.get("capacity") if r.get("capacity") is not None else "").strip()
    return int(v) if re.fullmatch(r"\d+",v) and int(v)<=9007199254740991 else None
expected=[r for r in sources["nursing"]["records"] if r["state"]=="NY" and cap(r) is not None and 100<=cap(r)<=199]
expected_all=sum(sum(r["state"]=="VT" for r in d["records"]) for d in sources.values())
fire_file="web/public-directory/nursing-fire.json"
fire_payload=(ROOT/fire_file).read_bytes()
fire_projection=json.loads(fire_payload)
fire_by_key={(r["ccn"],r["state"]):r["citation_rows"] for r in fire_projection["records"]}
assert len(fire_by_key)==13909 and sum(fire_by_key.values())==200387
nursing_keys={(r["ccn"],r["state"]) for r in sources["nursing"]["records"]}
assert len(nursing_keys)==14686 and len(nursing_keys-fire_by_key.keys())==777 and fire_by_key.keys()<=nursing_keys
fire_expected={r["ccn"]:ct for r in expected if (ct:=fire_by_key.get((r["ccn"],r["state"]))) is not None and ct>=10}
assert len(fire_expected)==175
fire_query="#advanced?source=nursing&state=NY&min=100&max=199&min_fire_rows=10&run=1"
fire_label="Minimum historical fire citation rows"
hospice_zip_path="web/hospice-service-zip-counts.json"
hospice_zip_payload=(ROOT/hospice_zip_path).read_bytes()
hospice_zip=json.loads(hospice_zip_payload)["records"]
hospice_dir=sources["hospice"]["records"]
hospice_expected={r["ccn"]:hospice_zip[r["ccn"]] for r in hospice_dir if r["state"]=="AZ" and hospice_zip.get(r["ccn"],0)>=96}
hospice_query="#advanced?source=hospice&state=AZ&min_hospice_zip_count=96&run=1"
hospice_label="Minimum distinct ZIPs in historical CMS hospice service records"
assert len(hospice_zip)==5790 and len(hospice_dir)==6470 and len(hospice_expected)==16 and hospice_expected["001500"]==96


server=subprocess.Popen(["python","-m","http.server","8099","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urlopen(URL,timeout=2):break
        except OSError:time.sleep(.1)
    else:raise RuntimeError("local HTTP unavailable")
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,args=["--no-sandbox"])
        checks=[]
        for width in (390,768,1024,1440):
            ctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=ctx.new_page();errors=[];requests=[]
            page.on("pageerror",lambda e:errors.append(str(e)));page.on("request",lambda req:requests.append(req.url))
            start=time.perf_counter();page.goto(URL+"#geography")
            page.locator(".market-region").first.wait_for()
            assert page.locator('[data-aggregation="precomputed"]').count()==1
            assert not any(re.search(r"/public-directory/(?!manifest)[a-z-]+\.json",u) for u in requests),requests
            assert page.locator(".market-region").count()==56
            map_ms=round((time.perf_counter()-start)*1000,1)
            page.goto(URL+"#advanced")
            assert page.locator("input[name=min]").is_disabled()
            page.locator("select[name=source]").select_option("nursing")
            page.locator("select[name=state]").select_option("NY")
            page.locator("input[name=min]").fill("100")
            page.locator("input[name=max]").fill("199")
            page.get_by_role("button",name="Apply search filters").click()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert int(page.locator(".advanced-status").get_attribute("data-total"))==len(expected)
            assert page.locator("tbody tr").count()==min(25,len(expected))
            assert all(100<=int(x.split()[0].replace(",",""))<=199 for x in page.locator("tbody tr td:nth-child(4)").all_inner_texts())
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=str(OUT/f"{width}-advanced.png"),full_page=False)
            page.locator(".advanced-form").screenshot(path=str(OUT/f"{width}-advanced-filters.png"))
            page.locator(".advanced-results").screenshot(path=str(OUT/f"{width}-advanced-results.png"))
            if width==1440:
                assert page.locator("select[name=field]").evaluate("(e)=>e.getBoundingClientRect().width>=220")
                assert page.locator("input[name=max]").evaluate("(e)=>e.getBoundingClientRect().width<400")
            if width==390:
                assert page.locator(".advanced-results").evaluate("(e)=>e.scrollWidth>e.clientWidth")
            with page.expect_download() as info:page.get_by_role("button",name="Export current page (CSV)").click()
            exported=list(csv.DictReader(io.StringIO(info.value.path().read_text())))
            assert len(exported)==min(25,len(expected))
            assert all(x["source"]=="nursing" and x["state"]=="NY" and x["capacity_unit"]=="Certified beds" and 100<=int(x["reported_numeric_capacity"])<=199 for x in exported)
            origin=urlsplit(page.url).fragment
            page.locator("tbody tr a").first.click()
            page.get_by_role("link",name="Back to results").wait_for()
            page.get_by_role("link",name="Back to results").click()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert urlsplit(page.url).fragment==origin
            # Compose historical exact counts with the existing state/certified bed filters via keyboard.
            fire=page.get_by_role("spinbutton",name=fire_label,exact=True)
            fire.focus()
            expect(fire).to_be_focused()
            assert "No matching group means unknown, not zero." in page.locator("#advanced-fire-hint").inner_text()
            fire.fill("10")
            fire.press("Enter")
            summary=page.locator(".advanced-fire-summary")
            summary.wait_for()
            assert "CMS release 2026-10-28" in summary.inner_text()
            assert "Records with no matching citation group are excluded" in summary.inner_text()
            assert summary.get_by_role("link",name="Official CMS fire safety citations").get_attribute("href")=="https://data.cms.gov/provider-data/dataset/ifjz-ge4w"
            status=page.locator('.advanced-status[data-complete="true"]')
            assert status.get_attribute("data-total")==str(len(fire_expected))
            table=page.locator(".advanced-results")
            assert table.get_by_role("columnheader",name="Historical fire citation rows",exact=True).count()==1
            assert table.locator("tbody tr").count()==25
            for row in table.locator("tbody tr").all():
                ccn=row.locator("td:first-child small").inner_text()
                count=row.locator("td:nth-child(5)").inner_text()
                assert int(count)==fire_expected[ccn]
            assert all(100<=int(x.split()[0])<=199 for x in table.locator("td:nth-child(4)").all_inner_texts())
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.screenshot(path=str(OUT/f"{width}-nursing-fire-full.png"),full_page=True,animations="disabled")
            page.locator(".advanced-fire-filter").screenshot(path=str(OUT/f"{width}-nursing-fire-control.png"),animations="disabled")
            assert table.get_attribute("role")=="region"
            assert "scroll horizontally" in table.get_attribute("aria-label")
            if table.evaluate("(t)=>t.scrollWidth>t.clientWidth+1"):
                assert table.evaluate("(t)=>getComputedStyle(t).overflowX==='auto'&&t.tabIndex===0")
                table.focus()
                expect(table).to_be_focused()
                table.press("ArrowRight")
                # Poll the observed keyboard scroll without page.wait_for_function's CSP-restricted eval.
                deadline=time.monotonic()+3
                while not table.evaluate("(t)=>t.scrollLeft>0"):
                    assert time.monotonic()<deadline,"ArrowRight did not scroll the focused results table"
                    time.sleep(0.03)
                assert table.evaluate("(t)=>{t.scrollLeft=t.scrollWidth;return t.scrollLeft>0}")
            table.screenshot(path=str(OUT/f"{width}-nursing-fire-results.png"),animations="disabled")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            origin_fire=urlsplit(page.url).fragment
            table.locator("tbody tr a").first.click()
            page.get_by_role("link",name="Back to results").wait_for()
            page.go_back()
            summary.wait_for()
            assert urlsplit(page.url).fragment==origin_fire and fire.input_value()=="10"
            page.go_forward()
            page.get_by_role("link",name="Back to results").click()
            summary.wait_for()
            assert urlsplit(page.url).fragment==origin_fire
            page.get_by_role("link",name="Next",exact=True).click()
            page.get_by_text("Page 2 ·",exact=False).wait_for()
            assert fire.input_value()=="10" and "min_fire_rows=10" in page.url and status.get_attribute("data-total")==str(len(fire_expected))
            page.get_by_role("link",name="Previous",exact=True).click()
            page.get_by_text("Page 1 ·",exact=False).wait_for()
            page.locator("select[name=source]").select_option("hospital")
            assert fire.is_hidden() and page.locator("input[name=min_fire_rows]").is_disabled()
            page.locator("select[name=source]").select_option("nursing")
            assert fire.is_visible() and fire.input_value()==""
            # Match exact public CMS hospice counts, not inferred geography or current availability.
            page.goto(URL+"#advanced")
            start=len(requests)
            zip_input=page.get_by_label(hospice_label)
            expect(zip_input).to_be_hidden()
            page.locator("select[name=source]").select_option("hospice")
            page.locator("select[name=state]").select_option("AZ")
            expect(zip_input).to_be_visible()
            zip_input.fill("96")
            assert not any(hospice_zip_path in u for u in requests[start:])
            page.get_by_role("button",name="Apply search filters").click()
            hospice_status=page.locator('.advanced-status[data-complete="true"]')
            expect(hospice_status).to_have_attribute("data-total","16")
            hospice_wrap=page.locator(".advanced-results")
            expect(hospice_wrap.get_by_role("columnheader",name="Distinct ZIPs in historical CMS hospice service records")).to_be_attached()
            rows=hospice_wrap.locator("tbody tr")
            assert {r.locator("td").nth(0).locator("small").inner_text():int(r.locator("td").nth(4).inner_text().replace(",","")) for r in rows.all()}==hospice_expected
            assert page.get_by_text("Unmatched agencies are excluded as unknown, not zero.",exact=False).is_visible()
            assert page.get_by_text("The state filter is the agency’s main-office state",exact=False).is_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            assert all(urlsplit(u).netloc==urlsplit(URL).netloc for u in requests[start:]),requests[start:]
            page.locator(".advanced-hospice-zip-filter").screenshot(path=str(OUT/f"{width}-hospice-zip-filter.png"))
            page.screenshot(path=str(OUT/f"{width}-hospice-zip-results.png"),full_page=True)
            with page.expect_download() as info:page.get_by_role("button",name="Export current page (CSV)").click()
            exported=list(csv.DictReader(io.StringIO(info.value.path().read_text(encoding="utf-8"))))
            assert {r["ccn"]:int(r["distinct_zip_count_in_historical_cms_hospice_service_records"]) for r in exported}==hospice_expected
            assert {r["cms_hospice_zip_release"] for r in exported}=={"2026-11-20"}
            assert {r["cms_hospice_zip_source"] for r in exported}=={"https://data.cms.gov/provider-data/dataset/95rg-2usp"}
            before=urlsplit(page.url).fragment
            rows.filter(has_text="001500").get_by_role("link",name="Open historical hospice service evidence",exact=False).click()
            expect(page.locator(".hospice-national-zip[data-evidence='reported'] dd")).to_have_text("96")
            page.get_by_role("link",name="Back to results").click()
            expect(hospice_status).to_have_attribute("data-total","16")
            assert urlsplit(page.url).fragment==before and zip_input.input_value()=="96"
            page.go_back()
            expect(page.locator(".hospice-national-zip[data-evidence='reported'] dd")).to_have_text("96")
            page.go_back()
            expect(hospice_status).to_have_attribute("data-total","16")
            page.locator("select[name=source]").select_option("nursing")
            expect(zip_input).to_be_hidden()
            page.locator("select[name=source]").select_option("hospice")
            assert zip_input.input_value()==""
            page.goto(URL+"#advanced?source=all&state=VT&run=1")
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert int(page.locator(".advanced-status").get_attribute("data-total"))==expected_all
            page.get_by_role("link",name="Next",exact=True).click()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            page.get_by_text("Page 2 ·",exact=False).wait_for()
            page.goto(URL+"#advanced?source=all&min=1&run=1")
            page.get_by_text("Choose one capacity-qualified category",exact=False).wait_for()
            page.goto(URL+"#industry?state=NY")
            page.get_by_role("heading",name="Water treatment & dialysis").wait_for()
            assert page.locator(".industry-grid > .industry-panel h2").all_inner_texts()==["Water treatment & dialysis","Sterilization & infection prevention","Medical imaging & equipment","Fire protection & emergency preparedness","Laboratory & clinical services","Property management & infrastructure"]
            assert page.locator(".water-use-benchmarks").count()==1
            assert page.locator(".water-benchmark-type").count()==3
            page.screenshot(path=str(OUT/f"{width}-industry.png"),full_page=False)
            page.get_by_role("link",name="Dialysis providers",exact=True).click()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert int(page.locator(".advanced-status").get_attribute("data-total"))==sum(r["state"]=="NY" for r in sources["dialysis"]["records"])
            # Minnesota-only referral: no source traffic from viewing the card, no provider data sent to DLI.
            page.goto(URL+"#industry")
            pathway=page.get_by_role("heading",name="Minnesota boiler registration research")
            pathway.wait_for(state="hidden")
            page.locator("select[name=state]").select_option("MN")
            start=len(requests)
            page.get_by_role("button",name="Apply jurisdiction").click()
            pathway.wait_for()
            card=page.locator(".industry-panel").filter(has=pathway)
            assert "Equipment is not linked" in card.inner_text()
            campus_scope="CMS provider records are not a full list of physical campuses."
            assert card.get_by_text(campus_scope,exact=False).is_visible()
            assert "A certificate for one address does not verify equipment at another campus." in card.inner_text()
            assert "requires an account" in card.inner_text()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            card.screenshot(path=str(OUT/f"{width}-industry-minnesota-boiler.png"))
            assert not requests[start:],requests[start:]
            official=card.get_by_role("link",name="Minnesota DLI certificate lookup instructions",exact=False)
            assert official.get_attribute("href")=="https://dli.mn.gov/workers/boiler-engineer/certificate-registration-boilers-and-pressure-vessels"
            assert official.get_attribute("target")=="_blank" and set(official.get_attribute("rel").split())=={"noopener","noreferrer"}
            mn_counts={source:sum(r["state"]=="MN" for r in sources[source]["records"]) for source in ("hospital","nursing")}
            for source,records in mn_counts.items():
                assert records>0
                start=len(requests)
                card.get_by_role("link",name=f"Minnesota {source} provider records").click()
                page.locator('.advanced-status[data-complete="true"]').wait_for()
                assert urlsplit(page.url).fragment==f"advanced?source={source}&state=MN&run=1"
                assert int(page.locator(".advanced-status").get_attribute("data-total"))==records
                assert all(urlsplit(u).netloc==urlsplit(URL).netloc for u in requests[start:]),requests[start:]
                assert all(urlsplit(u).path.rsplit("/",1)[-1] in ("manifest.json",f"{source}.json") for u in requests[start:]),requests[start:]
                page.go_back()
                assert urlsplit(page.url).fragment=="industry?state=MN"
                pathway.wait_for()
            page.go_forward()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert int(page.locator(".advanced-status").get_attribute("data-total"))==mn_counts["nursing"]
            page.go_back()
            pathway.wait_for()
            page.locator("select[name=state]").select_option("NY")
            page.get_by_role("button",name="Apply jurisdiction").click()
            page.wait_for_function("location.hash === '#industry?state=NY'")
            pathway.wait_for(state="hidden")
            page.goto(URL+"?utm_source=chatgpt.com#industry?state=MN")
            assert card.get_by_text(campus_scope,exact=False).is_visible()
            page.reload()
            assert card.get_by_text(campus_scope,exact=False).is_visible()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            card.screenshot(path=str(OUT/f"{width}-industry-minnesota-boiler-warm.png"))
            # Market and quick-search handoffs retain the exact selection and support back/forward.
            page.goto(URL+"#geography?source=hospital&state=NY")
            page.locator(".market-region[data-state=NY][aria-current=true]").wait_for()
            page.get_by_role("link",name="Search this market with advanced filters").click()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert page.locator("select[name=source]").input_value()=="hospital"
            assert page.locator("select[name=state]").input_value()=="NY"
            assert int(page.locator(".advanced-status").get_attribute("data-total"))==sum(r["state"]=="NY" for r in sources["hospital"]["records"])
            page.wait_for_function("window.scrollY<=1")
            page.go_back()
            page.locator(".market-region[data-state=NY][aria-current=true]").wait_for()
            page.go_forward()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            page.goto(URL+"#geography?source=all&state=VT")
            page.locator(".market-region[data-state=VT][aria-current=true]").wait_for()
            page.get_by_role("link",name="Search this market with advanced filters").click()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert int(page.locator(".advanced-status").get_attribute("data-total"))==expected_all
            sample=next(r for r in sources["nursing"]["records"] if r["state"]=="NY")
            term=sample["ccn"]
            page.goto(URL+"#search?"+urlencode({"field":"id","q":term,"state":"NY"}))
            page.locator('.unified-status[data-complete="true"]').wait_for()
            wrap=page.locator(".unified-search-results").first
            assert wrap.evaluate("(e)=>Array.from(e.querySelectorAll('th:nth-child(n+3),td:nth-child(n+3)')).every(c=>getComputedStyle(c).whiteSpace==='nowrap')")
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            if wrap.evaluate("(e)=>e.scrollWidth>e.clientWidth+1"):
                assert wrap.evaluate("(e)=>{e.scrollLeft=e.scrollWidth;const t=e.querySelector('tbody tr td:last-child');return e.scrollLeft>0&&t.getBoundingClientRect().right<=e.getBoundingClientRect().right+2}")
                wrap.evaluate("(e)=>{e.scrollLeft=0}")
            page.get_by_role("link",name="Refine and export matching facilities").click()
            page.locator('.advanced-status[data-complete="true"]').wait_for()
            assert page.locator("select[name=field]").input_value()=="id"
            assert page.locator("input[name=q]").input_value()==term
            assert page.locator("select[name=state]").input_value()=="NY"
            expected_ccn=sum(sum(r["state"]=="NY" and r["ccn"].lower()==term.lower() for r in d["records"]) for d in sources.values())
            assert int(page.locator(".advanced-status").get_attribute("data-total"))==expected_ccn
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            page.screenshot(path=str(OUT/f"{width}-search-handoff.png"),full_page=True)
            page.go_back()
            page.locator('.unified-status[data-complete="true"]').wait_for()
            page.screenshot(path=str(OUT/f"{width}-quick-search-handoff.png"),full_page=True)
            # Missing/invalid aggregate must not turn into a false zero map.
            page.route("**/web/market-summary.json*",lambda route:route.fulfill(status=503,body="unavailable"))
            requests.clear();page.goto(URL+"#geography?source=hospital&state=NY")
            page.locator(".market-region").first.wait_for()
            assert page.locator('[data-aggregation="source-shard-fallback"]').count()==1
            assert any(re.search(r"/public-directory/(?!manifest)[a-z-]+\.json",u) for u in requests)
            assert not errors,errors
            checks.append({"width":width,"map_render_ms":map_ms,"nursing_matches":len(expected),"vermont_matches":expected_all,"export_and_return_state":True,"industry_links":True,"minnesota_boiler_referral":mn_counts,"aggregate_fallback":True,"fire_rows_gte_10_matches":len(fire_expected)})
            ctx.close()
        page=b.new_page()
        for path,needle in [
            ("source=hospital&min_hospice_zip_count=1","Historical hospice ZIP count filtering requires Hospices"),
            ("source=hospice&min_hospice_zip_count=0","Minimum historical hospice ZIP count must be a whole number"),
            ("source=hospice&min_hospice_zip_count=1.5","Minimum historical hospice ZIP count must be a whole number"),
        ]:
            page.goto(URL+"#advanced?"+path+"&run=1")
            expect(page.get_by_text(needle,exact=False)).to_be_visible()
            expect(page.locator(".advanced-results")).to_have_count(0)
        unknown_hospice=next(r for r in hospice_dir if r["state"]=="AZ" and r["ccn"] not in hospice_zip)
        page.goto(URL+"#advanced?"+urlencode({"source":"hospice","state":"AZ","field":"id","q":unknown_hospice["ccn"],"min_hospice_zip_count":1,"run":1}))
        expect(page.locator('.advanced-status[data-complete="true"]')).to_have_attribute("data-total","0")
        expect(page.get_by_text("An unmatched record is unknown, not zero.",exact=False)).to_be_visible()
        page.goto(URL+"#advanced?source=hospice&state=TX&field=id&q=001500&min_hospice_zip_count=96&run=1")
        expect(page.locator('.advanced-status[data-complete="true"]')).to_have_attribute("data-total","0")
        page.goto(URL+"#advanced?source=hospice&state=CA&min_hospice_zip_count=96&run=1")
        expect(page.locator('.advanced-status[data-complete="true"]')).to_have_attribute("data-total","57")
        page.get_by_role("link",name="Next",exact=True).click()
        expect(page.get_by_text("Page 2 ·",exact=False)).to_be_visible()
        assert "min_hospice_zip_count=96" in page.url
        assert page.get_by_label(hospice_label).input_value()=="96"
        hospice_zip_url=URL+hospice_zip_path+"?v=f3edf9398732d0a1"
        directory_path="web/public-directory/hospice.json"
        for path,body,code in (
            (hospice_zip_url,b"unavailable",503),
            (hospice_zip_url,hospice_zip_payload+b" ",200),
            (URL+directory_path,(ROOT/directory_path).read_bytes()+b" ",200),
        ):
            def corrupt(route):
                route.fulfill(status=code,content_type="application/json",body=body)
            intercepted=[]
            def observe_and_corrupt(route):
                intercepted.append(route.request.url)
                corrupt(route)
            page.route(path,observe_and_corrupt)
            page.goto(URL+hospice_query)
            page.reload()
            expect(page.get_by_text("Historical hospice ZIP counts could not be verified.",exact=False)).to_be_visible()
            assert page.locator('.advanced-status[data-complete="false"]').get_attribute("data-total") is None
            expect(page.locator(".advanced-results")).to_have_count(0)
            expect(page.get_by_role("button",name="Export current page (CSV)")).to_have_count(0)
            assert intercepted, path
            page.unroute(path,observe_and_corrupt)

        for query in ("source=all&min_fire_rows=10","source=hospital&min_fire_rows=10"):
            page.goto(URL+"#advanced?"+query+"&run=1")
            page.get_by_text("Historical fire citation filtering requires Nursing homes",exact=True).wait_for()
        for invalid in ("0","-1","1.5","01","200388","2e5"):
            page.goto(URL+"#advanced?source=nursing&min_fire_rows="+invalid+"&run=1")
            page.get_by_text("Minimum historical fire citation rows must be a whole number",exact=False).wait_for()
            assert page.locator(".advanced-results").count()==0
        unknown=next(r for r in sources["nursing"]["records"] if (r["ccn"],r["state"]) not in fire_by_key)
        page.goto(URL+"#advanced?"+urlencode({"source":"nursing","state":unknown["state"],"field":"id","q":unknown["ccn"],"min_fire_rows":1,"run":1}))
        page.get_by_text("No verified citation groups satisfy these filters. This does not mean a provider had zero citations.",exact=True).wait_for()
        assert page.locator('.advanced-status[data-complete="true"]').get_attribute("data-total")=="0"
        assert page.locator(".advanced-results").count()==0
        page.goto(URL+fire_query)
        page.locator(".advanced-fire-summary").wait_for()
        fire_url="**/"+fire_file+"?v=60365b05b5241c28"
        duplicate=json.loads(fire_payload)
        duplicate["records"][0]=duplicate["records"][1]
        state_conflict=json.loads(fire_payload)
        state_conflict["records"][0]["state"]="ZZ"
        for body,code in ((b"unavailable",503),(fire_payload+b" ",200),(json.dumps(duplicate),200),(json.dumps(state_conflict),200)):
            def changed(route):
                route.fulfill(status=code,content_type="application/json",body=body)
            page.route(fire_url,changed)
            page.reload()
            page.get_by_text("Search evidence unavailable. Nursing records were not evaluated.",exact=False).wait_for()
            assert page.locator('.advanced-status[data-complete="false"]').get_attribute("data-total") is None
            assert page.locator(".advanced-results").count()==0
            assert page.get_by_role("button",name="Export current page (CSV)").count()==0
            page.unroute(fire_url,changed)
        # Directory bytes and declared citation release are separate pins from the fire payload.
        stale_snapshot=json.loads((ROOT/"research/snapshot_release_20261125.json").read_text())
        next(x for x in stale_snapshot["sources"] if x["key"]=="nursing-fire")["release"]="2026-09-30"
        for changed_path,changed_bytes in [
            ("**/web/public-directory/nursing.json",(ROOT/"web/public-directory/nursing.json").read_bytes()+b" "),
            ("**/research/snapshot_release_20261125.json",json.dumps(stale_snapshot))
        ]:
            def altered(route):
                route.fulfill(status=200,content_type="application/json",body=changed_bytes)
            page.route(changed_path,altered)
            page.reload()
            page.get_by_text("Search evidence unavailable. Nursing records were not evaluated.",exact=False).wait_for()
            assert page.locator('.advanced-status[data-complete="false"]').get_attribute("data-total") is None
            assert page.locator(".advanced-results").count()==0
            page.unroute(changed_path,altered)
        page.close()
        b.close()
    (OUT/"report.json").write_text(json.dumps({"checks":checks},indent=2))
    print("ADVANCED_RESEARCH_BROWSER_PASS",json.dumps(checks),flush=True)
finally:server.terminate();server.wait(timeout=5)
