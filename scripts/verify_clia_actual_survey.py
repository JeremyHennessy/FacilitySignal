"""Focused read-only actual CLIA laboratory survey verification of exact release."""
import csv,hashlib,json,os
from pathlib import Path
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]
BASE="https://jeremyhennessy.github.io/FacilitySignal/"
PRODUCT=BASE+"product/"
OUT=Path(os.environ["RUNNER_TEMP"])/"clia-actual-survey";OUT.mkdir()
REV="f95cca83e5accdef14ef89a713b29f73c4259b9c"
MARKER="0696d07b0e8f2ab701febbb143c3daf983d6b69a970d76cb8dfac47955efe098"
RELEASE="63096e0aa8400afe6356c5cd3725c51b22bce55fc38206ccecc988fbe3c949b2"
PIN="805a4ef4baaadb6c48335a22717ba8a5813ed4d6d30e41f9ae59a4d8ab8b3cfb"
PINS={"index.html":"b3657d07e5f3d4e8fb648edeef9f5448529603c71005b110029c2a974cd9b57e",
"product.js":"09eb90b4488ed383205f4df005a316121834d4738f937c9e4e3bac655337530a",
"product.css":"4eb383e632f01c5db16987379b1d65b72569d827ce6a7a45d0961239a5bbdbbf"}
def sha(v):return hashlib.sha256(v).hexdigest()
for f,h in PINS.items():assert sha((ROOT/"product"/f).read_bytes())==h,f
pack=ROOT/"web/cms-qcor-clia";raw=(pack/"manifest.json").read_bytes();assert sha(raw)==PIN
m=json.loads(raw);states={}
for st,p in m["shards"].items():
    raw=(pack/"shards"/(st+".json")).read_bytes();assert sha(raw)==p["sha256"] and len(raw)==p["bytes"]
    d=json.loads(raw);assert d["state"]==st and len(d["rows"])==p["rows"];states[st]=d["rows"]
allrows=sorted((x for rows in states.values() for x in rows),key=lambda r:r[0])
assert len(states)==56 and [x[0] for x in allrows]==list(range(2,187645))
known=next(x for x in states["AK"] if x[8]=="clia_registry_candidate" and x[5]=="nonmemo_tag")
unmatched=next(x for x in allrows if x[8]=="no_clia_registry_candidate")
mismatch=next(x for x in allrows if x[8]=="registry_state_mismatch")
REPORT=[]
def marker(page):
    r=page.request.get(BASE+"regulatory-delivery.json");assert r.ok and sha(r.body())==MARKER
    d=r.json();assert d["source_commit"]==REV and d["release_sha256"]==RELEASE and d["source_observations"]==4313268
def ready(page,view):
    page.locator('main[data-ready="'+view+'"]').wait_for(timeout=30000)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    assert page.evaluate("()=>[...document.querySelectorAll('a[href]')].every(a=>new URL(a.href,location.href).origin===location.origin)")
def settle(page):
    page.evaluate("async()=>{await document.fonts.ready;await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))}")
def capture(page,stem,element=None):
    if element is None:page.evaluate("window.scrollTo(0,0)")
    else:expect(element).to_be_visible();element.scroll_into_view_if_needed()
    settle(page);page.screenshot(path=str(OUT/(stem+".png")),animations="disabled")
def entry(page,responses,action):
    responses.clear();r=action();assert r and r.status==200 and sha(r.body())==PINS["index.html"]
    for f in ("product.js","product.css"):
        hits=[v for v in responses if v.url==PRODUCT+f+"?v="+PINS[f][:16]]
        assert hits and sha(hits[-1].body())==PINS[f],f
    marker(page)
def export(page,expected):
    with page.expect_download() as dl:
        page.locator("#clia-results").get_by_role("button",name="Export matching CLIA observations",exact=True).click()
    with dl.value.path().open(newline="",encoding="utf-8") as f:actual=list(csv.DictReader(f))
    def cell(v):
        s="" if v is None else str(v)
        return "'"+s if s.lstrip().startswith(("=","+","@","-")) else s
    assert [[r[k] for k in m["source"]["fields"]] for r in actual]==[[cell(v) for v in x] for x in expected]
    assert all(r["source_sha256"]==m["source"]["source_sha256"] for r in actual)
def go(page,base,query):
    page.goto(base+"#clia-regulatory?"+urlencode(query));ready(page,"clia-regulatory")
def session(page,base,stem,width):
    ready(page,"clia-regulatory")
    sec=page.locator("#clia-history[data-ready=true]");assert sec.locator("tbody tr").count()==56
    capture(page,stem+"-index")
    sec.get_by_role("link",name="AK",exact=True).click();ready(page,"clia-regulatory")
    sec=page.locator("#clia-history[data-ready=true]");result=page.locator("#clia-results")
    assert result.locator("tbody tr").count()==25 and result.locator("tbody tr td").first.inner_text()==str(states["AK"][0][0])
    result.get_by_role("button",name="Next",exact=True).click()
    assert result.locator("tbody tr td").first.inner_text()==str(states["AK"][25][0])
    result.get_by_role("button",name="Previous",exact=True).click()
    export(page,states["AK"]);capture(page,stem+"-state");capture(page,stem+"-state-table",result.locator(".table-scroll"))
    sec.locator("input[name=q]").fill(known[1]);sec.get_by_role("button",name="Search CLIA surveys").click();ready(page,"clia-regulatory")
    expected=[r for r in states["AK"] if r[1]==known[1]];export(page,expected)
    page.locator("#clia-results").get_by_role("link",name=known[1],exact=True).first.click();ready(page,"certification-registry")
    assert page.locator("#certification-history[data-ready=true]").count()==1
    sec=page.locator("#clia-history[data-ready=true]");export(page,expected)
    capture(page,stem+"-registry",sec)
    sec.get_by_role("link",name="Search source CLIA observations",exact=True).click();ready(page,"clia-regulatory")
    assert page.locator("#clia-history input[name=q]").input_value()==known[1]
    for label,sample in (("unmatched",unmatched),("mismatch",mismatch)):
        go(page,base,{"state":sample[6],"q":str(sample[0]),"association":sample[8]})
        result=page.locator("#clia-results");assert result.locator("tbody tr").count()==1 and result.locator("tbody tr a").count()==0
        export(page,[sample]);capture(page,stem+"-"+label,result)
    go(page,base,{"state":"AK","q":"no-such-clia-829"})
    assert page.locator("#clia-results tbody tr").count()==0
    assert page.get_by_role("button",name="Export matching CLIA observations").is_disabled()
    go(page,base,{"state":"AK","from":"2026-01-01","to":"2025-01-01"})
    assert page.get_by_text("Start date must not follow end date.",exact=True).count()==1
    if width==1440:
        go(page,base,{"state":"all","q":known[1]});export(page,[r for r in allrows if r[1]==known[1]])
        capture(page,stem+"-national")
    for path,digest in [("manifest.json",PIN)]+[("shards/"+st+".json",m["shards"][st]["sha256"]) for st in sorted({"AK",unmatched[6],mismatch[6]})]:
        r=page.request.get(BASE+"web/cms-qcor-clia/"+path);assert r.ok and sha(r.body())==digest
    marker(page)
    REPORT.append({"session":stem,"state_csv":True,"registry_csv":True,"unmatched_csv":True,"mismatch_csv":True,"pagination":True,"national_search":width==1440,"empty_and_invalid_date":True})
with sync_playwright() as p:
    b=p.chromium.launch()
    for width in (390,768,1024,1440,1920,2560,3440):
        for label,query in (("ordinary",""),("utm","?utm_source=chatgpt.com")):
            base=PRODUCT+query
            ctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True);page=ctx.new_page();responses=[]
            page.on("response",lambda r:responses.append(r))
            try:
                entry(page,responses,lambda:page.goto(base+"#clia-regulatory",wait_until="load"));session(page,base,f"{width}-{label}-fresh",width)
                page.goto(base+"#clia-regulatory");ready(page,"clia-regulatory")
                entry(page,responses,lambda:page.reload(wait_until="load"));session(page,base,f"{width}-{label}-warm",width)
            finally:ctx.close()
    b.close()
assert len(REPORT)==28
(OUT/"report.json").write_text(json.dumps({"status":"PASS","source_commit":REV,"release":RELEASE,"marker_sha256":MARKER,"assets":PINS,"clia_manifest_sha256":PIN,"sessions":REPORT,"visual_review_required":True},indent=2)+"\n")
