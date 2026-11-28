"""Exercise same-form, same-period historical comparison from actual public Pages assets."""
from collections import defaultdict
from functools import partial
from itertools import combinations
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "historical-capacity-comparison"
OUT.mkdir(exist_ok=True)
ASSETS = {p: sha256((ROOT/p).read_bytes()).hexdigest() for p in ("index.html","web/pages.js","web/pages.css")}
FORMS = {"hospital":"hospital", "snf":"nursing"}
RELEASES = {"hospital":"2026-11-12", "nursing":"2026-10-28"}
FILES = {f:f"web/hcris-capacity/{f}.json" for f in FORMS}
SHAS = {f:sha256((ROOT/p).read_bytes()).hexdigest() for f,p in FILES.items()}
RECORDS = {}
DIRECTORY = {}
COMMON = ("2024-01-01", "2024-12-31")


def key(x):
    return x["ccn"], x["state"]


for form,source in FORMS.items():
    directory = json.loads((ROOT/f"web/public-directory/{source}.json").read_bytes())["records"]
    DIRECTORY[form] = {key(x): x for x in directory}
    periods = defaultdict(dict)
    for row in json.loads((ROOT/FILES[form]).read_bytes())["records"]:
        periods[key(row)][row["period_begin"], row["period_end"]] = row
    RECORDS[form] = periods


def pair(form):
    pool = RECORDS[form]
    yes = next(k for k,v in pool.items() if set(v)=={COMMON} and v[COMMON]["measures"]["available_beds_at_period_end"] is not None)
    missing = next(k for k,v in pool.items() if set(v)=={COMMON} and v[COMMON]["measures"]["available_beds_at_period_end"] is None)
    return [(form, DIRECTORY[form][k]) for k in (yes,missing)]


def profile_url(base, entry):
    f,r=entry
    return base+"#detail?"+urlencode({"source":FORMS[f],"state":r["state"],"id":r["ccn"]})


def seed(page, base, selections):
    records=[{"source":FORMS[f],"name":r["name"],"state":r["state"],"ccn":r["ccn"],"release":RELEASES[FORMS[f]]}
             for f,r in selections]
    page.goto(base+"#overview")
    page.evaluate("(r)=>localStorage.setItem('facilitysignal.public.portfolio.v1', JSON.stringify(r))",records)


def compare(page, base, count=2, navigate=True):
    if navigate:
        page.goto(base+"#saved-portfolio")
    checks=page.locator(".portfolio-provider-cell input")
    expect(checks).to_have_count(count)
    for i in range(count):
        checks.nth(i).check()
    page.get_by_role("button",name=f"Compare selected ({count} / 4)").click()
    expect(page.locator(".comparison-table")).to_have_attribute("data-records",str(count))


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=str(ROOT))) as server:
    Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as w:
        browser=w.chromium.launch(headless=True,args=["--no-sandbox"])
        for width,form in ((w,f) for w in (390,768,1024,1440) for f in FORMS):
            page=browser.new_page(viewport={"width":width,"height":900})
            requested, responses, errors=[],[],[]
            page.on("request",lambda r:requested.append(r.url))
            page.on("response",lambda r:responses.append(r))
            page.on("pageerror",lambda e:errors.append(str(e)))
            partners=pair(form)
            route_base=base+("?utm_source=chatgpt.com" if form=="snf" else "")
            page.goto(route_base+"#overview")
            expect(page.get_by_role("heading",name="National overview",exact=True)).to_be_visible()
            for path,digest in ASSETS.items():
                served=route_base if path=="index.html" else base+path+"?v="+digest[:16]
                matching=[r for r in responses if r.url==served and r.ok]
                assert matching and sha256(matching[-1].body()).hexdigest()==digest, path+" exact cold response"
            page.evaluate("localStorage.removeItem('facilitysignal.public.portfolio.v1')")
            for x in partners:
                page.goto(profile_url(route_base,x))
                page.get_by_role("button",name="Save to research portfolio").click()
            page.get_by_role("link",name="Open saved portfolio").click()
            requested.clear()
            compare(page,base,navigate=False)
            panel=page.locator(f'.historical-capacity-comparison[data-form="{form}"]')
            assert not any("/hcris-capacity/" in u for u in requested)
            assert panel.locator("summary").is_visible()
            with page.expect_response(lambda r:r.url==base+FILES[form]+"?v="+SHAS[form][:16]) as exact:
                panel.locator("summary").click()
            expect(panel).to_have_attribute("data-evidence","qualified")
            assert sha256(exact.value.body()).hexdigest()==SHAS[form]
            expect(panel.get_by_text("Exact fiscal period: 2024-01-01 to 2024-12-31")).to_be_visible()
            assert panel.locator(".detail-grid dd span").all_inner_texts()==[
                f"{RECORDS[form][key(partners[0][1])][COMMON]['measures']['available_beds_at_period_end']:,} available beds",
                "Available beds not reported"]
            assert panel.locator('[data-state="reported-positive"]').count()==1 and panel.locator('[data-state="not-reported"]').count()==1
            assert panel.get_by_role("link",name="Official CMS cost-report data").get_attribute("href").startswith("https://data.cms.gov/")
            assert panel.get_by_role("link",name="Source qualification run 45872218782").count()==1
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            assert panel.evaluate("(p)=>p.scrollWidth<=p.clientWidth+1")
            panel.screenshot(path=str(OUT/f"{width}-{form}-candidate-panel.png"))
            page.screenshot(path=str(OUT/f"{width}-{form}-candidate-full.png"),full_page=True)
            # Warm reload must still leave the historical resource lazy and use exact assets.
            requested.clear()
            responses.clear()
            page.reload()
            expect(page.locator(".comparison-table")).to_have_attribute("data-records","2")
            expect(panel.locator("summary")).to_be_visible()
            assert not any("/hcris-capacity/" in u for u in requested)
            for path,attribute in (("web/pages.js","src"),("web/pages.css","href")):
                tag="script" if attribute=="src" else "link"
                assert page.locator(f'{tag}[{attribute}="{path}?v={ASSETS[path][:16]}"]').count()==1
            panel.locator("summary").click()
            expect(panel).to_have_attribute("data-evidence","qualified")
            panel.locator(".detail-grid dt a").first.click()
            expect(page.locator(".historical-capacity-profile")).to_have_attribute("data-evidence","qualified")
            page.go_back()
            expect(page.locator(".comparison-table")).to_have_attribute("data-records","2")
            assert not errors
            page.close()

        page=browser.new_page(viewport={"width":390,"height":900})
        hits=[]
        page.on("request",lambda r:hits.append(r.url) if "/hcris-capacity/" in r.url else None)
        h1=pair("hospital")[0]
        n1=pair("snf")[0]
        seed(page,base,[h1,n1])
        compare(page,base)
        expect(page.locator(".historical-capacity-comparison")).to_have_count(0)
        assert not hits

        # A mixed portfolio can render two panels, never merge forms.
        seed(page,base,pair("hospital")+pair("snf"))
        compare(page,base,count=4)
        for index,form in enumerate(FORMS,1):
            panel=page.locator(f'.historical-capacity-comparison[data-form="{form}"]')
            panel.locator("summary").click()
            expect(panel).to_have_attribute("data-evidence","qualified")
            assert panel.locator(".detail-grid dd").count()==2
            assert len(hits)==index and "/"+form+".json?v=" in hits[-1]

        # Actual published multi-period pair exercises the shared-period selector.
        hospital=RECORDS["hospital"]
        multi=next((a,b,set(hospital[a])&set(hospital[b])) for a,b in combinations((k for k,v in hospital.items() if len(v)>1),2)
                   if len(set(hospital[a])&set(hospital[b]))>=2)
        seed(page,base,[("hospital",DIRECTORY["hospital"][k]) for k in multi[:2]])
        compare(page,base)
        panel=page.locator(".historical-capacity-comparison")
        panel.locator("summary").click()
        expect(panel).to_have_attribute("data-evidence","qualified")
        period=panel.get_by_role("combobox",name="Shared fiscal period")
        assert set(period.locator("option").evaluate_all("(els)=>els.map(o=>o.value)"))=={" / ".join(key) for key in multi[2]}
        oldest=min(multi[2])
        period.select_option(" / ".join(oldest))
        expect(panel.get_by_text("Exact fiscal period: "+" to ".join(oldest),exact=True)).to_be_visible()
        assert [x.replace("CMS report ","") for x in panel.locator(".detail-grid small").all_inner_texts()]==[hospital[k][oldest]["report_key"] for k in multi[:2]]

        other=next(k for k,dates in RECORDS["hospital"].items() if COMMON not in dates)
        unknown=next(k for k in DIRECTORY["hospital"] if k not in RECORDS["hospital"])
        for control,outcome in ((other,"no-common-period"),(unknown,"unlinked")):
            seed(page,base,[h1,("hospital",DIRECTORY["hospital"][control])])
            compare(page,base)
            panel=page.locator(".historical-capacity-comparison")
            panel.locator("summary").click()
            expect(panel).to_have_attribute("data-evidence",outcome)
            expect(panel.locator(".detail-grid")).to_have_count(0)

        wrong=dict(h1[1],state="AK" if h1[1]["state"]!="AK" else "NY")
        seed(page,base,[("hospital",wrong),pair("hospital")[1]])
        compare(page,base)
        n=len(hits)
        panel.locator("summary").click()
        expect(panel).to_have_attribute("data-evidence","unavailable")
        assert len(hits)==n

        seed(page,base,pair("hospital"))
        page.route("**/web/hcris-capacity/hospital.json?*",lambda route:route.fulfill(status=200,body="{}"))
        compare(page,base)
        panel.locator("summary").click()
        expect(panel).to_have_attribute("data-evidence","unavailable")
        expect(panel.locator(".detail-grid")).to_have_count(0)
        expect(page.locator(".comparison-table")).to_have_attribute("data-records","2")
        page.close()

        # The exact release contains no reported zero; inject a synthetic pin/pack
        # only in one in-memory browser context to exercise explicit-zero display.
        page=browser.new_page(viewport={"width":390,"height":900})
        fixture=json.loads((ROOT/FILES["hospital"]).read_bytes())
        for row in fixture["records"]:
            if key(row)==key(h1[1]) and (row["period_begin"],row["period_end"])==COMMON:
                row["measures"]["available_beds_at_period_end"]=0
        raw=json.dumps(fixture).encode()
        fake=sha256(raw).hexdigest()
        js=(ROOT/"web/pages.js").read_text().replace(SHAS["hospital"],fake,1)
        page.route("**/web/pages.js?*",lambda route:route.fulfill(content_type="text/javascript",body=js))
        page.route("**/web/hcris-capacity/hospital.json?*",lambda route:route.fulfill(content_type="application/json",body=raw))
        seed(page,base,pair("hospital"))
        compare(page,base)
        panel=page.locator(".historical-capacity-comparison")
        panel.locator("summary").click()
        expect(panel.locator('[data-state="reported-zero"] dd span')).to_have_text("0 available beds")
        assert panel.locator('[data-state="not-reported"]').count()==1
        page.close()
        browser.close()
    server.shutdown()
print("HCRIS_SAME_PERIOD_COMPARISON_BROWSER_PASS")
