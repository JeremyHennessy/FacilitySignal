"""Read-only exact release diagnostic of intermittent offscreen HHA screenshot omissions."""
import csv,hashlib,json,os
from pathlib import Path
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
BASE="https://jeremyhennessy.github.io/FacilitySignal/"
PRODUCT=BASE+"product/"
OUT=Path(os.environ["RUNNER_TEMP"])/"legacy-hha-actual";OUT.mkdir()
REV="e3032fce542a0f725aaf3b42cd90a6cad89165f6"
MARKER="d5291a3b8eb9b6ee0221facd2a201b08babae6f45439c20de0a0c19d0f6e1393"
RELEASE="242d74c8b082dff275da926d47a376e5d6e5b9d204b01d38229066c8ce0e63bf"
PIN="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
PINS={"product/index.html":"7333d59cb627d35241087258266b77230469f9287a3a882704b31a7c97b0df23",
"product/product.js":"ec880b0d7a459c6bd741d66d4e7b07eee9feb84405b22b2489188d15b56b7acf",
"product/product.css":"4eb383e632f01c5db16987379b1d65b72569d827ce6a7a45d0961239a5bbdbbf",
"index.html":"51604112b75869fdff62abcb975ce750b4cc4555df399a706e718a44fdcfae2e",
"web/pages.js":"48c2c56afe58974ab2b9bf4d09ae4889c01e077bb8a675fb1f3005ac5dc9bf59",
"web/pages.css":"f94ca8ab68c09e83a83d2e7fa2043badbb1cb715ad2241f78820a85aa69bfb48"}
def sha(v):return hashlib.sha256(v).hexdigest()
for f,h in PINS.items():assert sha((ROOT/f).read_bytes())==h,f
def settle(page):
    page.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
def marker(page):
    r=page.request.get(BASE+"regulatory-delivery.json")
    assert r.ok and sha(r.body())==MARKER
    m=r.json();assert m["source_commit"]==REV and m["release_sha256"]==RELEASE
def entry(page,responses,action,product=True):
    responses.clear();res=action()
    h="product/index.html" if product else "index.html"
    assert res and res.status==200 and sha(res.body())==PINS[h],"exact actual entry"
    assets=("product/product.js","product/product.css") if product else ("web/pages.js","web/pages.css")
    for f in assets:
        target=BASE+f+"?v="+PINS[f][:16]
        rr=[r for r in responses if r.url==target]
        assert rr and sha(rr[-1].body())==PINS[f],f
    marker(page)

REPORT=[]
FIXTURES={
    "lubbock":("457548","https://www.medicare.gov/care-compare/details/home-health/457548/view-all"),
    "abilene":("457383","https://www.medicare.gov/care-compare/details/home-health/457383/view-all?state=TX"),
}
def inspect(page,stem,href):
    card=page.locator(".hha-care-compare[data-evidence='source-link']")
    expect(card).to_be_visible(timeout=30000)
    assert card.get_by_role("link",name="Medicare.gov quality details").get_attribute("href")==href
    table=page.locator("table").filter(has=page.get_by_role("columnheader",name="Evidence area",exact=True))
    expect(table).to_be_visible(timeout=30000)
    assert table.locator("tbody tr").count()==8
    assert table.get_by_text("Provider identity",exact=True).count()==1
    assert table.get_by_text("Property / procurement",exact=True).count()==1
    # Match historical order first: card then full-page capture; never alter CSS.
    card.screenshot(path=str(OUT/(stem+"-card.png")),animations="disabled")
    page.screenshot(path=str(OUT/(stem+"-original-full.png")),full_page=True,animations="disabled")
    table.scroll_into_view_if_needed();settle(page)
    geometry=table.evaluate("""e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e),cells=[...e.querySelectorAll('td')];return {x:r.x,y:r.y,width:r.width,height:r.height,display:s.display,visibility:s.visibility,opacity:s.opacity,visibleCells:cells.filter(c=>{const b=c.getBoundingClientRect(),st=getComputedStyle(c);return b.width>0&&b.height>0&&st.visibility==='visible'&&st.display!=='none'}).length,viewport:innerWidth}}""")
    assert geometry["visibleCells"]==24 and geometry["height"]>0 and geometry["visibility"]=="visible"
    page.screenshot(path=str(OUT/(stem+"-table-viewport.png")),animations="disabled")
    table.screenshot(path=str(OUT/(stem+"-table-element.png")),animations="disabled")
    wrap=table.locator("xpath=..")
    assert wrap.evaluate("e=>{e.scrollLeft=e.scrollWidth;return e.scrollLeft>0}")
    settle(page);page.screenshot(path=str(OUT/(stem+"-table-right.png")),animations="disabled")
    wrap.evaluate("e=>{e.scrollLeft=0}")
    page.evaluate("window.scrollTo(0,0)");settle(page)
    page.screenshot(path=str(OUT/(stem+"-settled-full.png")),full_page=True,animations="disabled")
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    marker(page);REPORT.append({"session":stem,"rows":8,"geometry":geometry,"horizontal_scroll":True,"visible_data_required":True})
with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    for name,(ccn,href) in FIXTURES.items():
        for width in (390,768):
            for label,query in (("ordinary",""),("utm","?utm_source=chatgpt.com")):
                ctx=b.new_context(viewport={"width":width,"height":900});page=ctx.new_page()
                responses=[];page.on("response",lambda r:responses.append(r))
                try:
                    url=BASE+query+"#detail?source=home-health&id="+ccn+"&state=TX&section=sources"
                    entry(page,responses,lambda:page.goto(url,wait_until="load"),False)
                    inspect(page,f"{width}-{name}-{label}-fresh",href)
                    entry(page,responses,lambda:page.reload(wait_until="load"),False)
                    inspect(page,f"{width}-{name}-{label}-warm",href)
                finally:ctx.close()
    b.close()
assert len(REPORT)==16
(OUT/"report.json").write_text(json.dumps({"status":"PASS","scope":"actual legacy HHA Lubbock/Abilene viewport and capture-order diagnostic; visual review required","source_commit":REV,"marker_sha256":MARKER,"assets":PINS,"sessions":REPORT,"visual_review_required":True},indent=2)+"\n")
