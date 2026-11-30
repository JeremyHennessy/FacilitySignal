"""Offline Chromium QA of national one-form historical available-bed discovery."""
from collections import Counter
from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import csv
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
EXPORT="Export this results page (CSV)"
FIELDS=["facility_name","ccn","state","cms_form","period_begin","period_end","cms_report_id",
        "available_beds_at_period_end","availability_status","report_url"]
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


def export_page(page,source,number,overrides=None):
    table=page.locator(RESULTS)
    ids=table.locator("tbody tr td:nth-child(3)").all_inner_texts()
    with page.expect_download() as receipt:
        page.get_by_role("button",name=EXPORT,exact=True).click()
    d=receipt.value
    assert d.suggested_filename==f"facilitysignal-historical-beds-{BY_FORM[source]}-2024-01-01_2024-12-31-page-{number}.csv"
    with d.path().open(encoding="utf-8",newline="") as f:
        reader=csv.DictReader(f)
        assert reader.fieldnames==FIELDS
        rows=list(reader)
    assert [r["cms_report_id"] for r in rows]==ids and 0<len(rows)<=25
    refs={r["report_key"]:r for r in REPORTS[source]}
    for r in rows:
        key=r["cms_report_id"];ref=refs[key]
        n=(overrides or {}).get(key,ref["measures"]["available_beds_at_period_end"])
        assert (r["ccn"],r["state"],r["period_begin"],r["period_end"])==(ref["ccn"],ref["state"],ref["period_begin"],ref["period_end"])
        assert r["cms_form"]==("CMS-2552-10" if source=="hospital" else "CMS-2540-10")
        assert r["available_beds_at_period_end"]==("" if n is None else str(n))
        assert r["availability_status"]==("not_reported" if n is None else "reported_zero" if n==0 else "reported_positive")
        parsed=urlsplit(r["report_url"])
        assert (parsed.scheme,parsed.netloc,parsed.path,parsed.query)==("https","jeremyhennessy.github.io","/FacilitySignal/","")
        assert parsed.fragment.startswith("detail?")
        assert parse_qs(parsed.fragment.split("?",1)[1])=={"source":[source],"id":[r["ccn"]],"state":[r["state"]],
            "section":["services"],"report":[key],"report_pack":[PINS[source] if not overrides else overrides["pin"]]}
    return ids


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
            expect(page.get_by_role("button",name=EXPORT)).to_have_count(0)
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
                page1=export_page(page,current,1)
                btn=page.get_by_role("button",name=EXPORT,exact=True)
                btn.scroll_into_view_if_needed()
                page.screenshot(path=str(OUT/f"{width}-{current}-page-export.png"),animations="disabled")
                page.get_by_role("link",name="Next",exact=True).click()
                expect(page.get_by_text("Page 2 of",exact=False)).to_be_visible()
                assert not set(page1)&set(export_page(page,current,2))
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
                # Combine name, exact CCN, historical minimum and jurisdiction; opening a report returns to those exact filters.
                name,ccn,report=("Mount Sinai","100034","810733") if current=="hospital" else ("Bridgeview","105402","1423372")
                form.get_by_label("State / territory").select_option("FL")
                form.get_by_label("Directory name contains").fill(name.upper())
                form.get_by_label("Exact CMS CCN").fill(ccn)
                page.get_by_role("button",name="Find matching reports").click()
                expect(page.locator(STATUS)).to_have_attribute("data-total","1")
                expect(table.locator("tbody tr td:nth-child(3)")).to_have_text(report)
                export_page(page,current,1)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                form.screenshot(path=str(OUT/f"{width}-{current}-provider-filters.png"))
                page.screenshot(path=str(OUT/f"{width}-{current}-provider-match.png"),full_page=True)
                provider_search=urlsplit(page.url).fragment
                criteria=parse_qs(provider_search.split("?",1)[1])
                assert criteria["ccn"]==[ccn] and criteria["provider_name"]==[name.upper()]
                table.locator("tbody tr").first.get_by_role("link").click()
                expect(page.locator(".historical-capacity-report")).to_have_attribute("data-report-key",report)
                same_period=page.get_by_role("link",name="Explore the same fiscal period in FL")
                expect(same_period).to_be_visible()
                assert parse_qs(same_period.get_attribute("href").split("?",1)[1])=={
                    "source":[current],"period":[PERIOD],"state":["FL"]}
                page.locator(".historical-capacity-report").screenshot(path=str(OUT/f"{width}-{current}-same-period-handoff.png"),animations="disabled")
                exact_report=urlsplit(page.url).fragment
                same_period.click()
                expect(page.locator(STATUS)).to_have_attribute("data-total",str(len(query_rows(current,state="FL"))))
                expect(page.get_by_label("Exact CMS CCN")).to_have_value("")
                expect(page.get_by_label("Minimum reported available beds")).to_have_value("")
                assert {v.split(" · ")[-1] for v in table.locator("tbody tr td:first-child small").all_inner_texts()}=={"FL"}
                page.go_back()
                expect(page.locator(".historical-capacity-report")).to_have_attribute("data-report-key",report)
                assert urlsplit(page.url).fragment==exact_report
                page.get_by_role("link",name="Back to results",exact=True).click()
                expect(page.locator(STATUS)).to_have_attribute("data-total","1")
                assert urlsplit(page.url).fragment==provider_search
                form.get_by_label("Directory name contains").fill("DO NOT MATCH FACILITY ABC987")
                page.get_by_role("button",name="Find matching reports").click()
                expect(page.locator(STATUS)).to_have_attribute("data-total","0")
                expect(page.get_by_role("button",name=EXPORT)).to_have_count(0)
                form.get_by_label("Directory name contains").fill("")
                form.get_by_label("Exact CMS CCN").fill("")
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
                export_page(page,current,1)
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

        # Literal leading zero survives lookup; a partial identifier is rejected without the historical pack.
        for extra in ("&ccn=60071","&ccn=060071&ccn=060072","&ccn=AA%C3%9FAA","&provider_name=x%0Ay","&provider_name=x&provider_name=y"):
            page.goto(path(base,source="hospital",period=PERIOD)+extra)
            expect(page.locator(STATUS)).to_contain_text("Invalid historical search filters")
            expect(page.locator(RESULTS)).to_have_count(0)
        assert not hits
        page.goto(path(base,source="hospital",period=PERIOD,ccn="060071",state="CO"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","1")
        expect(page.locator(RESULTS+" tbody tr td:nth-child(3)")).to_have_text("799329")
        page.goto(path(base,source="hospital",period=PERIOD,ccn="060071",state="TX"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","0")
        expect(page.get_by_role("button",name=EXPORT)).to_have_count(0)
        page.goto(path(base,source="hospital",period=PERIOD,state="NY",provider_name="hospital"))
        expect(page.locator(STATUS)).to_have_attribute("data-evidence","ready")
        page.get_by_role("link",name="Next",exact=True).click()
        expect(page.get_by_text("Page 2 of",exact=False)).to_be_visible()
        assert parse_qs(urlsplit(page.url).fragment.split("?",1)[1])["provider_name"]==["hospital"]
        assert all("hospital" in n.lower() for n in page.locator(RESULTS+" tbody tr a").all_inner_texts())

        outlier=next(r for r in REPORTS["nursing"] if r["report_key"]=="1441208")
        assert period(outlier)==PERIOD and outlier["state"]=="IL" and outlier["measures"]["available_beds_at_period_end"]==29111
        page.goto(path(base,source="nursing",period=PERIOD,state="IL",reported="numeric",min="29111"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","1")
        expect(page.locator(RESULTS+" tbody tr td:nth-child(2)")).to_have_text("29,111")
        expect(page.locator(RESULTS+" tbody tr td:nth-child(3)")).to_have_text("1441208")

        # Actual published report with no same-state different-provider peer for its literal period.
        state_counts=Counter((r["state"],period(r)) for r in REPORTS["hospital"])
        alone=next(r for r in REPORTS["hospital"] if state_counts[(r["state"],period(r))]==1)
        direct={"source":"hospital","id":alone["ccn"],"state":alone["state"],"section":"services","report":alone["report_key"]}
        page.goto(base+"#detail?"+urlencode(direct))
        expect(page.locator(".historical-capacity-report")).to_have_attribute("data-report-key",alone["report_key"])
        expect(page.locator(".historical-period-context")).to_have_count(0)
        page.goto(base+"#detail?"+urlencode({**direct,"report":"99999999999999999999"}))
        expect(page.locator(".historical-capacity-profile")).to_have_attribute("data-evidence","unlinked")
        expect(page.locator(".historical-period-context")).to_have_count(0)

        singleton=next(key for key,count in Counter(period(r) for r in REPORTS["hospital"]).items() if count==1)
        page.goto(path(base,source="hospital",period=singleton))
        expect(page.locator(STATUS)).to_have_attribute("data-evidence","no-period")
        expect(page.locator(RESULTS)).to_have_count(0)
        page.goto(path(base,source="hospital",period=PERIOD,min="1000000"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","0")
        expect(page.locator(RESULTS)).to_have_count(0)
        expect(page.get_by_role("button",name=EXPORT)).to_have_count(0)
        page.route("**/web/hcris-capacity/hospital.json?*",lambda route:route.fulfill(status=200,body="{}"))
        page.goto(path(base,source="hospital",period=PERIOD))
        expect(page.locator(STATUS)).to_have_attribute("data-evidence","unavailable")
        expect(page.locator(RESULTS)).to_have_count(0)
        expect(page.get_by_role("button",name=EXPORT)).to_have_count(0)
        page.close()

        # Explicit synthetic zero is not equivalent to unreported. No synthetic data is saved.
        page=browser.new_page(viewport={"width":390,"height":900})
        new=json.loads((ROOT/PACKS["hospital"]).read_bytes())
        row=next(r for r in new["records"] if r["report_key"]=="812119")
        assert period(row)==PERIOD and row["measures"]["available_beds_at_period_end"]>0
        row["measures"]["available_beds_at_period_end"]=0
        raw=json.dumps(new).encode()
        pin=sha256(raw).hexdigest()
        js=(ROOT/"web/pages.js").read_text().replace(PINS["hospital"],pin,1)
        page.route("**/web/pages.js?*",lambda route:route.fulfill(content_type="text/javascript",body=js))
        page.route("**/web/hcris-capacity/hospital.json?*",lambda route:route.fulfill(content_type="application/json",body=raw))
        page.goto(path(base,source="hospital",period=PERIOD,reported="numeric",min="0"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","1385")
        assert "812119" in export_page(page,"hospital",1,{"812119":0,"pin":pin})
        page.goto(path(base,source="hospital",period=PERIOD,reported="numeric",min="1"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","1384")
        page.goto(path(base,source="hospital",period=PERIOD,reported="missing"))
        expect(page.locator(STATUS)).to_have_attribute("data-total","7")
        page.close()

        # A same-state peer's conflicting history with an otherwise valid pack envelope holds only the optional link.
        page=browser.new_page(viewport={"width":390,"height":900})
        new=json.loads((ROOT/PACKS["hospital"]).read_bytes())
        peers=[r for r in new["records"] if r["ccn"]=="101314" and r["state"]=="FL"]
        assert len(peers)==2
        peers[1].update(period_begin=peers[0]["period_begin"],period_end=peers[0]["period_end"])
        raw=json.dumps(new).encode()
        pin=sha256(raw).hexdigest()
        js=(ROOT/"web/pages.js").read_text().replace(PINS["hospital"],pin,1)
        page.route("**/web/pages.js?*",lambda route:route.fulfill(content_type="text/javascript",body=js))
        page.route("**/web/hcris-capacity/hospital.json?*",lambda route:route.fulfill(content_type="application/json",body=raw))
        page.goto(base+"#detail?"+urlencode({"source":"hospital","id":"100034","state":"FL","section":"services","report":"810733"}))
        expect(page.locator(".historical-capacity-report")).to_have_attribute("data-report-key","810733")
        expect(page.locator(".historical-period-context")).to_have_count(0)
        page.close()
        browser.close()
    server.shutdown()
print("HCRIS_HISTORICAL_CAPACITY_DISCOVERY_BROWSER_PASS")
