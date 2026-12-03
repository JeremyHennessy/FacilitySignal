"""Read-only focused actual-release diagnosis of legacy portfolio capture differences.

Never alter runtime, publication, source data or user storage. A passing DOM/CSV
check alone does not resolve the screenshot discrepancy: inspect PNG artifacts.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlencode
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://jeremyhennessy.github.io/FacilitySignal/"
OUT = Path(os.environ["RUNNER_TEMP"])/"legacy-portfolio-live"
OUT.mkdir(exist_ok=True)
PINS = {
    "index.html":"51604112b75869fdff62abcb975ce750b4cc4555df399a706e718a44fdcfae2e",
    "web/pages.js":"48c2c56afe58974ab2b9bf4d09ae4889c01e077bb8a675fb1f3005ac5dc9bf59",
    "web/pages.css":"f94ca8ab68c09e83a83d2e7fa2043badbb1cb715ad2241f78820a85aa69bfb48",
}
MARKER="dc26ac0e3214ce42eb28b027770409e170944981c6daed2dab88ef084e45c5cb"
REVISION="30dd78dc698a2e0a1ddae286f17db5dcc88bf26d"
def sha(b): return hashlib.sha256(b).hexdigest()
for f,h in PINS.items(): assert sha((ROOT/f).read_bytes())==h, f
PROVIDERS={s:json.loads((ROOT/("web/public-directory/"+s+".json")).read_text())["records"][0] for s in ("nursing","dialysis")}
EXPECTED={(s,r["ccn"]) for s,r in PROVIDERS.items()}
ASSETS={f:BASE+f+"?v="+h[:16] for f,h in PINS.items() if f!="index.html"}
NOTICE="Source names and dates are saved snapshots."
CITATIONS=".portfolio-evidence-citations"
REPORT=[]

def ready(page):
    page.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")

def marker(page):
    response=page.request.get(BASE+"regulatory-delivery.json")
    assert response.ok and sha(response.body())==MARKER and response.json()["source_commit"]==REVISION

def entry(page, responses, action):
    responses.clear()
    res=action()
    assert res and res.status==200 and sha(res.body())==PINS["index.html"], "exact actual HTML"
    for f,url in ASSETS.items():
        a=[resp for resp in responses if resp.url==url]
        assert a and sha(a[-1].body())==PINS[f], f
    marker(page)

def csv_rows(page, button):
    with page.expect_download() as dl: page.get_by_role("button",name=button).click()
    with dl.value.path().open(encoding="utf-8",newline="") as f: return list(csv.DictReader(f))

def geometry(locator):
    return locator.evaluate("""e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {x:r.x,y:r.y,width:r.width,height:r.height,scrollWidth:e.scrollWidth,scrollLeft:e.scrollLeft,clientWidth:e.clientWidth,display:s.display,visibility:s.visibility,opacity:s.opacity}}""")

def capture_element(page, locator, stem):
    expect(locator).to_be_visible()
    locator.scroll_into_view_if_needed()
    ready(page)
    g=geometry(locator)
    assert g["width"]>0 and g["height"]>0 and g["display"]!="none" and g["visibility"]=="visible" and float(g["opacity"])>0
    page.screenshot(path=str(OUT/(stem+"-viewport.png")),animations="disabled")
    locator.screenshot(path=str(OUT/(stem+"-element.png")),animations="disabled")
    return g

def portfolio(page, stem):
    expect(page.locator(".portfolio-count")).to_contain_text("2 saved source records")
    saved=csv_rows(page,"Export filtered portfolio CSV")
    assert len(saved)==2 and {r["source_identifier"] for r in saved}=={v["ccn"] for v in PROVIDERS.values()}
    assert all(r["saved_source_release"] for r in saved)
    wrap=page.locator(".portfolio-results")
    assert wrap.locator("tbody tr").count()==2
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    page.evaluate("window.scrollTo(0,0)")
    ready(page)
    scroll=geometry(wrap)
    if scroll["scrollWidth"]>scroll["clientWidth"]+1:
        assert page.locator(".portfolio-scroll-hint").is_visible()
        assert wrap.evaluate("(e)=>{e.scrollLeft=e.scrollWidth;const t=e.querySelector('tbody tr td:last-child');return e.scrollLeft>0&&t.getBoundingClientRect().right<=e.getBoundingClientRect().right+2}")
        ready(page)
    page.screenshot(path=str(OUT/(stem+"-export-scrolled-full.png")),full_page=True,animations="disabled")
    notice=capture_element(page,page.get_by_text(NOTICE,exact=False),stem+"-notice")
    wrap.evaluate("e=>{e.scrollLeft=0}")
    page.get_by_role("link",name="Investigate portfolio evidence").click()
    expect(page.locator(".portfolio-evidence-status")).to_contain_text("2 of 2 exact published source records resolved")
    for s in (".portfolio-evidence-records",".portfolio-evidence-summary",CITATIONS):
        assert page.locator(s+" tbody tr").count()==2,s
    evidence=csv_rows(page,"Export portfolio evidence CSV")
    assert {(r["Source"],r["CCN"]) for r in evidence}==EXPECTED
    assert all(r["Provider lookup"]=="Exact match" and r["Current source release"] for r in evidence)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    page.evaluate("window.scrollTo(0,0)")
    ready(page)
    page.screenshot(path=str(OUT/(stem+"-evidence-full.png")),full_page=True,animations="disabled")
    citations=capture_element(page,page.locator(CITATIONS),stem+"-citations")
    return {"saved_rows":len(saved),"evidence_rows":len(evidence),"notice_geometry":notice,"citations_geometry":citations,"citation_rows":2,"exact_csv":True}

with sync_playwright() as p:
    browser=p.chromium.launch()
    for width in (390,768,1024):
        for variant,query in (("ordinary",""),("utm","?utm_source=chatgpt.com")):
            context=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            try:
                page=context.new_page()
                responses=[]
                page.on("response",lambda response:responses.append(response))
                for idx,(source,r) in enumerate(PROVIDERS.items()):
                    url=BASE+query+"#detail?"+urlencode({"source":source,"id":r["ccn"],"state":r["state"]})
                    if idx==0: entry(page,responses,lambda:page.goto(url,wait_until="load"))
                    else: page.goto(url)
                    page.get_by_role("button",name="Save to research portfolio").click()
                    page.get_by_role("link",name="Open saved portfolio").click()
                    expect(page.locator(".portfolio-count")).to_contain_text(f"{idx+1} saved source records")
                stem=f"{width}-{variant}-fresh"
                REPORT.append({"session":stem,**portfolio(page,stem)})
                page.get_by_role("link",name="Back to saved portfolio").click()
                entry(page,responses,lambda:page.reload(wait_until="load"))
                stem=f"{width}-{variant}-warm"
                REPORT.append({"session":stem,**portfolio(page,stem)})
                marker(page)
            finally:
                context.close()
    browser.close()
assert len(REPORT)==12
(OUT/"report.json").write_text(json.dumps({"status":"PASS","source_commit":REVISION,"marker_sha256":MARKER,"assets":PINS,"sessions":REPORT,"visual_review_required":True},indent=2)+"\n")
print("LEGACY_PORTFOLIO_DIAGNOSTIC",len(REPORT),"sessions DOM/CSV/asset checks pass; visual review required")
