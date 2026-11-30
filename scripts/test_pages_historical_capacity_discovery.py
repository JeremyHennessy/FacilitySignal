"""Offline Chromium QA of national one-form historical available-bed discovery."""
from collections import Counter
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright

ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"historical-capacity-discovery"
OUT.mkdir(exist_ok=True)
ASSETS={f:sha256((ROOT/f).read_bytes()).hexdigest() for f in ("index.html","web/pages.js","web/pages.css")}
BY_FORM={"hospital":"hospital","nursing":"snf"}
PACKS={s:f"web/hcris-capacity/{form}.json" for s,form in BY_FORM.items()}
PINS={s:sha256((ROOT/f).read_bytes()).hexdigest() for s,f in PACKS.items()}
REPORTS={s:json.loads((ROOT/f).read_bytes())["records"] for s,f in PACKS.items()}
PERIOD="2024-01-01/2024-12-31"
RESULTS=".historical-capacity-results"
STATUS=".historical-capacity-discovery-status"
KNOWN={"hospital":(1392,562,23,7,32),"nursing":(9169,4892,419,3,125)}


def path(base, **params):
    return base+"#historical-capacity"+ ("?"+urlencode(params) if params else "")


def period(row):
    return row["period_begin"]+"/"+row["period_end"]


def query_rows(source, state="", minimum=None, missing=False):
    results=[]
    for r in REPORTS[source]:
        v=r["measures"]["available_beds_at_period_end"]
        if period(r)!=PERIOD or state and state!=r["state"]:
            continue
        if minimum is not None and (v is None or v<minimum) or missing and v is not None:
            continue
        results.append(r)
    return results


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as w:
        browser=w.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            ctx=browser.new_context(viewport={"width":width,"height":900})
            page=ctx.new_page()
            hits,responses,errors=[],[],[]
            page.on("request",lambda r:hits.append(r.url))
            page.on("response",lambda r:responses.append(r))
            page.on("pageerror",lambda e:errors.append(str(e)))
            entry=base+("?utm_source=chatgpt.com" if width in (390,1024) else "")
            page.goto(entry+"#capacity")
            page.get_by_role("link",name="Find providers by historical available beds").click()
            expect(page.get_by_role("heading",name="Historical available beds",exact=True)).to_be_visible()
            assert not any("/hcris-capacity/" in x for x in hits)
            for f,digest in ASSETS.items():
                url=entry if f=="index.html" else base+f+"?v="+digest[:16]
                matched=[r for r in responses if r.url==url and r.ok]
                assert matched and sha256(matched[-1].body()).hexdigest()==digest
            page.locator('select[name="source"]').select_option("hospital")
            assert not any("/hcris-capacity/" in x for x in hits)
            with page.expect_response(lambda r:r.url==base+PACKS["hospital"]+"?v="+PINS["hospital"][:16]) as exact:
                page.get_by_role("button",name="Load fiscal periods").click()
            expect(page.locator(STATUS)).to_have_attribute("data-evidence","choose-period")
            assert sha256(exact.value.body()).hexdigest()==PINS["hospital"]
            assert not any("/hcris-capacity/snf.json" in x for x in hits)
            expect(page.locator(RESULTS)).to_have_count(0)
            for current in ("hospital","nursing"):
                total,threshold,ny,missing,common=KNOWN[current]
                assert (len(query_rows(current)),len(query_rows(current,minimum=100)),
                        len(query_rows(current,state="NY",minimum=100)),len(query_rows(current,missing=True)))==(total,threshold,ny,missing)
                if current=="nursing":
                    hits.clear()
                    page.locator('select[name="source"]').select_option("nursing")
                    with page.expect_response(lambda r:r.url==base+PACKS["nursing"]+"?v="+PINS["nursing"][:16]) as exact:
                        page.get_by_role("button",name="Load fiscal periods").click()
                    expect(page.locator(STATUS)).to_have_attribute("data-evidence","choose-period")
                    assert sha256(exact.value.body()).hexdigest()==PINS["nursing"]
                    assert not any("/hcris-capacity/hospital.json" in x for x in hits)
                form=page.locator(".historical-capacity-filters")
                selected_period=form.get_by_role("combobox",name="Exact fiscal period")
                published=Counter(period(r) for r in REPORTS[current])
                offered=selected_period.locator("option").evaluate_all("(opts)=>opts.map(o=>o.value)")
                assert set(offered)-{""}=={key for key,count in published.items() if count>=2} and len(offered)==common+1
                selected_period.select_option(PERIOD)
                form.get_by_label("Minimum reported available beds").fill("100")
                page.get_by_role("button",name="Find matching reports").click()
                expect(page.locator(STATUS)).to_have_attribute("data-total",str(threshold))
                table=page.locator(RESULTS)
                assert table.locator("tbody tr").count()==25
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                assert table.evaluate("(e)=>e.offsetWidth<=document.documentElement.clientWidth&&e.scrollWidth<=e.clientWidth+1")
                assert selected_period.evaluate("(e)=>e.clientWidth>=220")
                values=[int(v.replace(",","")) for v in table.locator("tbody tr td:nth-child(2)").all_inner_texts()]
                assert min(values)>=100
                if current=="nursing":
                    # A high literal value remains searchable, but does not rank this provider first.
                    assert "1441208" not in table.locator("tbody tr td:nth-child(3)").all_inner_texts()
                assert table.locator("tbody tr a").evaluate_all("(links)=>links.every((a,i)=>i===0||links[i-1].textContent.localeCompare(a.textContent,'en')<=0)")
                expect(page.get_by_text("check the referenced CMS report before using them for decisions",exact=False)).to_be_visible()
                page.screenshot(path=str(OUT/f"{width}-{current}-results-full.png"),full_page=True)
                form.screenshot(path=str(OUT/f"{width}-{current}-controls.png"))
                page.get_by_role("link",name="Next",exact=True).click()
                expect(page.get_by_text("Page 2 of",exact=False)).to_be_visible()
                second=urlsplit(page.url).fragment
                assert parse_qs(second.split("?",1)[1])["min"]==["100"]
                first=table.locator("tbody tr").first
                report=first.locator("td").last.inner_text()
                first_link=first.get_by_role("link")
                params=parse_qs(first_link.get_attribute("href").split("?",1)[1])
                assert params["return"]==["#"+second]
                assert params["report"]==[report] and params["source"]==[current]
                first_link.click()
                expect(page.locator(".historical-capacity-profile")).to_have_attribute("data-evidence","qualified")
                expect(page.locator(".historical-capacity-report")).to_have_count(1)
                expect(page.locator(".historical-capacity-report")).to_have_attribute("data-report-key",report)
                expect(page.locator(".historical-capacity-report h3")).to_be_focused()
                page.go_back()
                expect(page.get_by_text("Page 2 of",exact=False)).to_be_visible()
                assert urlsplit(page.url).fragment==second
                page.go_forward()
                expect(page.locator(".historical-capacity-report")).to_have_attribute("data-report-key",report)
                page.get_by_role("link",name="Summary",exact=True).click()
                page.get_by_role("button",name="Save to research portfolio").click()
                expect(page.get_by_role("button",name="Saved to research portfolio")).to_be_disabled()
                page.get_by_role("link",name="Back to results",exact=True).click()
                expect(page.get_by_text("Page 2 of",exact=False)).to_be_visible()
                assert urlsplit(page.url).fragment==second
                page.reload()
                expect(page.locator(STATUS)).to_have_attribute("data-total",str(threshold))
                assert urlsplit(page.url).fragment==second
                for f,attr in (("web/pages.js","src"),("web/pages.css","href")):
                    assert page.locator(f'[{attr}="{f}?v={ASSETS[f][:16]}"]').count()==1
                form.get_by_label("State / territory").select_option("NY")
                page.get_by_role("button",name="Find matching reports").click()
                expect(page.locator(STATUS)).to_have_attribute("data-total",str(ny))
                assert {v.split(" · ")[-1] for v in table.locator("tbody tr td:first-child small").all_inner_texts()}=={"NY"}
                form.get_by_label("State / territory").select_option("")
                form.get_by_label("Historical bed evidence").select_option("missing")
                expect(form.get_by_label("Minimum reported available beds")).to_be_disabled()
                page.get_by_role("button",name="Find matching reports").click()
                expect(page.locator(STATUS)).to_have_attribute("data-total",str(missing))
                assert table.locator("tbody tr td:nth-child(2)").all_inner_texts()==["Not reported"]*missing
                if width==390:
                    page.screenshot(path=str(OUT/f"{width}-{current}-unreported.png"),full_page=True)
            assert not errors
            page.get_by_role("link",name="Open saved portfolio").click()
            expect(page.locator(".portfolio-count")).to_contain_text("2 saved source records")
            for family in ("hospital","nursing"):
                original=entry+"#facilities?"+urlencode({"source":family,"state":"NY","field":"name","q":"medical"})
                page.goto(original)
                bridge=page.get_by_role("link",name="Search historical available beds")
                assert bridge.get_attribute("href")=="#historical-capacity?source="+family+"&state=NY"
                page.screenshot(path=str(OUT/f"{width}-{family}-directory-start.png"),animations="disabled")
                with page.expect_response(lambda r:r.url==base+PACKS[family]+"?v="+PINS[family][:16]) as projected:
                    bridge.click()
                assert sha256(projected.value.body()).hexdigest()==PINS[family]
                expect(page.locator(STATUS)).to_have_attribute("data-evidence","choose-period")
                expect(page.locator(".historical-capacity-source select")).to_have_value(family)
                expect(page.locator(".historical-capacity-filters select[name=state]")).to_have_value("NY")
                expect(page.locator(".historical-capacity-filters select[name=period]")).to_have_value("")
                back=page.get_by_role("link",name="Open "+("hospital" if family=="hospital" else "nursing-home")+" provider directory")
                assert back.get_attribute("href")=="#facilities?source="+family+"&state=NY"
                page.locator(".historical-capacity-filters select[name=period]").select_option(PERIOD)
                page.get_by_role("button",name="Find matching reports").click()
                expect(page.locator(STATUS)).to_have_attribute("data-total",str(len(query_rows(family,state="NY"))))
                expect(page.locator(RESULTS)).to_be_visible()
                page.screenshot(path=str(OUT/f"{width}-{family}-directory-handoff.png"),animations="disabled")
                back.click()
                expect(page.get_by_role("heading",name="Facilities",exact=True)).to_be_visible()
                assert parse_qs(urlsplit(page.url).fragment.split("?",1)[1])=={"source":[family],"state":["NY"]}
                page.go_back()
                expect(page.locator(RESULTS)).to_be_visible()
            for bad in ("#facilities?source=rehabilitation&state=NY","#facilities?source=nursing&state=NYC","#facilities?source=unknown&state=NY","#citations?source=nursing-health&state=NY"):
                page.goto(entry+bad)
                expect(page.get_by_role("heading",name="Nursing home citations" if "citations" in bad else "Facilities",exact=True)).to_be_visible()
                expect(page.get_by_role("link",name="Search historical available beds")).to_have_count(0)
            assert not errors
            ctx.close()

        page=browser.new_page(viewport={"width":390,"height":900})
        hits=[]
        page.on("request",lambda r:hits.append(r.url) if "/hcris-capacity/" in r.url else None)
        for invalid in ({"source":"dialysis","period":PERIOD},
                        {"source":"hospital","period":"2024-02-31/2024-12-31"},
                        {"source":"hospital","period":PERIOD,"reported":"missing","min":"0"}):
            page.goto(path(base,**invalid))
            expect(page.locator(STATUS)).to_contain_text("Invalid" if invalid["source"]=="hospital" else "Unsupported")
            expect(page.locator(RESULTS)).to_have_count(0)
        assert not hits

        outlier=next(r for r in REPORTS["nursing"] if r["report_key"]=="1441208")
        assert period(outlier)==PERIOD and outlier["state"]=="IL" and outlier["measures"]["available_beds_at_period_end"]==29111
        page.goto(path(base,source="nursing",period=PERIOD,state="IL",reported="numeric",min="29111"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","1")
        expect(page.locator(RESULTS+" tbody tr td:nth-child(2)")).to_have_text("29,111")
        expect(page.locator(RESULTS+" tbody tr td:nth-child(3)")).to_have_text("1441208")

        singleton=next(key for key,count in Counter(period(r) for r in REPORTS["hospital"]).items() if count==1)
        page.goto(path(base,source="hospital",period=singleton))
        expect(page.locator(STATUS)).to_have_attribute("data-evidence","no-period")
        expect(page.locator(RESULTS)).to_have_count(0)
        page.goto(path(base,source="hospital",period=PERIOD,min="1000000"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","0")
        expect(page.locator(RESULTS)).to_have_count(0)
        page.route("**/web/hcris-capacity/hospital.json?*",lambda route:route.fulfill(status=200,body="{}"))
        page.goto(path(base,source="hospital",period=PERIOD))
        expect(page.locator(STATUS)).to_have_attribute("data-evidence","unavailable")
        expect(page.locator(RESULTS)).to_have_count(0)
        page.close()

        # Explicit synthetic zero is not equivalent to unreported. No synthetic data is saved.
        page=browser.new_page(viewport={"width":390,"height":900})
        new=json.loads((ROOT/PACKS["hospital"]).read_bytes())
        row=next(r for r in new["records"] if period(r)==PERIOD and r["measures"]["available_beds_at_period_end"] is not None)
        row["measures"]["available_beds_at_period_end"]=0
        raw=json.dumps(new).encode()
        pin=sha256(raw).hexdigest()
        js=(ROOT/"web/pages.js").read_text().replace(PINS["hospital"],pin,1)
        page.route("**/web/pages.js?*",lambda route:route.fulfill(content_type="text/javascript",body=js))
        page.route("**/web/hcris-capacity/hospital.json?*",lambda route:route.fulfill(content_type="application/json",body=raw))
        page.goto(path(base,source="hospital",period=PERIOD,reported="numeric",min="0"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","1385")
        page.goto(path(base,source="hospital",period=PERIOD,reported="numeric",min="1"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","1384")
        page.goto(path(base,source="hospital",period=PERIOD,reported="missing"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","7")
        page.close()
        browser.close()
    server.shutdown()
print("HCRIS_HISTORICAL_CAPACITY_DISCOVERY_BROWSER_PASS")
