"""Read-only projection of the original exact QCOR fixtures through Chromium."""
import hashlib
import json
import sys
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

BASE = "http://127.0.0.1:8120/product/"
root=Path(sys.argv[1])/"web/cms-qcor-hospital"
mraw=(root/"manifest.json").read_bytes()
assert hashlib.sha256(mraw).hexdigest()=="abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d"
manifest=json.loads(mraw)
cases=(("HI","120004","HI-7"),("NJ","312024","NJ-4"))
expected={}
for state,ccn,shard in cases:
    raw=(root/"shards"/f"{shard}.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest()==manifest["shards"][shard]["sha256"]
    rec=json.loads(raw)["records"][ccn]
    expected[state,ccn]=[str(r[0]) for r in rec["rows"][:25]]

def assert_exact(page,state,ccn):
    qsec=page.locator("#hospital-qcor-history")
    expect(page.get_by_role("searchbox",name="Reported CCN",exact=True)).to_have_value(ccn)
    expect(page.get_by_role("searchbox",name="Reported state (two letters)",exact=True)).to_have_value(state)
    expect(qsec).to_have_attribute("data-ready","true")
    assert qsec.locator("#hospital-qcor-results tbody tr td:first-child").all_text_contents()==expected[state,ccn]
    wording="No exact directory candidate; source-native record only" if state=="HI" else "Multiple exact CCN and state directory candidates; unresolved"
    expect(qsec.get_by_text(wording,exact=True)).to_have_count(1)

with sync_playwright() as pw:
    browser=pw.chromium.launch()
    for w in (390,768,1024,1440,1920,2560,3440):
        page=browser.new_page(viewport={"width":w,"height":940})
        page.goto(BASE+"#hospital-regulatory?state=MP&ccn=660001")
        expect(page.locator("#hospital-qcor-history")).to_have_attribute("data-ready","true")
        page.locator('input[name=qcor_q]').fill("unmatched-test-string-482")
        page.get_by_role("button",name="Apply hospital filters").click()
        assert page.locator("#hospital-qcor-results tbody tr").count()==0
        # Deterministic interleaving: URL changes before the route callback.
        # pushState by design has no hashchange callback; dispatch it below.
        page.evaluate("history.pushState(null,'','#hospital-regulatory?state=HI&ccn=120004')")
        assert page.locator('main[data-ready="hospital-regulatory"]').count()==1
        assert page.locator("#hospital-qcor-history[data-ready=true]").count()==1
        assert page.locator("#hospital-qcor-results tbody tr").count()!=len(expected["HI","120004"])
        page.evaluate("dispatchEvent(new HashChangeEvent('hashchange'))")
        assert_exact(page,"HI","120004")
        page.goto(BASE+"?utm_source=chatgpt.com#hospital-regulatory?state=NJ&ccn=312024")
        assert_exact(page,"NJ","312024")
        page.reload()
        assert_exact(page,"NJ","312024")
        if w==390:
            page.route("**/web/cms-qcor-hospital/shards/HI-7.json?*",lambda r:r.fulfill(status=200,body="{}"))
            page.goto(BASE+"#hospital-regulatory?state=HI&ccn=120004")
            expect(page.locator("#hospital-qcor-history")).to_have_attribute("data-ready","error")
            assert page.locator("#hospital-qcor-results tbody tr").count()==0
            page.unroute("**/web/cms-qcor-hospital/shards/HI-7.json?*")
        print(json.dumps({"width":w,"old_stale_predicate_reproduced":True,"HI":11,"NJ_visible":25,"tagged_reload":True,"corrupt_refusal":w==390}),flush=True)
        page.close()
    browser.close()
