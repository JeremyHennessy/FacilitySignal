"""Public visual release gate: normal URL, browser-loaded assets, screenshots.

Local candidate mode uses the identical route checks. The live mode deliberately
does not append a cache-busting revision to the page or asset requests. Review
the uploaded screenshots before reporting any public release complete.
"""
import argparse,base64,csv,hashlib,json,os,subprocess,time
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import urlopen
from collections import Counter
from playwright.sync_api import expect,sync_playwright
ROOT=Path(__file__).resolve().parents[1]
PUBLIC_URL="https://jeremyhennessy.github.io/FacilitySignal/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"pages-live-visual-evidence"
OUT.mkdir(exist_ok=True)
def sha(data):return hashlib.sha256(data).hexdigest()
ASSETS=("web/pages.js","web/pages.css")
HASHES={x:sha((ROOT/x).read_bytes()) for x in ("index.html",*ASSETS,"web/market-boundaries.json","web/market-summary.json","web/public-directory/manifest.json","web/public-directory/long-term-hospital.json","web/public-intelligence.json","web/dialysis-service-evidence.json","web/public-directory/dialysis.json","web/hha-service-evidence.json","web/public-directory/home-health.json","web/nursing-chain-evidence.json","web/public-directory/nursing.json","web/public-directory/hospital.json")}
FIRE_PROJECTION="web/public-directory/nursing-fire.json"
FIRE_PIN=sha((ROOT/FIRE_PROJECTION).read_bytes())
FIRE_URL="advanced?source=nursing&state=NY&min=100&max=199&min_fire_rows=10&run=1"
HOSPICE_ZIP_ROUTE="advanced?source=hospice&state=AZ&min_hospice_zip_count=96&run=1"
HOSPICE_ZIP_PACK="web/hospice-service-zip-counts.json"
HOSPICE_ZIP_DIR="web/public-directory/hospice.json"
HOSPICE_ZIP_HASH=sha((ROOT/HOSPICE_ZIP_PACK).read_bytes())
HOSPICE_ZIP_DIR_HASH=sha((ROOT/HOSPICE_ZIP_DIR).read_bytes())
IRF_PROJECTION="web/public-directory/rehabilitation.json"
IRF_PIN=sha((ROOT/IRF_PROJECTION).read_bytes())
IRF_LABEL="Open this rehabilitation provider on Medicare.gov"
IRF_FIXTURES={"irf-numeric":("673041","TX"),"irf-one-letter":("04T084","AR")}
OP22_FILE="web/vha-op22-coverage.json"
OP22_HASH=sha((ROOT/OP22_FILE).read_bytes()) if (ROOT/OP22_FILE).is_file() else None
VERSIONS={x:x+"?v="+HASHES[x][:16] for x in ASSETS}
COUNTY_FILE="web/fema-county-reference.json"
COUNTY_HASH=sha((ROOT/COUNTY_FILE).read_bytes())
COUNTY_PACK=json.loads((ROOT/COUNTY_FILE).read_text())
MANIFEST=json.loads((ROOT/"web/public-directory/manifest.json").read_text())
TOTAL=MANIFEST["provider_rows"]
LTCH_META=MANIFEST["field_enrichments"]["long-term-hospital"]
LTCH=next(r for r in json.loads((ROOT/"web/public-directory/long-term-hospital.json").read_text())["records"] if r["capacity"])
HOSPITAL=Counter(r["state"] for r in json.loads((ROOT/"web/public-directory/hospital.json").read_text())["records"])
PROVIDER=json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"][0]
DIALYSIS_OBS=json.loads((ROOT/"web/dialysis-service-evidence.json").read_text())["records"]
DIALYSIS_ROWS=json.loads((ROOT/"web/public-directory/dialysis.json").read_text())["records"]
DIALYSIS_LINKED=next(r for r in DIALYSIS_ROWS if r["ccn"] in DIALYSIS_OBS)
DIALYSIS_UNLINKED=next(r for r in DIALYSIS_ROWS if r["ccn"] not in DIALYSIS_OBS)
INSTITUTIONAL_PACK=json.loads((ROOT/"web/institutional-evidence.json").read_text())["sources"]
INSTITUTIONAL_LABELS={"emergency_services":"Emergency services","chain_owned_or_managed":"Chain owned or managed","late_shift":"Shift starting at 5 p.m. or later","in_center_hemodialysis":"In-center hemodialysis","peritoneal_dialysis":"Peritoneal dialysis","home_hemodialysis_training":"Home hemodialysis training","ownership_change_12_months":"Ownership change in preceding 12 months"}
HHA_OBS=json.loads((ROOT/"web/hha-service-evidence.json").read_text())["records"]
HHA_ROWS=json.loads((ROOT/"web/public-directory/home-health.json").read_text())["records"]
HHA_PROFILE=next(r for r in HHA_ROWS if HHA_OBS[r["state"]+":"+r["ccn"]]["Nursing Care"]=="dash_marker")
NURSING_WATER_REPORTS={
    "nursing-water-pa":("395719","PA","https://www.medicare.gov/care-compare/inspections/pdf/nursing-home/395719/health/health-inspection/?date=2025-01-13"),
    "nursing-water-held":("525466","WI",None),
}
HHA_MEDICARE_FIXTURES={
    "hha-medicare-montgomery":("017000","AL","https://www.medicare.gov/care-compare/details/home-health/017000/view-all"),
    "hha-medicare-handoff":("017143","AL","https://www.medicare.gov/care-compare/details/home-health/017143/view-all?state=AL"),
    "hha-medicare-abilene":("457383","TX","https://www.medicare.gov/care-compare/details/home-health/457383/view-all?state=TX"),
    "hha-medicare-lubbock":("457548","TX","https://www.medicare.gov/care-compare/details/home-health/457548/view-all"),
}
FEDERAL_AGENCY_ROUTES={
    "federal-lake-city":("10015F","FL","VA facility and services","https://www.va.gov/north-florida-health-care/locations/lake-city-va-medical-center/"),
    "federal-walter-reed":("21007F","MD","Military Health System quality measures","https://health.mil/Military-Health-Topics/Access-Cost-Quality-and-Safety/Patient-Portal-for-MHS-Quality-Patient-Safety-and-Access-Information/See-How-Were-Doing/MTF-Comparer?DmisIds=0067"),
}
ROUTES=[
    ("overview","overview",lambda page:page.get_by_text(f"{TOTAL:,}",exact=True)),
    ("search","search",lambda page:page.get_by_role("heading",name="Unified search",exact=True)),
    ("advanced","advanced?source=nursing&state=NY&min=100&max=199&run=1",lambda page:page.locator('.advanced-status[data-complete="true"]')),
    ("hospice-zip-search",HOSPICE_ZIP_ROUTE,lambda page:page.locator('.advanced-status[data-total="16"][data-complete="true"]')),
    ("industry","industry?state=NY",lambda page:page.get_by_role("heading",name="Water treatment & dialysis")),
    ("procurement","procurement",lambda page:page.locator('.procurement-pilot[data-qualified="true"]')),
    ("market","geography?source=hospital&state=NY",lambda page:page.locator(".market-region[data-state=NY][aria-current=true]")),
    ("directory","facilities?source=hospital&state=NY",lambda page:page.locator("tbody tr").first),
    ("profile","detail?"+urlencode({"source":"nursing","id":PROVIDER["ccn"],"state":PROVIDER["state"],"section":"sources"}),lambda page:page.get_by_role("heading",name="Evidence availability for this record")),
    ("profile-summary","detail?"+urlencode({"source":"nursing","id":PROVIDER["ccn"],"state":PROVIDER["state"]}),lambda page:page.get_by_role("heading",name="Continue this research")),
    ("nursing-care-compare","detail?"+urlencode({"source":"nursing","id":PROVIDER["ccn"],"state":PROVIDER["state"],"section":"compliance"}),lambda page:page.locator(".nursing-care-compare[data-evidence='source-link']")),
    *((name,"detail?"+urlencode({"source":"nursing","id":ccn,"state":state,"section":"compliance"}),lambda page:page.locator(".nursing-care-compare[data-evidence='source-link']"))
      for name,(ccn,state,_) in NURSING_WATER_REPORTS.items()),
    ("certifications","certifications",lambda page:page.get_by_role("heading",name="Certifications & laboratories",exact=True)),
    ("capacity","capacity?source=dialysis&state=NY",lambda page:page.locator(".capacity-band").first),
    ("ltch-capacity","capacity?source=long-term-hospital",lambda page:page.locator(".ltch-capacity-table")),
    ("ltch-profile","detail?"+urlencode({"source":"long-term-hospital","id":LTCH["ccn"],"state":LTCH["state"],"section":"services"}),lambda page:page.get_by_role("heading",name="Reported capacity and service evidence")),
    ("ltch-quality-publisher","detail?source=long-term-hospital&id=012006&state=AL&section=sources",lambda page:page.locator(".ltch-quality-source[data-evidence='source-link']")),
    ("hospital-care-compare","detail?source=hospital&id=200021&state=ME&section=sources",lambda page:page.locator(".hospital-care-compare[data-evidence='source-link']")),
    *((name,f"detail?source=rehabilitation&id={ccn}&state={state}&section=sources",lambda page:page.locator(".irf-care-compare[data-evidence='source-link']"))
      for name,(ccn,state) in IRF_FIXTURES.items()),
    *((name,f"detail?source=hospital&id={ccn}&state={state}&section=sources",lambda page:page.locator(".federal-hospital-agency[data-evidence='source-link']"))
      for name,(ccn,state,_,_) in FEDERAL_AGENCY_ROUTES.items()),
    ("services","services",lambda page:page.get_by_role("heading",name="ASC service provision arrangements")),
    ("service-topic-asc","services?topic=asc",lambda page:page.get_by_role("heading",name="ASC surgical specialty evidence",exact=True)),
    ("service-topic-dialysis","services?topic=dialysis",lambda page:page.get_by_role("heading",name="Dialysis commencement and continuation evidence",exact=True)),
    ("dialysis-services","dialysis-services?field=hmdlys_srvc_sw&evidence=reported_yes",lambda page:page.locator(".dialysis-status[data-ready=true]")),
    ("hha-services","hha-services?field=Nursing+Care&evidence=yes",lambda page:page.locator(".hha-status[data-ready=true]")),
    ("hha-profile","detail?"+urlencode({"source":"home-health","id":HHA_PROFILE["ccn"],"state":HHA_PROFILE["state"],"section":"services"}),lambda page:page.locator(".hha-profile[data-evidence=qualified]")),
    *((name,f"detail?source=home-health&id={ccn}&state={state}&section=sources",lambda page:page.locator(".hha-care-compare[data-evidence='source-link']"))
      for name,(ccn,state,_) in HHA_MEDICARE_FIXTURES.items()),
    ("dialysis-linked","detail?"+urlencode({"source":"dialysis","id":DIALYSIS_LINKED["ccn"],"state":DIALYSIS_LINKED["state"],"section":"services"}),lambda page:page.locator(".dialysis-profile[data-evidence=corroborated]")),
    ("dialysis-unlinked","detail?"+urlencode({"source":"dialysis","id":DIALYSIS_UNLINKED["ccn"],"state":DIALYSIS_UNLINKED["state"],"section":"services"}),lambda page:page.locator(".dialysis-profile[data-evidence=unlinked]")),
    ("financial-research","financial-research",lambda page:page.get_by_role("heading",name="Home health FY2024 cost-report structure")),
    ("saved-portfolio","saved-portfolio",lambda page:page.locator(".portfolio-count")),
    ("hospital-infrastructure","hospital-infrastructure",lambda page:page.get_by_role("heading",name="Hospital infrastructure and affiliation count coverage")),
    ("nursing-portfolios","nursing-portfolios",lambda page:page.get_by_role("heading",name="Nursing cross-source group corroboration")),
    ("compliance","compliance-research",lambda page:page.get_by_role("heading",name="Nursing inspection and dispute flags")),
    ("citations","citations?source=nursing-health&state=NY",lambda page:page.get_by_role("columnheader",name="Historical citation rows")),
    ("hospital-surveys","hospital-surveys",lambda page:page.get_by_role("heading",name="Hospital survey coverage",exact=True)),
    ("equipment","equipment-environment",lambda page:page.get_by_role("heading",name="FDA mammography directory")),
    ("ownership","ownership",lambda page:page.get_by_role("heading",name="Ownership evidence coverage",exact=True)),
    ("sources","sources",lambda page:page.locator("tbody tr").first),
    ("data","data-evidence",lambda page:page.get_by_role("heading",name="Hospital-to-laboratory reference evidence")),
]
def ordinary_entry(browser,base,utm,attempts):
    """New context for each propagation retry; normal navigation, no revision query."""
    last="no navigation"
    for i in range(attempts):
        context=browser.new_context(viewport={"width":1440,"height":900})
        page=context.new_page()
        responses=[]
        page.on("response",lambda resp:responses.append(resp))
        try:
            res=page.goto(base+utm+"#geography",wait_until="load",timeout=30000)
            assert res and res.status==200,"HTTP status"
            assert sha(res.body())==HASHES["index.html"],"Ordinary entry point is stale"
            page.locator(".market-region").first.wait_for(timeout=8000)
            assert page.locator(".market-region").count()==len(MANIFEST["jurisdictions"])
            assert page.locator("script[src]").get_attribute("src")==VERSIONS["web/pages.js"]
            assert page.locator("link[rel=stylesheet]").get_attribute("href")==VERSIONS["web/pages.css"]
            for asset,version in VERSIONS.items():
                seen=[resp for resp in responses if resp.url==base+version]
                assert seen and sha(seen[-1].body())==HASHES[asset],"Browser received stale "+asset
            geo=[resp for resp in responses if resp.url==base+"web/market-boundaries.json"]
            assert geo and sha(geo[-1].body())==HASHES["web/market-boundaries.json"],"Browser received stale geography"
            summary=[resp for resp in responses if resp.url==base+"web/market-summary.json?v="+LTCH_META["projection_sha256"][:16]]
            assert summary and sha(summary[-1].body())==HASHES["web/market-summary.json"],"Browser received stale regional summary"
            assert page.locator('[data-aggregation="precomputed"]').count()==1
            manifests=[resp for resp in responses if resp.url==base+"web/public-directory/manifest.json"]
            assert manifests and sha(manifests[-1].body())==HASHES["web/public-directory/manifest.json"],"Browser received stale public manifest"
            # Warm-cache reload is deliberately in the same context and ordinary URL.
            page.reload(wait_until="load")
            page.locator(".market-region").first.wait_for(timeout=15000)
            assert page.locator(".market-region").count()==len(MANIFEST["jurisdictions"])
            assert page.locator("script[src]").get_attribute("src")==VERSIONS["web/pages.js"]
            page.locator(".market-map-frame").screenshot(path=str(OUT/("ordinary-utm-map.png" if utm else "ordinary-map.png")))
            return {"url":base+utm+"#geography","fresh_and_warm_map":True,"attempts":i+1,"actual_loaded_assets":HASHES}
        except Exception as e:
            last=str(e)[:500]
            if i+1==attempts:raise AssertionError("Normal user URL failed: "+last) from e
            time.sleep(5)
        finally:context.close()
def water_benchmark_entry(context,base,width,utm):
    """Official aggregate facts, exact assets, no private fetch, ordinary and warm."""
    page=context.new_page()
    replies=[];requests=[];errors=[]
    page.on("response",lambda resp:replies.append(resp))
    page.on("request",lambda req:requests.append(req.url))
    page.on("pageerror",lambda err:errors.append(str(err)))
    url=base+utm+"#industry?state=NY"
    label="utm" if utm else "ordinary"
    panel=page.locator(".water-use-benchmarks")
    expected=[
        ["55.71 median US gal/ft²/year","347 submitted observations","25th–75th percentile: 38.28–77.44","5th–95th percentile: 14.30–151.18","Separate operating-characteristic median: 107,000 US gal / hospital bed / year"],
        ["23.40 median US gal/ft²/year","1,177 submitted observations","25th–75th percentile: 12.86–38.82","5th–95th percentile: 5.73–84.71","Separate operating-characteristic median: Not published"],
        ["56.41 median US gal/ft²/year","1,232 submitted observations","25th–75th percentile: 39.80–77.69","5th–95th percentile: 22.18–129.26","Separate operating-characteristic median: 39,800 US gal / resident / year"],
    ]
    for visit in ("fresh","warm"):
        replies.clear();requests.clear()
        res=(page.goto(url,wait_until="load",timeout=30000) if visit=="fresh" else page.reload(wait_until="load",timeout=30000))
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        panel.wait_for()
        assert page.get_by_role("heading",name="Water treatment & dialysis",exact=True).is_visible()
        cards=panel.locator(".water-benchmark-type")
        assert cards.count()==3
        assert cards.locator("dt").all_inner_texts()==["General medical & surgical hospital","Medical office","Senior living community"]
        assert [c.locator("dd").all_inner_texts() for c in cards.all()]==expected
        for phrase in ("2019 reporting year","not jurisdiction-filtered","not statistically representative","did not independently verify","not facility inventories","different denominators"):
            assert phrase in panel.inner_text(),phrase
        link=panel.get_by_role("link",name="EPA water-use intensity technical reference",exact=False)
        assert link.get_attribute("href")=="https://www.energystar.gov/sites/default/files/tools/National%20WUI%20Technical%20Reference%202023_0719b.pdf" and link.get_attribute("target")=="_blank"
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        assert not errors and all(u.startswith(base) for u in requests),(width,label,visit,errors,requests)
        for asset,version in VERSIONS.items():
            seen=[r for r in replies if r.url==base+version]
            assert seen and sha(seen[-1].body())==HASHES[asset],(width,label,visit,asset)
        panel.screenshot(path=str(OUT/f"{width}-water-benchmark-{label}-{visit}.png"),animations="disabled")
    # Jurisdiction changes do not change the national aggregate reference.
    page.locator('select[name="state"]').select_option("MN")
    page.get_by_role("button",name="Apply jurisdiction").click()
    page.get_by_role("heading",name="Minnesota boiler registration research").wait_for()
    assert [c.locator("dd").all_inner_texts() for c in panel.locator(".water-benchmark-type").all()]==expected
    page.go_back()
    # Use the actual fragment, not a glob match for the literal query delimiter.
    assert urlsplit(page.url).fragment=="industry?state=NY",page.url
    expect(page.locator('select[name="state"]')).to_have_value("NY")
    panel.wait_for()
    assert [c.locator("dd").all_inner_texts() for c in panel.locator(".water-benchmark-type").all()]==expected
    page.close()
    return {"width":width,"route":"industry?state=NY","entry":label,"fresh_and_warm":True,"facts":3,"screenshots":2}

def minnesota_industry_entry(context,base,width,utm):
    """Check the changed route at the actual normal entry point, including warm cache."""
    page=context.new_page()
    replies=[]
    errors=[]
    requests=[]
    page.on("response",lambda resp:replies.append(resp))
    page.on("request",lambda req:requests.append(req.url))
    page.on("pageerror",lambda err:errors.append(str(err)))
    url=base+utm+"#industry?state=MN"
    label="utm" if utm else "ordinary"
    title=page.get_by_role("heading",name="Minnesota boiler registration research")
    card=page.locator(".industry-panel").filter(has=title)
    for visit in ("fresh","warm"):
        replies.clear()
        requests.clear()
        res=(page.goto(url,wait_until="load",timeout=30000) if visit=="fresh"
             else page.reload(wait_until="load",timeout=30000))
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        title.wait_for()
        assert card.get_by_text("CMS provider records are not a full list of physical campuses.",exact=False).is_visible()
        assert "A certificate for one address does not verify equipment at another campus." in card.inner_text()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        assert not errors and all(u.startswith(base) for u in requests),(width,label,visit,errors,requests)
        for asset,version in VERSIONS.items():
            seen=[r for r in replies if r.url==base+version]
            assert seen and sha(seen[-1].body())==HASHES[asset],(width,label,visit,asset)
        for source in ("hospital","nursing"):
            link=card.get_by_role("link",name=f"Minnesota {source} provider records")
            assert link.get_attribute("href")==f"#advanced?source={source}&state=MN&run=1"
        state_link=card.get_by_role("link",name="Minnesota DLI certificate lookup instructions",exact=False)
        assert state_link.get_attribute("href")=="https://dli.mn.gov/workers/boiler-engineer/certificate-registration-boilers-and-pressure-vessels"
        assert state_link.get_attribute("target")=="_blank"
        card.screenshot(path=str(OUT/f"{width}-industry-minnesota-{label}-{visit}.png"))
    page.close()
    return {"width":width,"route":"industry?state=MN","entry":label,"fresh_and_warm":True,
            "actual_loaded_assets":{asset:HASHES[asset] for asset in ("index.html",*ASSETS)}}


def irf_source_card(page,base,responses,ccn,state):
    card=page.locator(".irf-care-compare[data-evidence='source-link']")
    card.wait_for()
    link=card.get_by_role("link",name=IRF_LABEL,exact=True)
    assert link.get_attribute("href")==(
        f"https://www.medicare.gov/care-compare/details/inpatient-rehabilitation/{ccn}/view-all/?state={state}"
    )
    assert link.get_attribute("referrerpolicy")=="no-referrer"
    assert "does not verify a parent hospital, a physical site, or current compliance" in card.inner_text()
    actual={}
    for address in (IRF_PROJECTION,IRF_PROJECTION+"?v="+IRF_PIN[:16]):
        replies=[r for r in responses if r.url==base+address]
        assert replies and sha(replies[-1].body())==IRF_PIN,(ccn,address,"Browser loaded wrong IRF bytes")
        actual[address]=IRF_PIN
    return card,actual

def verify_irf_asset(response,url,expected,*,warm,cold_validators,cdp,events,extras):
    """Require digest of bytes used by Chromium, never just a cache validator."""
    assert response.url==url and response.request.method=="GET","IRF asset request identity changed"
    assert not response.request.redirected_from and not response.request.redirected_to,"IRF asset redirect is not eligible"
    assert not response.from_service_worker,"IRF service-worker response is not eligible"
    if response.status==200:
        actual=sha(response.body())
        assert actual==expected,"Stale IRF browser asset"
        return {"browser_status":200,"sha256":actual}
    assert response.status==304 and warm and cold_validators is not None,"IRF asset has no eligible verified warm response"
    req=response.request.all_headers()
    if req.get("if-none-match"):
        assert req["if-none-match"]==cold_validators.get("etag"),"IRF validator differs from cold bytes"
    else:
        assert req.get("if-modified-since") and req["if-modified-since"]==cold_validators.get("last-modified"),"IRF validator absent or differs from cold bytes"
    matches=[e for e in events if e["response"]["url"]==url]
    assert len(matches)==1,"IRF revalidation response not unique"
    n=matches[0]
    assert n["response"]["status"] in (200,304) and not n["response"].get("fromServiceWorker",False),"IRF revalidation provenance changed"
    rid=n["requestId"]
    assert [status for k,status in extras if k==rid]==[304],"IRF wire 304 not established"
    raw=cdp.send("Network.getResponseBody",{"requestId":rid})
    body=base64.b64decode(raw["body"],validate=True) if raw["base64Encoded"] else raw["body"].encode("utf-8")
    actual=sha(body)
    assert actual==expected,"Stale revalidated IRF browser asset"
    return {"wire_status":304,"sha256":actual}

def irf_ordinary_entry(context,base,width,utm):
    """Use the actual profile deep link with ordinary/UTM navigation, then warm reload."""
    page=context.new_page()
    replies=[];errors=[]
    page.on("response",lambda reply:replies.append(reply))
    page.on("pageerror",lambda error:errors.append(str(error)))
    label="utm" if utm else "ordinary"
    ccn,state=IRF_FIXTURES["irf-one-letter"]
    url=base+utm+f"#detail?source=rehabilitation&id={ccn}&state={state}&section=sources"
    targets={base+address for address in VERSIONS.values()}
    cdp=context.new_cdp_session(page);cdp.send("Network.enable")
    events=[];extras=[];validators={};verified=[]
    cdp.on("Network.responseReceived",lambda e:events.append(e) if e["response"]["url"] in targets else None)
    cdp.on("Network.responseReceivedExtraInfo",lambda e:extras.append((e["requestId"],e["statusCode"])))
    for visit in ("fresh","warm"):
        replies.clear();events.clear();extras.clear()
        res=page.goto(url,wait_until="load") if visit=="fresh" else page.reload(wait_until="load")
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        card,actual=irf_source_card(page,base,replies,ccn,state)
        for asset,version in VERSIONS.items():
            expected=base+version
            seen=[resp for resp in replies if resp.url==expected]
            diagnostic={"width":width,"entry":label,"visit":visit,"asset":asset,"statuses":[r.status for r in seen],
                        "redirect_chain":[bool(r.request.redirected_from or r.request.redirected_to) for r in seen]}
            print("IRF_ASSET_OBSERVATION",json.dumps(diagnostic),flush=True)
            assert len(seen)==1,diagnostic
            evidence=verify_irf_asset(seen[0],expected,HASHES[asset],warm=visit=="warm",
                cold_validators=validators.get(asset),cdp=cdp,events=events,extras=extras)
            if visit=="fresh":validators[asset]=seen[0].all_headers()
            actual[asset]=evidence["sha256"]
            if evidence.get("wire_status")==304:verified.append({"asset":asset,**evidence})
        assert not errors,errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        if visit=="warm":card.screenshot(path=str(OUT/f"{width}-irf-{label}-warm-card.png"),animations="disabled")
    for ccn,state in (("04R334","AR"),("02TA01","AK")):
        page.goto(base+utm+f"#detail?source=rehabilitation&id={ccn}&state={state}&section=sources")
        page.locator(".profile-meta").get_by_text("CCN "+ccn,exact=True).wait_for()
        page.locator(".irf-care-compare[data-evidence='unavailable']").wait_for()
        assert page.get_by_role("link",name=IRF_LABEL,exact=True).count()==0
    assert not errors,errors
    cdp.detach()
    return {"width":width,"route":"irf-"+label,"url":url,"fresh_and_warm":True,
            **({"body_revalidated_assets":verified} if verified else {}),
            "r_and_two_letter_hold":True,"actual_loaded_assets":{"index.html":HASHES["index.html"],**actual},
            "screenshot":f"{width}-irf-{label}-warm-card.png"}

def fire_ordinary_entry(context,base,width,utm):
    """Verify the combined published-data filter at the normal entry point and a warm reload."""
    page=context.new_page()
    replies=[];errors=[]
    page.on("response",lambda reply:replies.append(reply))
    page.on("pageerror",lambda error:errors.append(str(error)))
    label="utm" if utm else "ordinary"
    url=base+utm+"#"+FIRE_URL
    control=page.locator(".advanced-fire-filter")
    table=page.locator(".advanced-results")
    for visit in ("fresh","warm"):
        replies.clear()
        res=page.goto(url,wait_until="load") if visit=="fresh" else page.reload(wait_until="load")
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        status=page.locator(".advanced-status[data-complete='true']")
        status.wait_for()
        assert status.get_attribute("data-total")=="175",(width,label,visit,status.inner_text())
        assert control.get_by_role("spinbutton",name="Minimum historical fire citation rows").input_value()=="10"
        assert "No matching group means unknown, not zero." in control.inner_text()
        summary=page.locator(".advanced-fire-summary")
        assert summary.get_by_role("link").get_attribute("href")=="https://data.cms.gov/provider-data/dataset/ifjz-ge4w"
        assert "Records with no matching citation group are excluded" in summary.inner_text()
        assert table.get_by_role("columnheader",name="Historical fire citation rows",exact=True).count()==1
        counts=[int(x) for x in table.locator("tbody tr td:nth-child(5)").all_inner_texts()]
        assert len(counts)==25 and min(counts)>=10
        assert not errors,errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,label,visit)
        addresses={version:HASHES[x] for x,version in VERSIONS.items()}
        for x in ("web/public-directory/nursing.json","web/public-directory/manifest.json"):
            addresses[x]=HASHES[x]
        addresses[FIRE_PROJECTION+"?v="+FIRE_PIN[:16]]=FIRE_PIN
        for address,expected in addresses.items():
            seen=[r for r in replies if r.url==base+address]
            assert seen and sha(seen[-1].body())==expected,(width,label,visit,address)
        if visit=="warm":
            page.screenshot(path=str(OUT/f"{width}-fire-{label}-warm-full.png"),full_page=True,animations="disabled")
            control.screenshot(path=str(OUT/f"{width}-fire-{label}-warm-control.png"),animations="disabled")
            assert table.get_attribute("role")=="region" and "scroll horizontally" in table.get_attribute("aria-label")
            if table.evaluate("(t)=>t.scrollWidth>t.clientWidth+1"):
                assert table.evaluate("(t)=>getComputedStyle(t).overflowX==='auto'&&t.tabIndex===0")
                assert table.evaluate("(t)=>{t.scrollLeft=t.scrollWidth;return t.scrollLeft>0}")
            table.screenshot(path=str(OUT/f"{width}-fire-{label}-warm-results.png"),animations="disabled")
    return {"width":width,"route":"nursing-fire-"+label,"url":url,"fresh_and_warm":True,"matched_groups":175,
            "actual_loaded_assets":{"index.html":HASHES["index.html"],**addresses},
            "screenshot":f"{width}-fire-{label}-warm-full.png"}

SPRINKLER_SOURCES={
    "CMS March 2026 policy reminder":"https://www.cms.gov/medicare/health-safety-standards/quality-safety-oversight-general-information/quality-safety-special-alerts/reminder-upcoming-deadline-sprinkler-system-requirement-existing-health-care-occupancies-high-rise",
    "CMS Fire Safety Survey Report (2786R PDF)":"https://www.cms.gov/Medicare/CMS-Forms/CMS-Forms/Downloads/CMS2786R.pdf",
    "Long-term care rule (42 CFR 483.90)":"https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-G/part-483/subpart-B/section-483.90",
}
def sprinkler_policy_entry(context,base,width,utm):
    """Entry and warm verification of law-reference content, not a provider determination."""
    page=context.new_page()
    replies=[];errors=[];requests=[]
    page.on("response",lambda reply:replies.append(reply))
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.on("request",lambda req:requests.append(req.url))
    label="utm" if utm else "ordinary"
    url=base+utm+"#equipment-environment"
    policy=page.get_by_role("region",name="CMS high-rise sprinkler requirements")
    addresses={**VERSIONS,"web/public-intelligence.json":"web/public-intelligence.json"}
    targets={base+address for address in addresses.values()}
    cdp=context.new_cdp_session(page);cdp.send("Network.enable")
    events=[];extras=[];validators={};verified=[]
    cdp.on("Network.responseReceived",lambda e:events.append(e) if e["response"]["url"] in targets else None)
    cdp.on("Network.responseReceivedExtraInfo",lambda e:extras.append((e["requestId"],e["statusCode"])))
    for visit in ("fresh","warm"):
        replies.clear();requests.clear();events.clear();extras.clear()
        res=page.goto(url,wait_until="load") if visit=="fresh" else page.reload(wait_until="load")
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        policy.wait_for()
        assert page.locator(".intelligence-table").count()==6
        for word in ("July 5, 2028","August 13, 2013","§ 19.4.2.1","§§ 18.4.2 and 11.8","cannot establish a building’s occupancy class"):
            assert word in policy.inner_text(),(width,label,word)
        assert [v.strip() for v in policy.locator(".sprinkler-survey-tags strong").all_inner_texts()]==["K421:","K351:","K353:","K354:"]
        assert {x.inner_text():x.get_attribute("href") for x in policy.get_by_role("link").all()}==SPRINKLER_SOURCES
        assert all(r.startswith(base) for r in requests),requests
        assets={"index.html":HASHES["index.html"]}
        for asset,address in addresses.items():
            exact_url=base+address
            seen=[r for r in replies if r.url==exact_url]
            diagnostic={"width":width,"entry":label,"visit":visit,"asset":asset,
                        "statuses":[r.status for r in seen],
                        "redirect_chain":[bool(r.request.redirected_from or r.request.redirected_to) for r in seen],
                        "cdp_wire_statuses":[status for e in events if e["response"]["url"]==exact_url
                                             for rid,status in extras if rid==e["requestId"]]}
            print("SPRINKLER_ASSET_OBSERVATION",json.dumps(diagnostic),flush=True)
            assert len(seen)==1,diagnostic
            evidence=verify_irf_asset(seen[0],exact_url,HASHES[asset],warm=visit=="warm",
                cold_validators=validators.get(asset),cdp=cdp,events=events,extras=extras)
            if visit=="fresh":validators[asset]=seen[0].all_headers()
            assets[asset]=evidence["sha256"]
            if evidence.get("wire_status")==304:verified.append({"asset":asset,**evidence})
        assert not errors,errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        if visit=="warm":
            page.screenshot(path=str(OUT/f"{width}-sprinkler-{label}-warm-full.png"),full_page=True,animations="disabled")
            policy.screenshot(path=str(OUT/f"{width}-sprinkler-{label}-warm-card.png"),animations="disabled")
    return {"width":width,"route":"sprinkler-policy-"+label,"url":url,"fresh_and_warm":True,
            "actual_loaded_assets":assets,"validated_304_assets":verified,"screenshot":f"{width}-sprinkler-{label}-warm-card.png"}

WATER_GUIDANCE={
    "CMS hospital survey guidance (PDF)":"https://www.cms.gov/files/document/qso-25-24-hospitals-original-release-date-2025-09-05.pdf#page=85",
    "CMS nursing-home survey guidance (PDF)":"https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/Downloads/som107ap_pp_guidelines_ltcf.pdf",
    "FDA-recognized device-processing standard":"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfstandards/detail.cfm?standard__identification_no=44775",
}
DS_IMPLANTS_IFU="https://www.dentsplysirona.com/content/dam/master/product-procedure-brand-categories/implant-dentistry/product-categories/kits-and-trays/ifu/7206/IMP-US-IFU-DS-Implants-Trays-EN-US-7206-2024-02.pdf"
AESCULAP_IFU="https://aesculapusaifus.com/wp-content/uploads/2023/08/SOP-AIC-5001592-Aesculap-SterilContainer-System.pdf"
WATER_IFU_LINKS={
    "Washtray Overlay instruction (PDF, page 3)":DS_IMPLANTS_IFU+"#page=3",
    "Mechanical final-rinse recommendation (PDF, page 2)":DS_IMPLANTS_IFU+"#page=2",
    "Aesculap water quality (PDF, pages 10–11)":AESCULAP_IFU+"#page=10",
    "Aesculap mechanical context (PDF, page 12)":AESCULAP_IFU+"#page=12",
    "Aesculap manual context (PDF, page 14)":AESCULAP_IFU+"#page=14",
}
def water_pathway_entry(context,base,width,utm):
    """Official references and one exact dated example; never broad coverage."""
    page=context.new_page()
    replies=[];errors=[];requests=[]
    page.on("response",lambda reply:replies.append(reply))
    page.on("pageerror",lambda error:errors.append(str(error)))
    page.on("request",lambda req:requests.append(req.url))
    label="utm" if utm else "ordinary"
    url=base+utm+"#equipment-environment"
    policy=page.locator(".water-research-pathway")
    validators={}
    for visit in ("fresh","warm"):
        replies.clear()
        res=page.goto(url,wait_until="load") if visit=="fresh" else page.reload(wait_until="load")
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"]
        policy.wait_for()
        assert page.locator(".intelligence-table").count()==6
        links={x.text_content():x.get_attribute("href") for x in policy.locator('a[target="_blank"]').all()}
        assert links=={**WATER_GUIDANCE,**WATER_IFU_LINKS},links
        for text in ("A-0750 (§482.42(a)(3))","general tag alone does not establish a water finding","does not establish a blanket CMS requirement","not national water-finding coverage"):
            assert text in policy.inner_text(),text
        assets={"index.html":HASHES["index.html"]}
        for asset,address in {**VERSIONS,"web/public-intelligence.json":"web/public-intelligence.json"}.items():
            seen=[r for r in replies if r.url==base+address]
            assert seen,(width,label,visit,asset)
            response=seen[-1]
            if response.status==304:
                # A 304 has no body. Require the same context to revalidate the
                # exact 200 response verified during this route's cold visit.
                request_headers=response.request.all_headers()
                assert visit=="warm" and any(value and request_headers.get(key)==value for key,value in validators.get(asset,())),(width,label,visit,asset)
            else:
                assert response.status==200 and sha(response.body())==HASHES[asset],(width,label,visit,asset)
                if visit=="fresh":
                    headers=response.all_headers()
                    validators[asset]=(("if-none-match",headers.get("etag")),("if-modified-since",headers.get("last-modified")))
            assets[asset]=HASHES[asset]
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    example=policy.locator(".water-manufacturer-example")
    summary=example.get_by_text("Manufacturer examples: ST108 in device documents",exact=True)
    assert not example.get_by_role("link").first.is_visible()
    summary.focus()
    summary.press("Enter")
    expect(example.get_by_role("link").first).to_be_visible()
    for text in ("7206-en_US Rev. 003 C (February 2024)","step 3","specifies Critical Water","excludes the overlay","SOP-AIC-5001592 Rev. 9.0 (March 2025)","AAMI ST108:2023","general final-rinse and steam-generation recommendation","only final-rinse option for PrimeLine and PrimeLine Pro","do not verify current instructions","or CMS adoption of ST108"):
        assert text in example.inner_text(),text
    assert all(a.get_attribute("referrerpolicy")=="no-referrer" for a in example.get_by_role("link").all())
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    example.screenshot(path=str(OUT/f"{width}-water-ifu-{label}.png"),animations="disabled")
    summary.press("Enter")
    expect(example.get_by_role("link").first).not_to_be_visible()
    policy.screenshot(path=str(OUT/f"{width}-water-pathway-{label}.png"),animations="disabled")
    policy.get_by_role("link",name="Open the Riverside building-water finding",exact=True).click()
    evidence=page.locator(".nursing-water-report")
    expect(evidence.get_by_role("heading")).to_be_focused()
    assert "Survey 2025-01-13 · CMS-2567 · F880 · page 25" in evidence.inner_text()
    assert "source=nursing&id=395719&state=PA&section=compliance&evidence=building-water" in page.url
    evidence.screenshot(path=str(OUT/f"{width}-water-pathway-{label}-case.png"),animations="disabled")
    page.get_by_role("link",name="Back to results",exact=True).click()
    policy.wait_for()
    assert page.url==url and not errors and all(r.startswith(base) for r in requests)
    return {"width":width,"route":"water-pathway-"+label,"url":url,"fresh_and_warm":True,
            "actual_loaded_assets":assets,"screenshot":f"{width}-water-pathway-{label}.png"}

def hospice_zip_entry(context,base,width,utm):
    page=context.new_page()
    replies=[];errors=[]
    page.on("response",lambda reply:replies.append(reply))
    page.on("pageerror",lambda error:errors.append(str(error)))
    label="utm" if utm else "ordinary"
    url=base+utm+"#"+HOSPICE_ZIP_ROUTE
    table=page.locator(".advanced-results")
    addresses={base+address:HASHES[asset] for asset,address in VERSIONS.items()}
    addresses[base+HOSPICE_ZIP_DIR]=HOSPICE_ZIP_DIR_HASH
    addresses[base+HOSPICE_ZIP_PACK+"?v="+HOSPICE_ZIP_HASH[:16]]=HOSPICE_ZIP_HASH
    for visit in ("fresh","warm"):
        replies.clear()
        res=page.goto(url,wait_until="load") if visit=="fresh" else page.reload(wait_until="load")
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        page.locator('.advanced-status[data-total="16"][data-complete="true"]').wait_for()
        row=table.locator("tbody tr").filter(has_text="001500")
        assert row.count()==1 and row.locator("td").nth(4).inner_text()=="96"
        assert row.get_by_role("link",name="Open historical hospice service evidence",exact=False).get_attribute("href").startswith("#detail?source=hospice&id=001500&state=AZ&section=services&return=")
        assert page.get_by_text("Unmatched agencies are excluded as unknown, not zero.",exact=False).is_visible()
        assert page.locator("input[name=min_hospice_zip_count]").input_value()=="96"
        for address,digest in addresses.items():
            seen=[r for r in replies if r.url==address]
            assert seen and sha(seen[-1].body())==digest,(width,label,visit,address)
        assert not errors,errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        if visit=="warm":
            page.locator(".advanced-hospice-zip-filter").screenshot(path=str(OUT/f"{width}-hospice-zip-{label}-warm-control.png"),animations="disabled")
            table.evaluate("(t)=>{const count=t.querySelector('tbody tr td:nth-child(5)');t.scrollLeft=count.offsetLeft}")
            table.screenshot(path=str(OUT/f"{width}-hospice-zip-{label}-warm-results.png"),animations="disabled")
    return {"width":width,"route":"hospice-zip-"+label,"url":url,"fresh_and_warm":True,"matches":16,
            "actual_loaded_assets":{"index.html":HASHES["index.html"],**addresses},"screenshot":f"{width}-hospice-zip-{label}-warm-control.png"}

HHA_ZIP_ROUTE="hha-services?"+urlencode({"state":"AL","field":"Nursing Care","evidence":"yes","required":"Physical Therapy|Occupational Therapy","min_zip_count":200})
HHA_ZIP_PATH="web/home-health-service-zip-counts.json"
HHA_ZIP_HASH=sha((ROOT/HHA_ZIP_PATH).read_bytes())
def hha_zip_service_entry(context,base,width,utm):
    page=context.new_page()
    replies=[];errors=[]
    page.on("response",lambda reply:replies.append(reply))
    page.on("pageerror",lambda error:errors.append(str(error)))
    label="utm" if utm else "ordinary"
    url=base+utm+"#"+HHA_ZIP_ROUTE
    table=page.locator(".hha-zip-results")
    addresses={base+address:HASHES[asset] for asset,address in VERSIONS.items()}
    for asset in ("web/public-directory/home-health.json","web/hha-service-evidence.json",HHA_ZIP_PATH):
        digest=HHA_ZIP_HASH if asset==HHA_ZIP_PATH else HASHES[asset]
        addresses[base+asset+("" if "public-directory" in asset else "?v="+digest[:16])]=digest
    for visit in ("fresh","warm"):
        replies.clear()
        res=page.goto(url,wait_until="load") if visit=="fresh" else page.reload(wait_until="load")
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        page.locator('.hha-status[data-total="2"][data-ready="true"]').wait_for()
        row=table.locator("tbody tr").filter(has_text="017000")
        assert row.count()==1 and row.locator("td").last.inner_text()=="453"
        assert row.get_by_role("link",name="ALABAMA DEPARTMENT OF PUBLIC HEALTH HOME CARE",exact=True).get_attribute("href").startswith("#detail?source=home-health&id=017000&state=AL&section=services&return=")
        assert page.get_by_text("Agency state is reported office state",exact=False).is_visible()
        assert page.locator("input[name=min_zip_count]").input_value()=="200"
        for address,digest in addresses.items():
            seen=[r for r in replies if r.url==address]
            assert seen and sha(seen[-1].body())==digest,(width,label,visit,address)
        assert not errors,errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        if visit=="warm":
            page.locator(".hha-zip-filter").screenshot(path=str(OUT/f"{width}-hha-zip-{label}-warm-control.png"),animations="disabled")
            table.evaluate("(t)=>{t.scrollLeft=t.scrollWidth}")
            table.screenshot(path=str(OUT/f"{width}-hha-zip-{label}-warm-results.png"),animations="disabled")
    return {"width":width,"route":"hha-zip-"+label,"url":url,"fresh_and_warm":True,"matches":2,
            "actual_loaded_assets":{"index.html":HASHES["index.html"],**addresses},"screenshot":f"{width}-hha-zip-{label}-warm-control.png"}

DIALYSIS_COMBINED_ROUTE="dialysis-services?state=NY&field=dlys_stn_cnt&evidence=reported_count&min=20&require_peritoneal=yes"
def dialysis_combined_entry(context,base,width,utm):
    """Same-release approved stations AND affirmative in-center PD, not current services."""
    page=context.new_page()
    replies=[];errors=[]
    page.on("response",lambda reply:replies.append(reply))
    page.on("pageerror",lambda error:errors.append(str(error)))
    label="utm" if utm else "ordinary"
    url=base+utm+"#"+DIALYSIS_COMBINED_ROUTE
    scope=page.locator(".dialysis-pd-scope")
    table=page.locator(".dialysis-results")
    source="web/dialysis-service-evidence.json"
    directory="web/public-directory/dialysis.json"
    addresses={**VERSIONS,source:source+"?v="+HASHES[source][:16],directory:directory}
    targets={base+address for address in addresses.values()}
    cdp=context.new_cdp_session(page);cdp.send("Network.enable")
    events=[];extras=[];validators={};verified=[]
    cdp.on("Network.responseReceived",lambda e:events.append(e) if e["response"]["url"] in targets else None)
    cdp.on("Network.responseReceivedExtraInfo",lambda e:extras.append((e["requestId"],e["statusCode"])))
    for visit in ("fresh","warm"):
        replies.clear();events.clear();extras.clear()
        res=page.goto(url,wait_until="load") if visit=="fresh" else page.reload(wait_until="load")
        assert res and res.status==200 and sha(res.body())==HASHES["index.html"],(width,label,visit)
        scope.wait_for()
        assert page.locator(".dialysis-status[data-ready=true]").get_attribute("data-total")=="2"
        pd=page.get_by_role("combobox",name="Also require in-center peritoneal dialysis")
        assert pd.is_visible() and pd.input_value()=="yes"
        assert "Both are Q3 2026 iQIES observations; no current availability is inferred." in scope.inner_text()
        assert table.locator("tbody tr td:nth-child(5)").all_inner_texts()==["Reported yes","Reported yes"]
        assert all(int(x.replace(",",""))>=20 for x in table.locator("tbody tr td:nth-child(3)").all_inner_texts())
        assets={"index.html":HASHES["index.html"]}
        for asset,address in addresses.items():
            exact_url=base+address
            seen=[r for r in replies if r.url==exact_url]
            diagnostic={"width":width,"entry":label,"visit":visit,"asset":asset,
                        "statuses":[r.status for r in seen],
                        "redirect_chain":[bool(r.request.redirected_from or r.request.redirected_to) for r in seen],
                        "cdp_wire_statuses":[status for e in events if e["response"]["url"]==exact_url
                                             for rid,status in extras if rid==e["requestId"]]}
            print("DIALYSIS_ASSET_OBSERVATION",json.dumps(diagnostic),flush=True)
            assert len(seen)==1,diagnostic
            evidence=verify_irf_asset(seen[0],exact_url,HASHES[asset],warm=visit=="warm",
                cold_validators=validators.get(asset),cdp=cdp,events=events,extras=extras)
            if visit=="fresh":validators[asset]=seen[0].all_headers()
            assets[asset]=evidence["sha256"]
            if evidence.get("wire_status")==304:verified.append({"asset":asset,**evidence})
        assert not errors,errors
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        if visit=="warm":
            page.screenshot(path=str(OUT/f"{width}-dialysis-combined-{label}-warm-full.png"),full_page=True,animations="disabled")
            page.locator(".dialysis-service-form").screenshot(path=str(OUT/f"{width}-dialysis-combined-{label}-warm-controls.png"),animations="disabled")
            table.evaluate("(t)=>{t.scrollLeft=t.scrollWidth}")
            table.screenshot(path=str(OUT/f"{width}-dialysis-combined-{label}-warm-results.png"),animations="disabled")
    return {"width":width,"route":"dialysis-combined-"+label,"url":url,"fresh_and_warm":True,
            "matched_records":2,"actual_loaded_assets":assets,"validated_304_assets":verified,"screenshot":f"{width}-dialysis-combined-{label}-warm-full.png"}

def county_reference_entry(ctx,base,width,query):
    page=ctx.new_page()
    responses=[];errors=[]
    page.on("response",lambda r:responses.append(r))
    page.on("pageerror",lambda e:errors.append(str(e)))
    entry=base+query+"#equipment-environment?topic=counties&state=NY&hazard=IFLD"
    box=page.locator(".county-planning-reference[data-qualified=true]")
    status=page.locator(".county-reference-status")
    label="utm" if query else "ordinary"
    for visit in ("cold","warm"):
        responses.clear()
        response=page.goto(entry,wait_until="load",timeout=30000) if visit=="cold" else page.reload(wait_until="load",timeout=30000)
        assert response and response.status==200 and sha(response.body())==HASHES["index.html"]
        box.wait_for(timeout=30000)
        expect(status).to_have_attribute("data-total","62")
        for asset,version in VERSIONS.items():
            seen=[r for r in responses if r.url==base+version]
            assert seen and sha(seen[-1].body())==HASHES[asset],asset
        seen=[r for r in responses if r.url==base+COUNTY_FILE+"?v="+COUNTY_HASH[:16]]
        assert seen and sha(seen[-1].body())==COUNTY_HASH
        assert box.locator("select[name=hazard]").input_value()=="IFLD"
        assert box.locator("select[name=state]").input_value()=="NY"
        assert page.locator(".county-reference-results tbody tr").count()==25
        assert page.get_by_text("not facility exposure",exact=False).is_visible()
        assert "no county is assigned to a provider" in box.inner_text()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    box.locator("input[name=county_q]").fill("36061")
    box.get_by_role("button",name="Apply county filters").click()
    expect(status).to_have_attribute("data-total","1")
    assert page.locator(".county-reference-results tbody tr").count()==1
    assert "FIPS 36061" in page.locator(".county-reference-results tbody th[scope=row]").inner_text()
    assert page.locator(".county-reference-results").evaluate("e=>e.scrollWidth<=e.clientWidth+1"), "county rating must not be clipped"
    assert page.locator(".county-reference-results tbody td").last.evaluate("e=>e.getBoundingClientRect().right<=e.closest(\".county-reference-results\").getBoundingClientRect().right+1")
    expected=next(r for r in COUNTY_PACK["counties"] if r[0]=="36061")
    idx=next(i for i,h in enumerate(COUNTY_PACK["hazards"]) if h[0]=="IFLD")
    rating_code=expected[4][idx]
    rating=COUNTY_PACK["rating_literals"][COUNTY_PACK["rating_alphabet"].index(rating_code)]
    assert page.locator(".county-reference-results tbody td").last.inner_text()==(rating if rating else "Not reported (null)" if rating is None else "Not reported (blank)")
    assert box.get_by_role("link",name="FEMA publisher layer").get_attribute("href")==COUNTY_PACK["source"]["url"]
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    box.screenshot(path=str(OUT/f"{width}-county-reference-{label}-filtered.png"),animations="disabled")
    page.go_back();expect(status).to_have_attribute("data-total","62")
    box.get_by_role("link",name="Next",exact=True).click()
    expect(status).to_contain_text("page 2")
    box.locator("select[name=rating]").select_option(rating_code)
    box.get_by_role("button",name="Apply county filters").click()
    count=sum(r[1]=="NY" and r[4][idx]==rating_code for r in COUNTY_PACK["counties"])
    expect(status).to_have_attribute("data-total",str(count))
    box.locator("input[name=county_q]").fill("no-such-county")
    box.get_by_role("button",name="Apply county filters").click()
    expect(status).to_have_attribute("data-total","0")
    assert page.get_by_text("No matching county records. Missing evidence is not low risk.").is_visible()
    box.get_by_role("link",name="Reset county filters").click()
    expect(status).to_have_attribute("data-total","3232")
    assert not errors,errors
    return {"width":width,"route":"county-reference","entry":label,"warm_reload":True,"payload_sha256":COUNTY_HASH,"screenshot":f"{width}-county-reference-{label}-filtered.png"}

def capture_profile_evidence_table(page,width,name):
    """Supplement the original full-page capture with visible evidence-table proof.
    
    Warm off-screen captures can omit painted rows despite a complete DOM.
    Keep the original screenshot, prove the table is complete, and capture the
    actual table and post-scroll full page without mutating production styles.
    """
    expected={"federal-lake-city":9,"irf-one-letter":8}[name]
    table=page.locator(".profile-evidence-table")
    expect(page.get_by_role("heading",name="Evidence availability for this record",exact=True)).to_have_count(1)
    expect(table).to_have_count(1)
    expect(table.locator("tbody tr")).to_have_count(expected)
    original_scroll=page.evaluate("()=>[window.scrollX,window.scrollY]")
    original_horizontal=table.evaluate("(e)=>e.scrollLeft")
    def state():
        rows=table.locator("tbody tr").count()
        text=table.inner_text()
        assert rows==expected and text.strip(),(width,name,"incomplete evidence table")
        return {"rows":rows,"text_sha256":sha(text.encode("utf-8"))}
    before=state()
    paths={}
    def snap(label,locator=None,full=False):
        dest=OUT/f"{width}-{name}-evidence-{label}.png"
        if locator is not None:locator.screenshot(path=str(dest),animations="disabled")
        else:page.screenshot(path=str(dest),animations="disabled",full_page=full)
        assert state()==before,(width,name,label,"evidence changed during capture")
        paths[label]={"file":dest.name,"sha256":sha(dest.read_bytes())}
    try:
        table.scroll_into_view_if_needed(timeout=8000)
        expect(table).to_be_visible()
        snap("table",locator=table)
        snap("viewport")
        page.evaluate("window.scrollTo(0,0)")
        snap("post-scroll-full",full=True)
    finally:
        table.evaluate("(e,x)=>e.scrollLeft=x",original_horizontal)
        page.evaluate("([x,y])=>window.scrollTo(x,y)",original_scroll)
    assert state()==before,(width,name,"evidence changed after restoring scroll")
    assert page.evaluate("()=>[window.scrollX,window.scrollY]")==original_scroll,(width,name,"scroll restoration")
    return {"width":width,"fixture":name,**before,"screenshots":paths}

def capture_viewport_state(page,selector):
    """Read geometry without modifying the page; retain only text digests."""
    panel=page.locator(selector)
    expect(panel).to_have_count(1)
    state=panel.evaluate("""(e)=>{
        const rect=n=>{const r=n.getBoundingClientRect();return [r.x,r.y,r.width,r.height]};
        const ancestors=[];
        for(let n=e;n;n=n.parentElement){
            const cs=getComputedStyle(n);
            ancestors.push({tag:n.tagName,id:n.id,rect:rect(n),
              scroll:[n.scrollLeft,n.scrollTop],client:[n.clientWidth,n.clientHeight],
              extent:[n.scrollWidth,n.scrollHeight],
              overflow:[cs.overflowX,cs.overflowY],position:cs.position});
        }
        const v=window.visualViewport, a=document.activeElement;
        return {window_scroll:[scrollX,scrollY],viewport:[innerWidth,innerHeight],
          visual_viewport:v?[v.offsetLeft,v.offsetTop,v.pageLeft,v.pageTop,v.width,v.height,v.scale]:null,
          document:[document.documentElement.scrollWidth,document.documentElement.scrollHeight],
          scroll_restoration:history.scrollRestoration,
          focus:a?{tag:a.tagName,id:a.id,rect:rect(a)}:null,
          panel_children:Array.from(e.children).map(n=>({tag:n.tagName,rect:rect(n)})),
          ancestors, text:e.innerText};
    }""")
    state["text_sha256"]=sha(state.pop("text").encode("utf-8"))
    return state

def run(base,local):
    results=[];profile_table_checks=[];viewport_diagnostics=[]
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        entries=[ordinary_entry(browser,base,q,1 if local else 36) for q in ("","?utm_source=chatgpt.com")]
        for width in (390,768,1024,1440):
            ctx=browser.new_context(viewport={"width":width,"height":900})
            page=ctx.new_page()
            errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            responses=[];page.on("response",lambda resp:responses.append(resp))
            for name,route,ready in ROUTES:
                responses.clear()
                page.goto(base+"#"+route,wait_until="load",timeout=30000)
                ready(page).wait_for(timeout=30000)
                if name=="hha-profile":
                    # Primary offerings can render before the historical ZIP panel.
                    # This exact fixture has qualified ZIP evidence; unavailable is a failure,
                    # not an acceptable capture. Do not change application timing or layout.
                    zip_panel=page.locator('[data-hha-national-zip="qualified"] .hha-national-zip[data-evidence="reported"]')
                    zip_panel.wait_for(timeout=6500)
                    expected_zip_count=json.loads((ROOT/HHA_ZIP_PATH).read_bytes())["records"][HHA_PROFILE["ccn"]]
                    expect(zip_panel.locator("dd")).to_have_text(f"{expected_zip_count:,}")
                assert not errors,(name,errors)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,name)
                page.evaluate("window.scrollTo(0,0)")
                if name=="dialysis-linked":
                    viewport_case={"width":width,"fixture":name,"before_original":capture_viewport_state(page,".dialysis-profile")}
                page.screenshot(path=str(OUT/f"{width}-{name}.png"),animations="disabled")
                if name=="dialysis-linked":
                    viewport_case["after_original"]=capture_viewport_state(page,".dialysis-profile")
                    viewport_case["original_sha256"]=sha((OUT/f"{width}-{name}.png").read_bytes())
                if name in NURSING_WATER_REPORTS:
                    _,_,href=NURSING_WATER_REPORTS[name]
                    card=page.locator(".nursing-water-report")
                    if href:
                        assert card.count()==1 and "Survey 2025-01-13 · CMS-2567 · F880 · page 25" in card.inner_text()
                        assert "does not establish current compliance, operation, or installed equipment." in card.inner_text()
                        report=card.get_by_role("link",name="Read the dated Medicare survey report",exact=True)
                        assert report.get_attribute("href")==href and report.get_attribute("referrerpolicy")=="no-referrer"
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                        card.screenshot(path=str(OUT/f"{width}-nursing-water-pa-card.png"),animations="disabled")
                    else:
                        assert card.count()==0,"A generic F880 tag cannot establish building-water evidence"
                if name=="nursing-care-compare":
                    card=page.locator(".nursing-care-compare")
                    link=card.get_by_role("link",name="Open this provider on Medicare.gov",exact=True)
                    assert link.get_attribute("href")==f"https://www.medicare.gov/care-compare/details/nursing-home/{PROVIDER['ccn']}/view-all/"
                    assert link.get_attribute("referrerpolicy")=="no-referrer"
                    assert "does not establish current compliance or verify a physical site" in card.inner_text()
                    projection="web/public-directory/nursing.json"
                    seen=[r for r in responses if r.url==base+projection]
                    assert seen and sha(seen[-1].body())==HASHES[projection],"Browser loaded wrong nursing projection"
                    card.screenshot(path=str(OUT/f"{width}-{name}-card.png"),animations="disabled")
                    page.screenshot(path=str(OUT/f"{width}-{name}-full.png"),full_page=True,animations="disabled")
                if name in FEDERAL_AGENCY_ROUTES:
                    _,_,label,href=FEDERAL_AGENCY_ROUTES[name]
                    card=page.locator(".federal-hospital-agency")
                    link=card.get_by_role("link",name=label,exact=True)
                    assert link.get_attribute("href")==href
                    assert link.get_attribute("referrerpolicy")=="no-referrer"
                    assert page.locator(".hospital-care-compare[data-evidence='unavailable']").count()==1
                    assert page.get_by_role("link",name="Open this hospital on Medicare.gov").count()==0
                    projection="web/public-directory/hospital.json"
                    seen=[r for r in responses if r.url==base+projection]
                    assert seen and sha(seen[-1].body())==HASHES[projection],"Browser loaded wrong hospital projection"
                    evidence=card.locator(".vha-op22-source")
                    if name=="federal-lake-city":
                        assert "not a standalone Lake City rate" in evidence.inner_text()
                        assert "footnote 24" in evidence.inner_text()
                        assert "1%" not in evidence.inner_text() and "14,125" not in evidence.inner_text()
                        assert evidence.get_by_role("link").get_attribute("href")==(
                            "https://data.cms.gov/provider-data/dataset/ptds-r8im?"
                            "conditions%5B0%5D%5Bproperty%5D=facility_id&conditions%5B0%5D%5Bvalue%5D=10015F"
                            "&conditions%5B0%5D%5Boperator%5D=%3D&conditions%5B1%5D%5Bproperty%5D=measure_id"
                            "&conditions%5B1%5D%5Bvalue%5D=OP-22&conditions%5B1%5D%5Boperator%5D=%3D"
                        )
                        evidence.screenshot(path=str(OUT/f"{width}-lake-city-op22.png"),animations="disabled")
                    else:
                        assert evidence.count()==0
                    card.screenshot(path=str(OUT/f"{width}-{name}-card.png"),animations="disabled")
                    page.screenshot(path=str(OUT/f"{width}-{name}-full.png"),full_page=True,animations="disabled")
                    if name=="federal-lake-city":
                        profile_table_checks.append(capture_profile_evidence_table(page,width,name))
                if name=="hospital-care-compare":
                    card=page.locator(".hospital-care-compare")
                    link=card.get_by_role("link",name="Open this hospital on Medicare.gov")
                    assert link.get_attribute("href")=="https://www.medicare.gov/care-compare/details/hospital/200021/view-all/"
                    assert link.get_attribute("referrerpolicy")=="no-referrer"
                    assert "not a campus inspection, current compliance finding, or physical-site verification" in card.inner_text()
                    projection="web/public-directory/hospital.json"
                    seen=[r for r in responses if r.url==base+projection]
                    assert seen and sha(seen[-1].body())==HASHES[projection],"Browser loaded wrong hospital projection"
                    card.screenshot(path=str(OUT/f"{width}-{name}-card.png"),animations="disabled")
                    page.screenshot(path=str(OUT/f"{width}-{name}-full.png"),full_page=True,animations="disabled")
                if name in IRF_FIXTURES:
                    ccn,state=IRF_FIXTURES[name]
                    card,_=irf_source_card(page,base,responses,ccn,state)
                    card.screenshot(path=str(OUT/f"{width}-{name}-card.png"),animations="disabled")
                    page.screenshot(path=str(OUT/f"{width}-{name}-full.png"),full_page=True,animations="disabled")
                    if name=="irf-one-letter":
                        profile_table_checks.append(capture_profile_evidence_table(page,width,name))
                if name=="ltch-quality-publisher":
                    link=page.locator(".ltch-quality-source a")
                    assert link.get_attribute("href")=="https://www.medicare.gov/care-compare/details/long-term-care/012006/view-all"
                    page.locator(".ltch-quality-source").screenshot(path=str(OUT/f"{width}-{name}-card.png"))
                if name in ("service-topic-asc","service-topic-dialysis"):
                    page.locator(".intelligence-table").screenshot(
                        path=str(OUT/f"{width}-{name}-table.png"),animations="disabled")
                if name=="overview":
                    assert page.locator(".home-discovery-form").count()==1
                    assert page.locator(".home-workflow").count()==4
                    assert page.locator("nav[aria-label='Primary navigation'] a").count()==23
                    assert page.locator(".home-coverage").evaluate("(e)=>!e.open")
                    page.locator(".home-discovery-form select[name=source]").select_option("hospital")
                    page.locator(".home-discovery-form select[name=state]").select_option("NY")
                    page.get_by_role("button",name="Find matching facilities").click()
                    page.locator('.advanced-status[data-complete="true"]').wait_for()
                    assert page.locator("select[name=source]").input_value()=="hospital"
                    assert page.locator("select[name=state]").input_value()=="NY"
                    page.go_back();page.locator(".home-discovery-form").wait_for()
                    page.locator(".home-coverage summary").click()
                    assert page.locator(".home-coverage").evaluate("(e)=>e.open")
                    page.locator(".home-coverage summary").click()
                    page.locator(".home-workflows").screenshot(path=str(OUT/f"{width}-home-workflows.png"))
                if name=="search":
                    q=PROVIDER["ccn"];state=PROVIDER["state"]
                    page.goto(base+"#search?"+urlencode({"field":"id","q":q,"state":state}))
                    page.locator('.unified-status[data-complete="true"]').wait_for()
                    wrap=page.locator(".unified-search-results").first
                    assert wrap.evaluate("(e)=>Array.from(e.querySelectorAll('th:nth-child(n+3),td:nth-child(n+3)')).every(c=>getComputedStyle(c).whiteSpace==='nowrap')")
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    page.screenshot(path=str(OUT/f"{width}-quick-search-refine.png"),animations="disabled")
                    wrap.screenshot(path=str(OUT/f"{width}-quick-search-results.png"))
                    if wrap.evaluate("(e)=>e.scrollWidth>e.clientWidth+1"):
                        wrap.evaluate("(e)=>{e.scrollLeft=e.scrollWidth}")
                        wrap.screenshot(path=str(OUT/f"{width}-quick-search-results-scrolled.png"))
                        wrap.evaluate("(e)=>{e.scrollLeft=0}")
                    page.get_by_role("link",name="Refine and export matching facilities").click()
                    page.locator('.advanced-status[data-complete="true"]').wait_for()
                    expected=sum(sum(r["state"]==state and r["ccn"].lower()==q.lower() for r in json.loads((ROOT/f"web/public-directory/{key}.json").read_text())["records"]) for key in MANIFEST["sources"] if not key.startswith("nursing-"))
                    assert int(page.locator(".advanced-status").get_attribute("data-total"))==expected
                    assert page.locator("select[name=field]").input_value()=="id"
                    assert page.locator("input[name=q]").input_value()==q
                    assert page.locator("select[name=state]").input_value()==state
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    page.screenshot(path=str(OUT/f"{width}-refined-quick-search.png"),animations="disabled")
                    page.go_back();page.get_by_role("link",name="Refine and export matching facilities").wait_for()
                if name=="financial-research":
                    assert page.locator("#app .intelligence-table").count()==5
                    seen=[r for r in responses if r.url==base+"web/public-intelligence.json"]
                    assert seen and sha(seen[-1].body())==HASHES["web/public-intelligence.json"]
                    ordinary_scope=page.locator(".hospital-property-cost-scope")
                    assert not ordinary_scope.get_by_role("link").first.is_visible()
                    page.locator("#app").screenshot(path=str(OUT/f"{width}-finance-full.png"))
                if name=="equipment":
                    page.get_by_role("heading",name="Hospital laboratory reference corroboration").wait_for()
                    assert page.locator("#app .intelligence-table").count()==6
                    page.get_by_role("region",name="CMS high-rise sprinkler requirements").screenshot(
                        path=str(OUT/f"{width}-sprinkler-policy-card.png"),animations="disabled")
                    page.locator("#app").screenshot(path=str(OUT/f"{width}-environment-full.png"))
                if name=="saved-portfolio":
                    assert "0 saved source records" in page.locator(".portfolio-count").inner_text()
                if name=="hospital-infrastructure":
                    assert page.locator("#app .intelligence-table").count()==4
                    seen=[r for r in responses if r.url==base+"web/public-intelligence.json"]
                    assert seen and sha(seen[-1].body())==HASHES["web/public-intelligence.json"],"Stale hospital aggregate evidence"
                    page.locator("#app").screenshot(path=str(OUT/f"{width}-hospital-infrastructure-full.png"))
                    handoff=page.get_by_role("link",name="Historical hospital property-cost scope")
                    assert handoff.get_attribute("href")=="#financial-research?topic=hospital-property"
                    handoff.click()
                    property_scope=page.locator(".hospital-property-cost-scope[open]")
                    expect(property_scope.locator("summary")).to_be_focused()
                    for text in ("columns 1–3","Column 7","only on sample test data","not treated as zero","No archived amounts are shown"):
                        assert text in property_scope.inner_text(),text
                    assert [a.get_attribute("href") for a in property_scope.get_by_role("link").all()]==[
                        "https://www.cms.gov/files/document/r23p240i.pdf#page=141",
                        "https://www.cms.gov/files/document/r23p240i.pdf#page=146",
                        "https://www.cms.gov/files/document/r23p240i.pdf#page=493",
                        "https://github.com/JeremyHennessy/FacilitySignal/pull/202",
                    ]
                    assert page.locator("#app .intelligence-table").count()==5
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    property_scope.screenshot(path=str(OUT/f"{width}-hospital-property-cost-scope.png"),animations="disabled")
                    page.go_back()
                    expect(page.get_by_role("heading",name="Hospital infrastructure research",exact=True)).to_be_visible()
                if name=="nursing-portfolios":
                    assert page.locator("#app .intelligence-table").count()==3
                    assert "Publisher-defined affiliations are not legal ownership" in page.locator("#app").inner_text()
                    loc=page.locator(".chain-explorer[data-ready=true]");loc.wait_for()
                    assert loc.locator(".chain-status").get_attribute("data-total")=="612"
                    got=[r for r in responses if r.url==base+"web/nursing-chain-evidence.json?v="+HASHES["web/nursing-chain-evidence.json"][:16]]
                    assert got and sha(got[-1].body())==HASHES["web/nursing-chain-evidence.json"],"Stale chain pack"
                    if width<=720:
                        assert loc.locator(".chain-scroll-hint").is_visible()
                        assert loc.locator(".chain-groups").evaluate("(e)=>{const frame=e.getBoundingClientRect(),row=e.querySelector(\"tbody tr\"),a=row.cells[0].getBoundingClientRect(),b=row.cells[1].getBoundingClientRect();return a.left>=frame.left-2&&b.right<=frame.right+2&&b.width>=95}")
                    loc.screenshot(path=str(OUT/f"{width}-chain-directory.png"))
                    scope=loc.locator(".chain-performance-handoff")
                    summary=scope.get_by_text("Compare CMS publication counts",exact=True)
                    assert not scope.get_by_role("link",name="Official CMS chain performance").is_visible()
                    summary.click()
                    for evidence in ("14,686","14,697","612 named chains","10,227","10,231","Four chain counts differ by one"):
                        assert evidence in scope.inner_text()
                    assert "Equal counts do not prove the same facilities" in scope.inner_text()
                    assert scope.get_by_role("link",name="Official CMS chain performance").get_attribute("href")=="https://data.cms.gov/quality-of-care/nursing-home-chain-performance-measures"
                    assert scope.get_by_role("link",name="Audited CMS performance file (CSV)").get_attribute("href")=="https://data.cms.gov/sites/default/files/2026-10/e5f64b7f-5d6e-4aac-83b4-1f810602bd97/Chain_Performance_20261111.csv"
                    assert "/blob/fdf82198fa0ae57427ad2707790a8bb109b42ffe/" in scope.get_by_role("link",name="Publication-count audit").get_attribute("href")
                    scope.screenshot(path=str(OUT/f"{width}-chain-performance-national.png"))
                    summary.click()
                    loc.locator(".chain-groups tbody tr a").first.click()
                    detail=page.locator(".chain-explorer[data-ready=true]");detail.locator(".chain-members").wait_for()
                    assert int(detail.locator(".chain-status").get_attribute("data-total"))>0
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    if width<=720:
                        assert detail.locator(".chain-scroll-hint").is_visible()
                        assert detail.locator(".chain-members").evaluate("(e)=>{const frame=e.getBoundingClientRect(),row=e.querySelector(\"tbody tr\"),a=row.cells[0].getBoundingClientRect(),b=row.cells[1].getBoundingClientRect();return a.left>=frame.left-2&&b.right<=frame.right+2&&b.width>=95}")
                    detail.screenshot(path=str(OUT/f"{width}-chain-members.png"))
                    detail.locator(".chain-members tbody tr a").first.click()
                    page.locator(".nursing-chain-profile[data-evidence=assigned]").wait_for()
                    page.locator(".nursing-chain-profile").screenshot(path=str(OUT/f"{width}-chain-profile.png"))
                    page.get_by_role("link",name="Back to results").click()
                    page.locator(".chain-explorer[data-ready=true] .chain-members").wait_for()
                    page.goto(base+"#nursing-portfolios")
                    page.locator(".chain-explorer[data-ready=true] .chain-groups").wait_for()
                    page.get_by_role("heading",name="Nursing cross-source group corroboration").wait_for()
                    seen=[r for r in responses if r.url==base+"web/public-intelligence.json"]
                    assert seen and sha(seen[-1].body())==HASHES["web/public-intelligence.json"],"Stale nursing aggregate evidence"
                    page.locator("#app").screenshot(path=str(OUT/f"{width}-nursing-portfolio-full.png"))
                    page.goto(base+"#nursing-portfolios?chain=279&chain_state=TX")
                    assert page.locator(".chain-explorer[data-ready=true] .chain-status").get_attribute("data-total")=="7"
                    scope=page.locator(".chain-explorer[data-ready=true] .chain-performance-handoff")
                    scope.get_by_text("Compare CMS publication counts",exact=True).click()
                    assert "CMS chain ID 279: 22 national member records in FacilitySignal; 23 facilities reported" in scope.inner_text()
                    assert "do not change when you filter" in scope.inner_text()
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    scope.screenshot(path=str(OUT/f"{width}-chain-performance-filtered.png"))
                if name=="hha-services":
                    assert page.locator(".hha-status").get_attribute("data-total")=="10208"
                    received=[r for r in responses if r.url==base+"web/hha-service-evidence.json?v="+HASHES["web/hha-service-evidence.json"][:16]]
                    assert received and sha(received[-1].body())==HASHES["web/hha-service-evidence.json"],"Stale home health evidence"
                    page.locator(".hha-service-form").screenshot(path=str(OUT/f"{width}-hha-filters.png"))
                    page.locator(".hha-results").screenshot(path=str(OUT/f"{width}-hha-results.png"))
                if name=="hha-profile":
                    assert page.locator('.hha-profile [data-field="Nursing Care"] dd').inner_text()=="Unknown (source dash)"
                    page.locator(".hha-profile").screenshot(path=str(OUT/f"{width}-hha-profile-evidence.png"))
                if name in HHA_MEDICARE_FIXTURES:
                    card=page.locator(".hha-care-compare[data-evidence='source-link']")
                    link=card.get_by_role("link",name="Medicare.gov quality details",exact=True)
                    _,_,href=HHA_MEDICARE_FIXTURES[name]
                    assert link.get_attribute("href")==href and link.get_attribute("referrerpolicy")=="no-referrer"
                    assert "does not verify current services, compliance, service area, or individual care locations." in card.inner_text()
                    projection="web/public-directory/home-health.json"
                    seen=[r for r in responses if r.url==base+projection]
                    assert seen and sha(seen[-1].body())==HASHES[projection],"Browser loaded wrong HHA projection"
                    page.reload(wait_until="load",timeout=30000)
                    card.wait_for(timeout=30000)
                    assert link.get_attribute("href")==href
                    card.screenshot(path=str(OUT/f"{width}-{name}-card.png"),animations="disabled")
                    page.screenshot(path=str(OUT/f"{width}-{name}-full.png"),full_page=True,animations="disabled")
                if name=="dialysis-services":
                    assert page.locator(".dialysis-status").get_attribute("data-total")=="2043"
                    received=[r for r in responses if r.url==base+"web/dialysis-service-evidence.json?v="+HASHES["web/dialysis-service-evidence.json"][:16]]
                    assert received and sha(received[-1].body())==HASHES["web/dialysis-service-evidence.json"],"Stale or unavailable service projection"
                    page.locator(".dialysis-service-form").screenshot(path=str(OUT/f"{width}-dialysis-filters.png"))
                    page.locator(".dialysis-results").screenshot(path=str(OUT/f"{width}-dialysis-results.png"))
                if name in ("dialysis-linked","dialysis-unlinked"):
                    if name=="dialysis-linked":
                        viewport_case["before_direct"]=capture_viewport_state(page,".dialysis-profile")
                    page.locator(".dialysis-profile").screenshot(path=str(OUT/f"{width}-{name}-evidence.png"))
                    if name=="dialysis-linked":
                        viewport_case["after_direct"]=capture_viewport_state(page,".dialysis-profile")
                        viewport_case["direct_sha256"]=sha((OUT/f"{width}-{name}-evidence.png").read_bytes())
                        viewport_diagnostics.append(viewport_case)
                if name=="ltch-capacity":
                    assert page.locator(".metrics .metric strong").all_inner_texts()==["311","21,765","305","6"]
                    seen=[r for r in responses if r.url==base+"web/public-directory/long-term-hospital.json?v="+LTCH_META["projection_sha256"][:16]]
                    assert seen and sha(seen[-1].body())==HASHES["web/public-directory/long-term-hospital.json"],"Browser loaded wrong LTCH projection"
                    page.locator(".metrics").screenshot(path=str(OUT/f"{width}-ltch-metrics.png"))
                    page.locator(".ltch-capacity-table").screenshot(path=str(OUT/f"{width}-ltch-results.png"))
                    if width<=768: assert page.locator(".ltch-capacity-table").evaluate("(e)=>{e.scrollLeft=100;const moved=e.scrollLeft>0;e.scrollLeft=0;return moved}")
                if name=="ltch-profile":
                    assert page.get_by_text("Total beds",exact=True).count()==1
                    assert page.get_by_text(f'{int(LTCH["capacity"]):,}',exact=True).count()>=1
                if name in ("services","data","compliance"):
                    seen=[r for r in responses if r.url==base+"web/public-intelligence.json"]
                    assert seen and sha(seen[-1].body())==HASHES["web/public-intelligence.json"],"Browser loaded wrong aggregate evidence"
                    groups=("ASC service provision arrangements","Home health reported services","Hospital enrollment subgroup classifications","Hospital service provision — matched research subset","Hospital infrastructure and affiliation count coverage") if name=="services" else ("Nursing inspection and dispute flags",) if name=="compliance" else ("CLIA certificate code distribution","Hospital-to-laboratory reference evidence","National field audit coverage","Reported nursing-home chain membership","Nursing cross-source group corroboration","Reported PECOS organizational relationship classes","Organization classification agreement and conflicts","Reported ownership-change types","Hospital registry and directory comparison","CLIA historical termination-code scopes","CLIA certificates by reported status scope","CLIA reported facility-type classifications","CLIA accreditation declarations and confirmations","CLIA certificate date diagnostics","CLIA identifier and affiliation-reference diagnostics")
                    for n,g in enumerate(groups):page.locator(f'[aria-label^="{g}"]').screenshot(path=str(OUT/f"{width}-{name}-group-{n}.png"))
                    if name=="data" and OP22_HASH is None:
                        assert local and not (ROOT/".git").exists(),"Only a sealed historical bundle may omit the OP-22 sidecar"
                        assert page.get_by_role("heading",name="VA emergency department reporting coverage (OP-22)",exact=True).count()==0
                    if name=="data" and OP22_HASH is not None:
                        source_url=base+OP22_FILE+"?v="+OP22_HASH[:16]
                        seen_op22=[r for r in responses if r.url==source_url]
                        assert seen_op22 and sha(seen_op22[-1].body())==OP22_HASH,"Browser loaded wrong VHA OP-22 sidecar"
                        label="VA emergency department reporting coverage (OP-22)"
                        heading=page.get_by_role("heading",name=label,exact=True)
                        note=heading.locator("xpath=following-sibling::p[1]").inner_text()
                        assert "Jan. 1 to Dec. 31, 2024" in note and "administrative parent" in note
                        assert "counts records, not patients or rates" in note and "Not available is not zero" in note
                        group=page.get_by_role("region",name=label+"; scroll horizontally if needed")
                        assert group.locator("tbody tr td:last-child").all_inner_texts()==["132","132","128","4","4","1"]
                        assert group.evaluate("(e)=>e.scrollWidth<=e.clientWidth+1")
                        links=group.locator("xpath=following-sibling::div[1]")
                        assert links.get_by_role("link",name="Official documentation / evidence").get_attribute("href")==(
                            "https://data.cms.gov/provider-data/dataset/ptds-r8im?"
                            "conditions%5B0%5D%5Bproperty%5D=measure_id&conditions%5B0%5D%5Bvalue%5D=OP-22&conditions%5B0%5D%5Boperator%5D=%3D"
                        )
                        group.screenshot(path=str(OUT/f"{width}-vha-op22-table.png"),animations="disabled")
                        page.evaluate("window.scrollTo(0,0)")
                        page.screenshot(path=str(OUT/f"{width}-vha-op22-workspace.png"),animations="disabled")
                    if name=="services":
                        for key,label,rows in (("asc","ASC surgical specialty evidence",8),("dialysis","Dialysis commencement and continuation evidence",3)):
                            t=page.get_by_role("region",name=label+"; scroll horizontally if needed")
                            assert t.get_attribute("tabindex")=="0"
                            assert t.locator('tbody th[scope="row"]').count()==rows
                            assert t.get_by_role("columnheader",name="Not available",exact=True).count()==1
                            layout=t.evaluate("""(e)=>{
                                const f=e.getBoundingClientRect(),cells=[];
                                for(const c of e.querySelectorAll('th,td')){
                                    const r=new Range();r.selectNodeContents(c);
                                    const b=r.getBoundingClientRect(),x=c.getBoundingClientRect();
                                    if(x.left<f.left-1||x.right>f.right+1||b.left<x.left-1||b.right>x.right+1)
                                        cells.push({text:c.innerText,cell:[x.left,x.right],content:[b.left,b.right],font:getComputedStyle(c).font,whiteSpace:getComputedStyle(c).whiteSpace});
                                }
                                return {viewport:innerWidth,documentWidth:document.documentElement.clientWidth,clientWidth:e.clientWidth,scrollWidth:e.scrollWidth,scrollLeft:e.scrollLeft,table:[f.left,f.right],cells};
                            }""")
                            if layout["scrollWidth"]>layout["clientWidth"]+1 or layout["cells"]:
                                t.screenshot(path=str(OUT/f"{width}-service-{key}-overflow.png"))
                                raise AssertionError(f"Responsive service table clips a label or a count: {key} {json.dumps(layout,sort_keys=True)}")
                            t.focus();assert t.evaluate("(e)=>document.activeElement===e")
                            t.press("Tab")
                            assert page.evaluate("document.activeElement.textContent.startsWith('Qualification run ')")
                            t.screenshot(path=str(OUT/f"{width}-service-{key}.png"))
                if name=="profile-summary":
                    page.locator(".dossier-evidence[data-ready=true]").wait_for()
                    assert page.get_by_role("columnheader",name="Historical citation rows").count()==1
                    page.screenshot(path=str(OUT/f"{width}-integrated-nursing-dossier.png"),full_page=True)
                    page.get_by_role("link",name="Location & peers",exact=True).click()
                    location=page.locator(".profile-location[data-ready=true]");location.wait_for()
                    assert location.get_attribute("data-complete")=="true"
                    assert location.locator(".location-match-count").count()==1
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    page.screenshot(path=str(OUT/f"{width}-profile-location.png"),full_page=True)
                    page.go_back();page.locator(".dossier-evidence[data-ready=true]").wait_for()
                    page.locator(".profile-research-actions").screenshot(path=str(OUT/f"{width}-profile-actions.png"))
                    assert page.get_by_role("link",name="All provider records in reported city").count()==1
                    page.get_by_role("button",name="Save to research portfolio").click()
                    page.get_by_role("link",name="Open saved portfolio").click()
                    page.locator(".portfolio-count").wait_for()
                    assert "1 saved source records" in page.locator(".portfolio-count").inner_text()
                    page.reload();page.locator(".portfolio-count").wait_for()
                    assert "1 saved source records" in page.locator(".portfolio-count").inner_text()
                    viewport_case={"width":width,"fixture":"saved-portfolio-populated",
                        "before_original":capture_viewport_state(page,"#app")}
                    page.screenshot(path=str(OUT/f"{width}-saved-portfolio-populated.png"))
                    viewport_case["after_original"]=capture_viewport_state(page,"#app")
                    viewport_case["original_sha256"]=sha((OUT/f"{width}-saved-portfolio-populated.png").read_bytes())
                    original_scroll=viewport_case["after_original"]["window_scroll"]
                    try:
                        page.evaluate("()=>window.scrollTo({left:0,top:0,behavior:'instant'})")
                        viewport_case["before_top"]=capture_viewport_state(page,"#app")
                        page.screenshot(path=str(OUT/f"{width}-saved-portfolio-populated-top-diagnostic.png"))
                        viewport_case["after_top"]=capture_viewport_state(page,"#app")
                        viewport_case["top_sha256"]=sha((OUT/f"{width}-saved-portfolio-populated-top-diagnostic.png").read_bytes())
                    finally:
                        page.evaluate("([x,y])=>window.scrollTo({left:x,top:y,behavior:'instant'})",original_scroll)
                    viewport_case["restored"]=capture_viewport_state(page,"#app")
                    assert viewport_case["restored"]["window_scroll"]==original_scroll,(width,"portfolio diagnostic scroll restoration")
                    assert "1 saved source records" in page.locator(".portfolio-count").inner_text()
                    viewport_diagnostics.append(viewport_case)
                    second=DIALYSIS_ROWS[0]
                    page.goto(base+"#detail?"+urlencode({"source":"dialysis","id":second["ccn"],"state":second["state"]}))
                    page.get_by_role("button",name="Save to research portfolio").click()
                    page.get_by_role("link",name="Open saved portfolio").click()
                    page.locator(".portfolio-count").wait_for()
                    assert "2 saved source records" in page.locator(".portfolio-count").inner_text()
                    with page.expect_download() as dl:
                        page.get_by_role("button",name="Export filtered portfolio CSV").click()
                    with dl.value.path().open(encoding="utf-8",newline="") as f:
                        saved=list(csv.DictReader(f))
                    assert len(saved)==2 and all(r["saved_source_release"] and r["source_identifier"] for r in saved)
                    wrap=page.locator(".portfolio-results")
                    assert wrap.evaluate("(e)=>Array.from(e.querySelectorAll('td button')).every(b=>getComputedStyle(b).whiteSpace==='nowrap'&&b.scrollWidth<=b.clientWidth+1)")
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    if wrap.evaluate("(e)=>e.scrollWidth>e.clientWidth+1"):
                        assert page.locator(".portfolio-scroll-hint").is_visible()
                        assert wrap.evaluate("(e)=>{e.scrollLeft=e.scrollWidth;const t=e.querySelector('tbody tr td:last-child');return e.scrollLeft>0&&t.getBoundingClientRect().right<=e.getBoundingClientRect().right+2}")
                        page.screenshot(path=str(OUT/f"{width}-portfolio-export-scrolled.png"),full_page=True)
                        wrap.evaluate("(e)=>{e.scrollLeft=0}")
                    page.screenshot(path=str(OUT/f"{width}-portfolio-export.png"),full_page=True)
                    page.get_by_role("link",name="Investigate portfolio evidence").click()
                    expect(page.locator(".portfolio-evidence-status")).to_contain_text("2 of 2 exact published source records resolved")
                    assert page.locator(".portfolio-evidence-records tbody tr").count()==2
                    assert page.locator(".portfolio-evidence-summary tbody tr").count()==2
                    assert page.locator(".portfolio-evidence-citations tbody tr").count()==2
                    with page.expect_download() as report_download:
                        page.get_by_role("button",name="Export portfolio evidence CSV").click()
                    with report_download.value.path().open(encoding="utf-8",newline="") as f:
                        portfolio_report=list(csv.DictReader(f))
                    assert {(r["Source"],r["CCN"]) for r in portfolio_report}=={("nursing",PROVIDER["ccn"]),("dialysis",second["ccn"])}
                    assert all(r["Provider lookup"]=="Exact match" for r in portfolio_report)
                    assert all(r["Current source release"] for r in portfolio_report)
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    page.screenshot(path=str(OUT/f"{width}-portfolio-evidence-live.png"),full_page=True,animations="disabled")
                    record_wrap=page.locator(".portfolio-evidence-records")
                    record_wrap.evaluate("e=>{e.scrollLeft=e.scrollWidth}")
                    record_wrap.screenshot(path=str(OUT/f"{width}-portfolio-evidence-live-right.png"))
                    page.reload()
                    expect(page.locator(".portfolio-evidence-status")).to_contain_text("2 of 2 exact published source records resolved")
                    page.get_by_role("link",name="Back to saved portfolio").click()
                    page.locator(".portfolio-count").wait_for()
                    assert "2 saved source records" in page.locator(".portfolio-count").inner_text()
                    page.locator(".portfolio-provider-cell input").nth(0).check()
                    page.locator(".portfolio-provider-cell input").nth(1).check()
                    page.get_by_role("button",name="Compare selected (2 / 4)").click()
                    page.locator(".comparison-table").wait_for()
                    assert "2 exact published records resolved" in page.locator(".comparison-status").inner_text()
                    with page.expect_download() as dl:
                        page.get_by_role("button",name="Export comparison CSV").click()
                    with dl.value.path().open(encoding="utf-8",newline="") as f:
                        exported=list(csv.reader(f))
                    report={r[0]:r[1:] for r in exported[1:]}
                    assert len(exported[0])==3 and all(len(r)==3 for r in exported)
                    assert report["Source identifier"]==page.locator(".comparison-table tbody tr").filter(has_text="Source identifier").locator("td").all_inner_texts()[1:]
                    assert all("does not establish compliance" in v for v in report["Evidence limitations"])
                    compare_rows={cells[0]:cells[1:] for cells in [tr.locator("td").all_inner_texts() for tr in page.locator(".comparison-table tbody tr").all()]}
                    assert report["Source identifier"][0]==PROVIDER["ccn"]
                    chain=json.loads((ROOT/"web/nursing-chain-evidence.json").read_text())
                    member=next(m for m in chain["members"] if m[:2]==[PROVIDER["ccn"],PROVIDER["state"]])
                    group=next(g for g in chain["groups"] if g[0]==member[2]) if member[2] is not None else None
                    affiliation=(group[1]+" · CMS chain ID "+group[0]) if group else "No CMS group ID reported"
                    chain_row="CMS reported nursing chain affiliation"
                    chain_release="Nursing chain evidence release"
                    assert compare_rows[chain_row]==report[chain_row]==[affiliation,"Not applicable to this source"]
                    assert compare_rows[chain_release]==report[chain_release]==[chain["release"],"Not applicable to this source"]
                    assert all("not legal ownership" in v and "does not establish independence" in v for v in report["Evidence limitations"])
                    assert page.get_by_role("link",name="Research CMS nursing chain groups").get_attribute("href")=="#nursing-portfolios"
                    chosen_sources=["nursing","dialysis"]
                    for field,label in INSTITUTIONAL_LABELS.items():
                        applicable=[field in INSTITUTIONAL_PACK[s]["fields"] for s in chosen_sources]
                        if not any(applicable):continue
                        values=[]
                        for i,s in enumerate(chosen_sources):
                            if not applicable[i]:values.append("Not applicable to this source");continue
                            p=INSTITUTIONAL_PACK[s];key=(report["Source identifier"][i],report["Reported state"][i])
                            row=next(r for r in p["records"] if tuple(r[:2])==key)
                            values.append("Reported yes" if row[2+p["fields"].index(field)]=="reported_yes" else "Reported no")
                        assert compare_rows[label+" (reported)"]==report[label+" (reported)"]==values
                    assert report["Institutional evidence release"]==[INSTITUTIONAL_PACK[s]["release"] for s in chosen_sources]
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    page.screenshot(path=str(OUT/f"{width}-facility-comparison.png"),full_page=True)
                    wrap=page.locator(".comparison-table")
                    wrap.locator("tbody tr").filter(has_text="Institutional evidence release").scroll_into_view_if_needed()
                    page.screenshot(path=str(OUT/f"{width}-comparison-institutional-rows.png"),animations="disabled")
                    wrap.locator("tbody tr").filter(has_text=chain_row).scroll_into_view_if_needed()
                    page.screenshot(path=str(OUT/f"{width}-comparison-chain-rows.png"),animations="disabled")
                    if wrap.evaluate("(e)=>e.scrollWidth>e.clientWidth+1"):
                        assert page.locator(".comparison-scroll-hint").is_visible()
                        assert wrap.evaluate("(e)=>{e.scrollLeft=e.scrollWidth;const frame=e.getBoundingClientRect();return e.scrollLeft>0&&Array.from(e.querySelectorAll(\"tr\")).every(tr=>{const cells=tr.cells,first=cells[0].getBoundingClientRect(),last=cells[cells.length-1].getBoundingClientRect();return last.left>=first.right-2&&last.right<=frame.right+2&&last.width>=100})}"),"Final provider column is obscured by sticky evidence labels"
                        assert wrap.locator("td").first.evaluate("(e)=>getComputedStyle(e).position==='sticky'")
                        page.screenshot(path=str(OUT/f"{width}-facility-comparison-scrolled.png"),full_page=True)
                    page.get_by_role("link",name="Back to saved portfolio").click()
                    page.locator(".portfolio-count").wait_for()
                    for _ in range(2):page.get_by_role("button",name="Remove",exact=True).first.click()
                    assert "0 saved source records" in page.locator(".portfolio-count").inner_text()
                if name=="procurement":
                    assert page.locator(".procurement-pilot .metric strong").all_inner_texts()==["100","100"]
                    page.locator(".procurement-pilot").screenshot(path=str(OUT/f"{width}-procurement-pilot.png"))
                if name=="hospice-zip-search":
                    assert page.locator("input[name=min_hospice_zip_count]").input_value()=="96"
                    assert page.get_by_text("Unmatched agencies are excluded as unknown, not zero.",exact=False).is_visible()
                    assert page.get_by_role("link",name="Open historical hospice service evidence",exact=False).count()==16
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    page.locator(".advanced-hospice-zip-filter").screenshot(path=str(OUT/f"{width}-hospice-zip-filter.png"))
                    page.locator(".advanced-results").screenshot(path=str(OUT/f"{width}-hospice-zip-results.png"))
                if name=="advanced":
                    page.locator(".advanced-form").screenshot(path=str(OUT/f"{width}-advanced-filters.png"))
                    page.locator(".advanced-results").screenshot(path=str(OUT/f"{width}-advanced-results.png"))
                if name=="market":
                    assert page.locator(".market-region").count()==56
                    actual={x.get_attribute("data-state"):int(x.get_attribute("data-count")) for x in page.locator(".market-region").all()}
                    assert actual=={s:HOSPITAL[s] for s in MANIFEST["jurisdictions"]}
                    page.locator(".market-map-frame").screenshot(path=str(OUT/f"{width}-market-map.png"))
                    page.locator(".market-selection").screenshot(path=str(OUT/f"{width}-market-selection.png"))
                    page.get_by_role("link",name="Search this market with advanced filters").click()
                    page.locator('.advanced-status[data-complete="true"]').wait_for()
                    assert page.locator("select[name=source]").input_value()=="hospital"
                    assert page.locator("select[name=state]").input_value()=="NY"
                    assert int(page.locator(".advanced-status").get_attribute("data-total"))==HOSPITAL["NY"]
                    page.wait_for_function("window.scrollY<=1")
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    page.screenshot(path=str(OUT/f"{width}-market-advanced-handoff.png"),animations="disabled")
                    page.go_back();page.locator(".market-region[data-state=NY][aria-current=true]").wait_for()
                result={"width":width,"route":name,"screenshot":f"{width}-{name}.png"}
                if name=="data":
                    result["vha_op22_browser_payload_sha256"]=OP22_HASH
                results.append(result)
            ctx.close()
            for query in ("","?utm_source=chatgpt.com"):
                benchmark_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(water_benchmark_entry(benchmark_ctx,base,width,query))
                finally:benchmark_ctx.close()
                county_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(county_reference_entry(county_ctx,base,width,query))
                finally:county_ctx.close()
                mctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(minnesota_industry_entry(mctx,base,width,query))
                finally:mctx.close()
                irf_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(irf_ordinary_entry(irf_ctx,base,width,query))
                finally:irf_ctx.close()
                fire_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(fire_ordinary_entry(fire_ctx,base,width,query))
                finally:fire_ctx.close()
                hospice_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(hospice_zip_entry(hospice_ctx,base,width,query))
                finally:hospice_ctx.close()
                hha_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(hha_zip_service_entry(hha_ctx,base,width,query))
                finally:hha_ctx.close()
                water_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(water_pathway_entry(water_ctx,base,width,query))
                finally:water_ctx.close()
                sprinkler_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(sprinkler_policy_entry(sprinkler_ctx,base,width,query))
                finally:sprinkler_ctx.close()
                dialysis_ctx=browser.new_context(viewport={"width":width,"height":900})
                try:results.append(dialysis_combined_entry(dialysis_ctx,base,width,query))
                finally:dialysis_ctx.close()
        browser.close()
    assert len(profile_table_checks)==8,"eight exact profile/width supplemental table checks required"
    assert {(x["width"],x["fixture"]) for x in viewport_diagnostics}=={(w,n) for w in (390,768,1024,1440) for n in ("dialysis-linked","saved-portfolio-populated")} and len(viewport_diagnostics)==8
    report={"scope":"local candidate" if local else "ordinary public URL","revision":os.environ.get("GITHUB_SHA","local"),"entry_checks":entries,"screens":results,"profile_table_checks":profile_table_checks,"viewport_diagnostics":viewport_diagnostics,"visual_review_required":True}
    (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    print("PAGES_VISUAL_CAPTURE_PASS",json.dumps({"scope":report["scope"],"screens":len(results),"entry_checks":entries}),flush=True)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--local",action="store_true")
    a=p.parse_args()
    if not a.local:run(PUBLIC_URL,False);return
    server=subprocess.Popen(["python","-m","http.server","8098","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    base="http://127.0.0.1:8098/"
    try:
        for i in range(100):
            try:
                with urlopen(base,timeout=2):break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("local HTTP unavailable")
        run(base,True)
    finally:server.terminate();server.wait(timeout=5)
if __name__=="__main__":main()
