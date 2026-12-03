"""Read-only diagnosis of the observed 390px legacy HHA full-page capture gap."""
import hashlib,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
BASE="https://jeremyhennessy.github.io/FacilitySignal/"
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["RUNNER_TEMP"])/"legacy-mobile-capture-diagnostic"
OUT.mkdir(exist_ok=True)
PINS={"index.html":"51604112b75869fdff62abcb975ce750b4cc4555df399a706e718a44fdcfae2e","web/pages.js":"48c2c56afe58974ab2b9bf4d09ae4889c01e077bb8a675fb1f3005ac5dc9bf59","web/pages.css":"f94ca8ab68c09e83a83d2e7fa2043badbb1cb715ad2241f78820a85aa69bfb48"}
MARKER="b170981757b11f672bb9dd93bf713c2c1427e5889e7164ad9a103f9526ee8af9"
ROUTE="#detail?source=home-health&id=457548&state=TX&section=sources"
def digest(b):return hashlib.sha256(b).hexdigest()
def capture(page,label,query,warm):
    responses=[]
    errors=[]
    on_response=lambda r:responses.append(r)
    on_error=lambda e:errors.append(str(e))
    page.on("response",on_response)
    page.on("pageerror",on_error)
    try:
        if warm: page.reload(wait_until="load")
        else: page.goto(BASE+query+ROUTE,wait_until="load")
        wrap=page.locator(".profile-evidence-table")
        expect(wrap).to_be_visible(timeout=30000)
        expect(wrap.locator("tbody tr")).to_have_count(8)
        expect(wrap.get_by_text("Provider identity",exact=True)).to_be_visible()
        expect(wrap.get_by_text("Published source record",exact=True)).to_be_visible()
        expect(wrap.get_by_text("Certification registry evidence",exact=True)).to_be_visible()
        expect(wrap.get_by_text("Clinical service capability",exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        assets={}
        for name,pin in PINS.items():
            url=BASE if name=="index.html" else BASE+name+"?v="+pin[:16]
            seen=[r for r in responses if (r.url.split("#")[0]==BASE+query if name=="index.html" else r.url==url)]
            assert seen,(label,name)
            assert digest(seen[-1].body())==pin,(label,name)
            assets[name]=pin
        marker=page.request.get(BASE+"regulatory-delivery.json")
        assert marker.ok and digest(marker.body())==MARKER
        page.evaluate("window.scrollTo(0,0)")
        page.locator(".hha-care-compare").screenshot(path=str(OUT/f"{label}-card.png"),animations="disabled")
        page.screenshot(path=str(OUT/f"{label}-initial-full.png"),full_page=True,animations="disabled")
        wrap.scroll_into_view_if_needed()
        page.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
        rows=wrap.locator("tbody tr").evaluate_all("(rows)=>rows.map(r=>({cells:[...r.cells].map(c=>c.innerText),rect:r.getBoundingClientRect().toJSON(),visibility:getComputedStyle(r).visibility,display:getComputedStyle(r).display}))")
        assert all(x["rect"]["height"]>0 and x["visibility"]=="visible" and x["display"]!="none" for x in rows)
        page.screenshot(path=str(OUT/f"{label}-viewport.png"),animations="disabled")
        wrap.screenshot(path=str(OUT/f"{label}-table.png"),animations="disabled")
        page.screenshot(path=str(OUT/f"{label}-settled-full.png"),full_page=True,animations="disabled")
        assert not errors,errors
        return {"label":label,"assets":assets,"marker_sha256":MARKER,"row_count":len(rows),"rows":rows,"page_errors":errors}
    finally:
        page.remove_listener("response",on_response)
        page.remove_listener("pageerror",on_error)
with sync_playwright() as p:
    b=p.chromium.launch(headless=True,args=["--no-sandbox"])
    result=[]
    for label,query in [("ordinary",""),("utm","?utm_source=chatgpt.com")]:
        ctx=b.new_context(viewport={"width":390,"height":900})
        page=ctx.new_page()
        result.append(capture(page,label+"-fresh",query,False))
        result.append(capture(page,label+"-warm",query,True))
        ctx.close()
    b.close()
(OUT/"report.json").write_text(json.dumps({"scope":"actual ordinary and UTM fresh/warm 390px legacy evidence rendering; visual review required","checks":result},indent=2)+"\n")
