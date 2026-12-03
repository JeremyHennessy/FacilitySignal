"""Read-only public-browser acceptance of exact guarded hospital finding release."""
import csv,hashlib,json,os
from pathlib import Path
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ["RUNNER_TEMP"])/"hospital-finding-live-detail";OUT.mkdir(exist_ok=True)
BASE="https://jeremyhennessy.github.io/FacilitySignal/"
PRODUCT=BASE+"product/"
MARKER="dc26ac0e3214ce42eb28b027770409e170944981c6daed2dab88ef084e45c5cb"
REV="30dd78dc698a2e0a1ddae286f17db5dcc88bf26d"
PINS={"index.html":"8cde5cbb4bf953e4fcbcc2b9d10ca1b808d97f3e4561ebff744231aa8c37606f",
      "product.js":"9bf2cda26b58d5ecfc6d7fe114658f1a794b4b2eaab5a3fb46828bf48b1e7b04",
      "product.css":"4eb383e632f01c5db16987379b1d65b72569d827ce6a7a45d0961239a5bbdbbf"}
def sha(raw):return hashlib.sha256(raw).hexdigest()
for name,digest in PINS.items():assert sha((ROOT/"product"/name).read_bytes())==digest
pack=ROOT/"web/cms-qcor-hospital";manifest_bytes=(pack/"manifest.json").read_bytes();manifest=json.loads(manifest_bytes)
shard_bytes=(pack/"shards/AK-0.json").read_bytes();assert sha(shard_bytes)==manifest["shards"]["AK-0"]["sha256"]
record=json.loads(shard_bytes)["records"]["020006"];row=next(x for x in record["rows"] if x[7]=="tag")
group=[x for x in record["rows"] if x[1:3]==row[1:3]]
fields=manifest["source"]["fields"]
assert len(record["directory_sources"])==1
scope="#hospital-regulatory?"+urlencode({"state":"AK","ccn":"020006","kind":"tag"})
def cell(v):return "" if v is None else str(v)

def check_entry(page,query,warm):
    seen=[]
    handler=lambda r:seen.append(r)
    page.on("response",handler)
    try:
        response=page.reload(wait_until="load",timeout=30000) if warm else page.goto(PRODUCT+query+scope,wait_until="load",timeout=30000)
        assert response and response.status==200 and sha(response.body())==PINS["index.html"],"actual HTML pin"
        expect(page.locator('main[data-ready="hospital-regulatory"]')).to_be_visible(timeout=30000)
        for name in ("product.js","product.css"):
            r=[r for r in seen if r.url==PRODUCT+name+"?v="+PINS[name][:16]]
            assert r and sha(r[-1].body())==PINS[name],"actual browser asset"
        marker=page.request.get(BASE+"regulatory-delivery.json")
        assert marker.ok and sha(marker.body())==MARKER and marker.json()["source_commit"]==REV
        for path,digest in [("web/cms-qcor-hospital/manifest.json",sha(manifest_bytes)),("web/cms-qcor-hospital/shards/AK-0.json",sha(shard_bytes))]:
            r=page.request.get(BASE+path);assert r.ok and sha(r.body())==digest,"actual source pack pin"
    finally:page.remove_listener("response",handler)

def detail(page,width,label):
    page.locator("#hospital-qcor-results tbody tr").first.get_by_role("link",name=str(row[0]),exact=True).click()
    expect(page.locator('main[data-ready="hospital-finding"]')).to_be_visible(timeout=30000)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    facts=page.locator("#hospital-finding-record")
    for key,value in (("CMS certification number (CCN)","020006"),("Reported state","AK"),
                     ("Source row",row[0]),("Survey event ID",row[1]),("Survey date",row[2]),("Reported tag",row[4])):
        assert facts.locator(".facts div").filter(has=page.get_by_text(key,exact=True)).locator("dd").inner_text()==str(value)
    expect(page.get_by_text("This is the publisher's generic tag description",exact=False)).to_be_visible()
    expect(page.get_by_text("Inspection narrative, plan of correction",exact=False)).to_be_visible()
    page.evaluate("window.scrollTo(0,0)")
    page.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
    page.screenshot(path=str(OUT/f"{width}-{label}-top.png"),animations="disabled")
    facts.screenshot(path=str(OUT/f"{width}-{label}-record.png"),animations="disabled")
    page.get_by_role("heading",name="What the published tag describes").scroll_into_view_if_needed()
    page.screenshot(path=str(OUT/f"{width}-{label}-description.png"),animations="disabled")
    event=page.locator("#hospital-finding-event")
    assert event.locator("tbody tr").count()==min(25,len(group))
    with page.expect_download() as dl:event.get_by_role("button",name="Export exact survey-key records").click()
    with open(dl.value.path(),newline="",encoding="utf-8") as f:export=list(csv.DictReader(f))
    assert len(export)==len(group) and [[x[k] for k in fields] for x in export]==[[cell(v) for v in r] for r in group]
    assert all(x["reported_ccn"]=="020006" and x["reported_state"]=="AK" and x["source_id"]=="FS-020" for x in export)
    event.scroll_into_view_if_needed();page.screenshot(path=str(OUT/f"{width}-{label}-event.png"),animations="disabled")
    page.get_by_role("link",name="Back to matching QCOR records",exact=True).click()
    expect(page.locator('main[data-ready="hospital-regulatory"]')).to_be_visible(timeout=30000)
    assert page.locator('select[name=qcor_kind]').input_value()=="tag"
    return {"width":width,"entry":label,"row_ordinal":row[0],"survey_rows":len(group),"exact_source_field_export":True,"back_filter":True,"document_overflow":False}

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=["--no-sandbox"]);checks=[]
    for width in (390,768,1024,1440,1920,2560,3440):
        for label,query in (("ordinary",""),("utm","?utm_source=chatgpt.com")):
            ctx=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True);page=ctx.new_page()
            errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            check_entry(page,query,False)
            checks.append(detail(page,width,label+"-fresh"))
            # Back-to-scope navigation preserves search and the original query.
            check_entry(page,query,True)
            checks.append(detail(page,width,label+"-warm"))
            assert not errors,errors;ctx.close()
    browser.close()
(OUT/"report.json").write_text(json.dumps({"status":"PASS","scope":"actual public finding detail, ordinary/UTM fresh and warm",
    "revision":REV,"marker_sha256":MARKER,"asset_sha256":PINS,"source_manifest_sha256":sha(manifest_bytes),
    "source_shard_sha256":sha(shard_bytes),"checks":checks},indent=2)+"\n")
