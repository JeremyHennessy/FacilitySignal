"""Read-only reproduction of two observed full-page legacy evidence-table capture differences.

Do not change page code, CSS, cache settings or original acceptance tests.
Capture the original card/full-page sequence and separately observe the table DOM
and scroll-into-view paint. A passing diagnostic is not release acceptance.
"""
import hashlib
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

BASE="https://jeremyhennessy.github.io/FacilitySignal/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"legacy-profile-table-observation"
MARKER="1693a7b36999e74749741e028fa1f6f7c07ce1b00a8fe1269b410985f7ca84ae"
DEPLOYED="197a0e86cb0266516b13f21be273a44f3621375f"
PINS={
    "index.html":"51604112b75869fdff62abcb975ce750b4cc4555df399a706e718a44fdcfae2e",
    "web/pages.js":"48c2c56afe58974ab2b9bf4d09ae4889c01e077bb8a675fb1f3005ac5dc9bf59",
    "web/pages.css":"f94ca8ab68c09e83a83d2e7fa2043badbb1cb715ad2241f78820a85aa69bfb48",
}
CASES=(
    ("federal-lake-city",390,"detail?source=hospital&id=10015F&state=FL&section=sources",
     ".federal-hospital-agency[data-evidence='source-link']",(".vha-op22-source",)),
    ("irf-one-letter",768,"detail?source=rehabilitation&id=04T084&state=AR&section=sources",
     ".irf-care-compare[data-evidence='source-link']",()),
)
TABLE=".profile-evidence-table"

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def marker(ctx):
    r=ctx.request.get(BASE+"regulatory-delivery.json",timeout=30000,max_redirects=0)
    assert r.status==200 and sha(r.body())==MARKER,"unexpected deployed marker"
    assert r.json()["source_commit"]==DEPLOYED,"unexpected deployed source"
    return MARKER

def measure(page):
    m=page.evaluate("""selector=>{
      const table=document.querySelector(selector),app=document.querySelector('#app');
      const bounds=e=>{if(!e)return null;const r=e.getBoundingClientRect();
        return {x:r.x,y:r.y,width:r.width,height:r.height};};
      const style=e=>{if(!e)return null;const s=getComputedStyle(e);
        return {display:s.display,visibility:s.visibility,opacity:s.opacity,
          overflowX:s.overflowX,overflowY:s.overflowY,contentVisibility:s.contentVisibility,
          contain:s.contain,transform:s.transform};};
      return {table_count:document.querySelectorAll(selector).length,
        heading_count:[...document.querySelectorAll('#app h2')].filter(e=>e.textContent==='Evidence availability for this record').length,
        rows:table?.querySelectorAll('tbody tr').length??0, text:table?.innerText??'',
        table_rect:bounds(table),inner_rect:bounds(table?.querySelector('table')),app_rect:bounds(app),
        table_style:style(table),inner_style:style(table?.querySelector('table')),
        scroll_x:window.scrollX,scroll_y:window.scrollY,table_scroll_left:table?.scrollLeft??null,
        document_height:document.documentElement.scrollHeight,document_width:document.documentElement.scrollWidth,
        viewport_width:innerWidth,viewport_height:innerHeight,
        font_status:document.fonts.status,animations:document.getAnimations().map(a=>a.playState)};
    }""",TABLE)
    m["text_sha256"]=sha(m.pop("text").encode("utf-8"))
    return m

def capture(page,stem,*,full=False,locator=None):
    dest=OUT/(stem+".png")
    before=measure(page)
    if locator is None:page.screenshot(path=str(dest),full_page=full,animations="disabled",timeout=15000)
    else:locator.screenshot(path=str(dest),animations="disabled",timeout=15000)
    return {"file":dest.name,"sha256":sha(dest.read_bytes()),"before":before,"after":measure(page)}

def assets(responses,html):
    checks={"index.html":sha(html.body())}
    assert html.status==200 and checks["index.html"]==PINS["index.html"]
    for path in ("web/pages.js","web/pages.css"):
        url=BASE+path+"?v="+PINS[path][:16]
        matched=[r for r in responses if r.url==url and r.status==200]
        assert matched,"missing successful exact versioned asset "+path
        checks[path]=sha(matched[-1].body())
        assert checks[path]==PINS[path],"unexpected asset "+path
    return checks

def observe(browser,spec,query,label):
    name,width,route,primary,extra=spec
    ctx=browser.new_context(viewport={"width":width,"height":900})
    page=ctx.new_page();responses=[];errors=[];failed=[]
    page.on("response",lambda r:responses.append(r))
    page.on("pageerror",lambda e:errors.append(type(e).__name__))
    page.on("requestfailed",lambda r:failed.append({"path":urlsplit(r.url).path,"failure":r.failure}))
    try:
        assert marker(ctx)==MARKER
        for visit in ("fresh","warm"):
            responses.clear();errors.clear();failed.clear()
            stem=f"{width}-{label}-{name}-{visit}"
            result={"fixture":name,"width":width,"entry":label,"visit":visit,"status":"INCOMPLETE","captures":[]}
            try:
                res=page.goto(BASE+query+"#"+route,wait_until="load",timeout=30000) if visit=="fresh" else page.reload(wait_until="load",timeout=30000)
                page.locator(primary).wait_for(timeout=30000)
                result["assets"]=assets(responses,res)
                # Original screenshot order: top viewport, evidence/card element, full page.
                page.evaluate("window.scrollTo(0,0)")
                result["captures"].append(capture(page,stem+"-top"))
                for i,selector in enumerate(extra):
                    result["captures"].append(capture(page,stem+f"-extra-{i}",locator=page.locator(selector)))
                result["captures"].append(capture(page,stem+"-card",locator=page.locator(primary)))
                result["captures"].append(capture(page,stem+"-original-full",full=True))
                # Record table DOM and geometry before deliberately scrolling. No style mutation.
                table=page.locator(TABLE)
                result["pre_scroll_table"]=measure(page)
                if table.count()==1:
                    table.scroll_into_view_if_needed(timeout=8000)
                    result["captures"].append(capture(page,stem+"-table",locator=table))
                    result["captures"].append(capture(page,stem+"-scrolled-viewport"))
                    page.evaluate("window.scrollTo(0,0)")
                    result["captures"].append(capture(page,stem+"-post-scroll-full",full=True))
                result["status"]="OBSERVED"
            except Exception as e:
                result["error_type"]=type(e).__name__
                result["error_message"]=str(e)[:500]
            result["page_errors"]=list(errors)
            result["failed_requests"]=list(failed)
            result["http_statuses"]=[{"path":urlsplit(r.url).path,"status":r.status} for r in responses if urlsplit(r.url).netloc==urlsplit(BASE).netloc]
            yield result
        assert marker(ctx)==MARKER
    finally:
        ctx.close()

def main():
    from playwright.sync_api import sync_playwright
    OUT.mkdir(parents=True,exist_ok=True)
    report={"status":"RUNNING","scope":"Public read-only exact two-profile table paint and DOM diagnostic only",
            "deployed_commit":DEPLOYED,"marker_sha256":MARKER,"asset_pins":PINS,"cases":[],
            "release_acceptance":False,"application_changed":False}
    def save():
        (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
            for spec in CASES:
                for query,label in (("","ordinary"),("?utm_source=chatgpt.com","utm")):
                    for result in observe(browser,spec,query,label):
                        report["cases"].append(result);save()
            browser.close()
        assert len(report["cases"])==8
        assert all(c["status"]=="OBSERVED" and not c["page_errors"] and not c["failed_requests"] for c in report["cases"]),"incomplete diagnostic cases"
        report["status"]="OBSERVED_NOT_RELEASE_ACCEPTANCE"
    except Exception as e:
        report["status"]="INCOMPLETE";report["error_type"]=type(e).__name__;raise
    finally:
        save()

if __name__=="__main__":
    main()
