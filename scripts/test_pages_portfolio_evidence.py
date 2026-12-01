"""Portfolio evidence report: exact scope, historical missingness and CSV."""
import csv,json,os,subprocess,time
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import urlopen
from playwright.sync_api import sync_playwright,expect

ROOT=Path(__file__).resolve().parents[1]
URL="http://127.0.0.1:8099/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"portfolio-evidence-report"
OUT.mkdir(exist_ok=True)
KEY="facilitysignal.public.portfolio.v1"
def load(key):return json.loads((ROOT/f"web/public-directory/{key}.json").read_text())
nursing,dialysis,health,fire=map(load,("nursing","dialysis","nursing-health","nursing-fire"))
def identity(r):return r["state"],r["ccn"]
h={identity(r):r["citation_rows"] for r in health["records"]}
f={identity(r):r["citation_rows"] for r in fire["records"]}
matched=next(r for r in nursing["records"] if r["state"]=="NY" and identity(r) in h and identity(r) in f)
unknown=next(r for r in nursing["records"] if r["state"]=="NY" and identity(r) not in f)
dial=next(r for r in dialysis["records"] if r["state"]=="TX")
def saved(pack,r):return {"source":pack["source"],"state":r["state"],"ccn":r["ccn"],"name":r["name"],"release":pack["release"]}
records=[saved(nursing,matched),saved(nursing,unknown),saved(dialysis,dial)]
server=subprocess.Popen(["python","-m","http.server","8099","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urlopen(URL,timeout=2):break
        except OSError:time.sleep(.1)
    else:raise RuntimeError("local server unavailable")
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            ctx=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=ctx.new_page();errors=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(URL+"#saved-portfolio")
            page.locator(".portfolio-count").wait_for()
            page.evaluate("([key,rows])=>localStorage.setItem(key,JSON.stringify(rows))",[KEY,records])
            page.reload()
            expect(page.locator(".portfolio-count")).to_contain_text("3 saved source records")
            page.get_by_role("link",name="Investigate portfolio evidence").click()
            expect(page.locator(".portfolio-evidence-status")).to_contain_text("3 of 3 exact published source records resolved")
            assert page.locator(".portfolio-evidence-records tbody tr").count()==3
            assert page.locator(".portfolio-evidence-summary tbody tr").count()==2
            assert page.locator(".portfolio-evidence-geography tbody tr").count()==2
            expect(page.locator(".portfolio-evidence-citations tbody tr").nth(1)).to_contain_text("1 of 2")
            assert page.locator(".portfolio-evidence-records tbody tr").nth(1).locator("td").nth(6).inner_text()=="No matching record"
            with page.expect_download() as dl:page.get_by_role("button",name="Export portfolio evidence CSV").click()
            assert dl.value.suggested_filename=="facilitysignal-portfolio-evidence.csv"
            with open(dl.value.path(),newline="",encoding="utf-8") as file:rows=list(csv.DictReader(file))
            assert [r["CCN"] for r in rows]==[r["ccn"] for r in records]
            assert rows[0]["Health citation rows"]==str(h[identity(matched)])
            assert rows[0]["Fire citation rows"]==str(f[identity(matched)])
            assert rows[1]["Fire citation rows"]=="" and rows[1]["Fire evidence"]=="No matching record"
            assert rows[2]["Fire evidence"]=="Not applicable" and rows[2]["Fire citation rows"]==""
            assert rows[2]["Capacity unit"]=="Dialysis stations" and rows[0]["Capacity unit"]=="Certified beds"
            assert all("no unique property" in r["Evidence scope"] and "#detail?" in r["Facility profile"] for r in rows)
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            record_table=page.locator(".portfolio-evidence-records")
            assert record_table.locator("table").evaluate("t => t.getBoundingClientRect().width")>=998
            assert record_table.locator("thead th:nth-child(2)").evaluate("t => t.getBoundingClientRect().width")>=96
            assert record_table.locator("thead th:nth-child(6)").evaluate("t => getComputedStyle(t).overflowWrap")=="normal"
            page.screenshot(path=str(OUT/f"{width}-report.png"),full_page=True,animations="disabled")
            record_table.evaluate("t => t.scrollLeft=t.scrollWidth")
            record_table.screenshot(path=str(OUT/f"{width}-records-right.png"))
            record_table.evaluate("t => t.scrollLeft=0")
            page.locator(".portfolio-evidence-summary").screenshot(path=str(OUT/f"{width}-summary.png"))
            page.locator(".portfolio-evidence-records").screenshot(path=str(OUT/f"{width}-records.png"))
            original=urlsplit(page.url).fragment
            page.locator(".portfolio-evidence-records tbody tr a").first.click()
            page.get_by_role("link",name="Back to results").click()
            page.locator(".portfolio-evidence-status").wait_for()
            assert urlsplit(page.url).fragment==original
            page.get_by_role("link",name="Back to saved portfolio").click()
            page.locator("select[name=source]").select_option("nursing")
            page.locator("select[name=state]").select_option("NY")
            page.get_by_role("button",name="Filter",exact=True).click()
            page.get_by_role("link",name="Investigate portfolio evidence").click()
            expect(page.locator(".portfolio-evidence-status")).to_contain_text("2 of 2")
            assert page.locator(".portfolio-evidence-records tbody tr").count()==2
            page.get_by_role("link",name="Back to saved portfolio").click()
            assert page.locator("select[name=source]").input_value()=="nursing" and page.locator("select[name=state]").input_value()=="NY"
            assert not errors,errors
            ctx.close()
        ctx=browser.new_context(accept_downloads=True);page=ctx.new_page()
        page.goto(URL);page.locator(".home-discovery-form").wait_for()
        page.evaluate("([key,rows])=>localStorage.setItem(key,JSON.stringify(rows))",[KEY,records])
        page.route("**/web/public-directory/nursing-fire.json",lambda r:r.fulfill(status=503,body="unavailable"))
        page.goto(URL+"#portfolio-evidence?source=nursing&state=NY")
        page.locator(".portfolio-evidence-status").wait_for()
        assert all(x=="Source unavailable" for x in page.locator(".portfolio-evidence-records tbody tr td:nth-child(7)").all_inner_texts())
        with page.expect_download() as dl:page.get_by_role("button",name="Export portfolio evidence CSV").click()
        with open(dl.value.path(),newline="",encoding="utf-8") as file:rows=list(csv.DictReader(file))
        assert len(rows)==2 and all(r["Fire citation rows"]=="" and r["Fire evidence"]=="Source unavailable" for r in rows)
        page.goto(URL+"#portfolio-evidence?state=XX")
        page.get_by_text("Portfolio unavailable or invalid filter",exact=False).wait_for()
        assert page.get_by_role("button",name="Export portfolio evidence CSV").count()==0
        ctx.close();browser.close()
    print("PORTFOLIO_EVIDENCE_REPORT_BROWSER_PASS",flush=True)
finally:
    server.terminate();server.wait(timeout=5)
