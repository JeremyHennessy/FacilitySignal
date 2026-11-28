"""Verify public aggregate research routes and prior directory behavior in Chromium."""
import json,os,subprocess,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import Error as PlaywrightError, sync_playwright
from pages_navigation import open_workspace

ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:8095/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"intelligence-evidence"
OUT.mkdir(exist_ok=True)
evidence=json.loads((ROOT/"web/public-intelligence.json").read_text())
op22=json.loads((ROOT/"web/vha-op22-coverage.json").read_text())["group"]
op22_title=op22["title"]
archived_group_count=next(len(s["groups"]) for s in evidence["sections"] if s["id"]=="data-evidence")
server=subprocess.Popen(["python","-m","http.server","8095","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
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
            page.goto(URL)
            page.get_by_text("48,004",exact=True).wait_for()
            for section in evidence["sections"]:
                start=time.perf_counter()
                open_workspace(page,section["id"])
                page.get_by_role("heading",name=section["title"],exact=True).wait_for()
                page.locator("tbody tr").first.wait_for()
                tables=page.locator("#app .table-wrap")
                groups=[op22,*section["groups"]] if section["id"]=="data-evidence" else section["groups"]
                assert tables.count()==len(groups)
                policy=page.locator(".sprinkler-policy-reference")
                if section["id"]=="equipment-environment":
                    assert policy.get_by_role("heading",name="CMS high-rise sprinkler requirements",exact=True).count()==1
                    assert "July 5, 2028" in policy.inner_text() and "August 13, 2013" in policy.inner_text()
                    assert "§ 19.4.2.1" in policy.inner_text() and "§§ 18.4.2 and 11.8" in policy.inner_text()
                    assert "does not create a new requirement" in policy.inner_text()
                    assert "cannot establish a building’s occupancy class, high-rise status, sprinkler coverage or compliance" in policy.inner_text()
                    assert policy.get_by_role("heading",name="Survey tags on CMS Form 2786R").count()==1
                    assert policy.locator(".sprinkler-survey-tags li").all_inner_texts()==[
                        "K421: High-rise requirements, with distinct existing and new occupancy paths",
                        "K351: Sprinkler installation",
                        "K353: Sprinkler and standpipe inspection, testing and maintenance",
                        "K354: Actions when the sprinkler system is impaired or out of service",
                    ]
                    assert policy.get_by_role("link").count()==3
                    assert all(x.get_attribute("target")=="_blank" and set(x.get_attribute("rel").split())=={"noopener","noreferrer"}
                               for x in policy.get_by_role("link").all())
                    policy.screenshot(path=str(OUT/f"{width}-cms-sprinkler-policy.png"),animations="disabled")
                else:
                    assert policy.count()==0
                for i,g in enumerate(groups):
                    actual=[r.locator("th,td").all_inner_texts() for r in tables.nth(i).locator("tbody tr").all()]
                    expected=[["—" if v is None else f"{v:,}" if type(v) is int else v for v in row] for row in g["rows"]]
                    assert actual==expected,(section["id"],i,actual,expected)
                    table=tables.nth(i)
                    assert table.evaluate("(e)=>e.classList.contains('intelligence-table')&&e.tabIndex===0")
                    responsive=g["id"] in ("iqies-additional-asc","iqies-additional-esrd")
                    assert table.evaluate("(e)=>[...e.querySelectorAll('tbody td:not(:first-child)')].every(c=>getComputedStyle(c).whiteSpace==='nowrap')")
                    if responsive:
                        assert table.get_by_role("rowheader").count()==len(g["rows"])
                        assert table.evaluate("(e)=>e.scrollWidth<=e.clientWidth+1")
                    else:
                        assert table.evaluate("(e)=>[...e.querySelectorAll('thead th:not(:first-child)')].every(c=>getComputedStyle(c).whiteSpace==='nowrap')")
                        assert table.locator("th").first.evaluate("(e)=>e.getBoundingClientRect().width>=159")
                    if width==390 and len(g["columns"])>3 and not responsive:
                        assert table.evaluate("(e)=>e.scrollWidth>e.clientWidth&&getComputedStyle(e).overflowX==='auto'")
                        assert table.evaluate("(e)=>{e.scrollLeft=100;const moved=e.scrollLeft>0;e.scrollLeft=0;return moved}")
                    assert page.get_by_role("link",name="Qualification run "+str(g["run"]),exact=True).count()>=1
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),(width,section["id"])
                assert not errors,errors
                page.screenshot(path=str(OUT/f"{width}-{section['id']}.png"),full_page=True)
                checked.append({"width":width,"section":section["id"],"render_ms":round((time.perf_counter()-start)*1000,1)})
            page.go_back()
            page.get_by_role("heading",name="Equipment & environmental research",exact=True).wait_for()
            page.get_by_role("heading",name="CMS high-rise sprinkler requirements",exact=True).wait_for()
            page.goto(URL+"#detail?source=hospital&id=200021&state=ME&section=sources")
            page.locator(".hospital-care-compare[data-evidence='source-link']").wait_for()
            assert page.locator(".sprinkler-policy-reference").count()==0
            assert page.get_by_text("July 5, 2028",exact=False).count()==0
            page.go_back()
            page.get_by_role("heading",name="CMS high-rise sprinkler requirements",exact=True).wait_for()
            page.goto(URL+"#services")
            page.get_by_role("heading",name="Surgical and dialysis capability evidence").wait_for()
            page.get_by_role("link",name="Search reported public capacity").click()
            page.get_by_role("columnheader",name="Certified beds",exact=True).wait_for()
            page.close()
        page=b.new_page()
        for status,body in ((404,b""),(200,(ROOT/"web/vha-op22-coverage.json").read_bytes()+b" ")):
            pattern="**/web/vha-op22-coverage.json*"
            page.route(pattern,lambda route:route.fulfill(status=status,content_type="application/json",body=body))
            page.goto(URL+"#data-evidence")
            page.reload()
            page.get_by_role("heading",name="National integration and identity evidence",exact=True).wait_for()
            assert page.get_by_role("heading",name=op22_title,exact=True).count()==0
            assert page.locator("#app .table-wrap").count()==archived_group_count
            page.unroute(pattern)
        page.close()
        # Hold the optional request open; the core workspace must still appear promptly.
        page=b.new_page()
        stalled=[]
        page.route("**/web/vha-op22-coverage.json*",lambda route:stalled.append(route))
        page.goto(URL+"#data-evidence")
        page.get_by_role("heading",name="National integration and identity evidence",exact=True).wait_for(timeout=4000)
        assert stalled and page.get_by_role("heading",name=op22_title,exact=True).count()==0
        assert page.locator("#app .table-wrap").count()==archived_group_count
        for pending in stalled:
            try:pending.abort()
            except PlaywrightError:pass  # The browser may already have canceled the timed-out request.
        page.close()
        (OUT/"report.json").write_text(json.dumps({"aggregate_only":True,"checks":checked,"vha_op22_fallbacks":["absent","checksum mismatch","stalled request"]},indent=2))
        print("PUBLIC_INTELLIGENCE_BROWSER_PASS",json.dumps(checked),flush=True)
        b.close()
finally:
    server.terminate()
    server.wait(timeout=5)
