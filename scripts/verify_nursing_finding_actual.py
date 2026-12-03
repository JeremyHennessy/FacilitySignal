"""Focused read-only actual nursing finding and legacy HHA capture verification."""
import csv,hashlib,json,os
from pathlib import Path
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
BASE="https://jeremyhennessy.github.io/FacilitySignal/"
PRODUCT=BASE+"product/"
OUT=Path(os.environ["RUNNER_TEMP"])/"nursing-finding-actual";OUT.mkdir()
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
pack=ROOT/"web/cms-nursing-regulatory";manifest=json.loads((pack/"manifest.json").read_bytes())
assert sha((pack/"manifest.json").read_bytes())==PIN
directory={r["ccn"]:r["state"] for r in json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"]}
fixture=None
for shard,pin in sorted(manifest["shards"].items(),key=lambda kv:kv[1]["bytes"]):
    raw=(pack/"shards"/(shard+".json")).read_bytes();assert sha(raw)==pin["sha256"]
    for ccn,obs in json.loads(raw)["records"].items():
        if all(obs[k] for k in ("survey_dates","health_citations","fire_citations","survey_summary","penalties")) and len(obs["health_citations"])>25:
            fixture=ccn,directory[ccn],shard,obs;break
    if fixture:break
assert fixture
CCN,STATE,SHARD,OBS=fixture
URL="#facility?"+urlencode({"source":"nursing","state":STATE,"ccn":CCN})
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
def csvval(v):
    s="" if v is None else str(v)
    return "'"+s if s.lstrip().startswith(("=","+","@","-")) else s
def ready(page,view):
    expect(page.locator('main[data-ready="'+view+'"]')).to_be_visible(timeout=30000)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
def capture(page,locator,stem):
    expect(locator).to_be_visible();locator.scroll_into_view_if_needed();settle(page)
    page.screenshot(path=str(OUT/(stem+"-viewport.png")),animations="disabled")
    locator.screenshot(path=str(OUT/(stem+"-element.png")),animations="disabled")
def check_nursing(page,stem):
    ready(page,"facility")
    sec=page.locator("#nursing-regulatory-history[data-ready=true]")
    sec.wait_for(timeout=30000)
    results=sec.locator("#nursing-regulatory-results")
    for family in ("health_citations","fire_citations"):
        sec.locator('select[name=regulatory_source]').select_option(family)
        first=OBS[family][0]
        results.locator("tbody tr").first.locator("td").nth(2).get_by_role("link").click()
        ready(page,"nursing-finding")
        rec=page.locator("#nursing-finding-record");cor=page.locator("#nursing-finding-correction");prov=page.locator("#nursing-finding-provenance")
        assert rec.get_by_text(first[2],exact=True).count()>=1
        assert rec.get_by_text(first[4] or "Not reported",exact=True).count()>=1
        expect(cor.get_by_role("heading",name="Reported correction evidence")).to_be_visible()
        expect(page.get_by_text("not a CMS citation ID",exact=False)).to_be_visible()
        assert prov.get_by_text("1",exact=True).count()==1
        with page.expect_download() as dl:prov.get_by_role("button",name="Export exact finding").click()
        with dl.value.path().open(newline="",encoding="utf-8") as f:rows=list(csv.DictReader(f))
        assert len(rows)==1;row=rows[0]
        assert row["directory_ccn"]==CCN and row["directory_state"]==STATE and row["source"]==family
        assert row["dataset_id"]==manifest["sources"][family]["dataset"] and row["release"]=="2026-10-28"
        assert row["retained_pack_position"]=="1" and row["pack_manifest_sha256"]==PIN
        assert [row[k] for k in manifest["sources"][family]["fields"]]==[csvval(v) for v in first]
        page.evaluate("window.scrollTo(0,0)");settle(page);page.screenshot(path=str(OUT/(stem+"-"+family+"-top.png")),animations="disabled")
        capture(page,rec,stem+"-"+family+"-record");capture(page,cor,stem+"-"+family+"-correction")
        capture(page,prov,stem+"-"+family+"-provenance")
        page.get_by_role("link",name="Back to facility regulatory history").click();ready(page,"facility")
        sec.wait_for(timeout=30000)
        assert sec.locator('select[name=regulatory_source]').input_value()==family
        assert results.locator("tbody tr").first.locator("td").nth(2).inner_text()==first[2]
        REPORT.append({"session":stem,"family":family,"retained_position":1,"exact_csv":True,"back_family":True})
    for path,expected in [("web/cms-nursing-regulatory/manifest.json",PIN),("web/cms-nursing-regulatory/shards/"+SHARD+".json",manifest["shards"][SHARD]["sha256"])]:
        r=page.request.get(BASE+path);assert r.ok and sha(r.body())==expected
    marker(page)
def hha(page,stem,expected):
    heading=page.get_by_role("heading",name="Evidence availability for this record",exact=True)
    expect(heading).to_be_visible(timeout=30000)
    table=page.locator("table").filter(has=page.get_by_role("columnheader",name="Evidence area",exact=True))
    expect(table).to_be_visible();assert table.locator("tbody tr").count()==8
    assert table.get_by_text("Provider identity",exact=True).count()==1 and table.get_by_text("Property / procurement",exact=True).count()==1
    assert page.locator(".hha-care-compare").get_by_role("link",name="Medicare.gov quality details").get_attribute("href")==expected
    def geometry():
        return table.evaluate("""e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return {x:r.x,y:r.y,width:r.width,height:r.height,scrollY:window.scrollY,viewportHeight:innerHeight,documentHeight:document.documentElement.scrollHeight,visibility:s.visibility,display:s.display,opacity:s.opacity,rows:e.querySelectorAll('tbody tr').length}}""")
    page.evaluate("window.scrollTo(0,0)");settle(page)
    before=geometry()
    page.screenshot(path=str(OUT/(stem+"-full-before.png")),full_page=True,animations="disabled")
    capture(page,table,stem+"-table")
    after=geometry()
    page.evaluate("window.scrollTo(0,0)");settle(page)
    page.screenshot(path=str(OUT/(stem+"-full-after-scroll.png")),full_page=True,animations="disabled")
    marker(page);HHA.append({"session":stem,"rows":8,"table_visible":True,"before":before,"after":after})
REPORT=[];HHA=[]
with sync_playwright() as p:
    b=p.chromium.launch(headless=True)
    fixtures=((390,"lubbock","457548","https://www.medicare.gov/care-compare/details/home-health/457548/view-all"),
              (768,"abilene","457383","https://www.medicare.gov/care-compare/details/home-health/457383/view-all?state=TX"))
    for width,name,ccn,expected in fixtures:
        for label,query in (("ordinary",""),("utm","?utm_source=chatgpt.com")):
            ctx=b.new_context(viewport={"width":width,"height":900});page=ctx.new_page()
            responses=[];page.on("response",lambda r:responses.append(r))
            try:
                entry(page,responses,lambda:page.goto(BASE+query+"#detail?source=home-health&id="+ccn+"&state=TX&section=sources",wait_until="load"),False)
                hha(page,f"{width}-hha-{name}-{label}-fresh",expected)
                entry(page,responses,lambda:page.reload(wait_until="load"),False)
                hha(page,f"{width}-hha-{name}-{label}-warm",expected)
            finally:ctx.close()
    b.close()
assert len(HHA)==8
(OUT/"report.json").write_text(json.dumps({"status":"PASS","scope":"focused actual legacy HHA Lubbock 390px recurrence and Abilene 768px comparison; no nursing rerun","source_commit":REV,"marker_sha256":MARKER,"release":RELEASE,"assets":PINS,"hha_checks":HHA,"visual_review_required":True},indent=2)+"\n")
