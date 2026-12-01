"""Greenfield candidate acceptance: real pinned public data and independent UI."""
import hashlib,json,os,subprocess,time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/"greenfield-product-evidence";OUT.mkdir(exist_ok=True)
BASE="http://127.0.0.1:8120/product/"
server=subprocess.Popen(["python","-m","http.server","8120","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
try:
    for _ in range(100):
        try:
            with urlopen(BASE,timeout=2):break
        except OSError:time.sleep(.1)
    else:raise RuntimeError("HTTP unavailable")
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (390,768,1024,1440):
            ctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            def ready(view):
                page.locator(f'main[data-ready="{view}"]').wait_for(timeout=30000)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            def capture(view):
                page.screenshot(path=str(OUT/f"{width}-{view}.png"),animations="disabled")
            page.goto(BASE);ready("landscape")
            assert page.get_by_text("48,004",exact=True).count()==2
            assert page.locator("svg.map path").count()==56
            capture("landscape")
            page.locator('select[name=state]').select_option("AZ");ready("landscape")
            assert page.locator(".map-side .count").inner_text()=="810"
            page.get_by_role("link",name="Investigate AZ").click();ready("directory")
            assert page.get_by_text("810 matching source records").count()==1
            page.locator('select[name=source]').select_option("hospital")
            page.get_by_role("button",name="Search",exact=True).click();ready("directory")
            assert page.get_by_text("108 matching source records").count()==1
            capture("directory")
            page.goto(BASE+"#directory?source=hospital&institutional_field=emergency_services&institutional_value=reported_yes")
            ready("directory")
            assert page.get_by_text("4,501 matching source records",exact=True).count()==1
            capture("advanced-evidence")
            page.goto(BASE+"#directory?source=nursing&fire=1")
            ready("directory")
            assert page.get_by_text("13,909 matching source records",exact=True).count()==1
            page.locator("tbody a").first.click();ready("facility")
            assert page.get_by_role("heading",name="Historical fire citation evidence").count()==1
            assert page.get_by_role("heading",name="Historical FY2024 cost-report capacity").count()==1
            capture("historical-dossier")
            page.goto(BASE+"#directory?source=hospital&state=AZ");ready("directory")
            page.locator('tbody a').first.click();ready("facility");capture("facility")
            assert page.get_by_role("heading",name="Historical FY2024 cost-report capacity").count()==1
            page.get_by_role("button",name="Save to portfolio").click()
            page.get_by_role("link",name="Portfolio",exact=True).click();ready("portfolio")
            assert page.get_by_text("1 saved records").count()==1
            capture("portfolio")
            page.goto(BASE+"#organizations?id=507&state=AZ");ready("organizations")
            assert page.get_by_text("40 matching source records").count()==1
            page.get_by_role("button",name="Save matching members").click()
            page.get_by_role("link",name="Portfolio",exact=True).click();ready("portfolio")
            assert page.get_by_text("41 saved records").count()==1
            page.locator('tbody input[type=checkbox]').nth(0).check()
            page.locator('tbody input[type=checkbox]').nth(1).check()
            page.get_by_role("button",name="Compare selected").click();ready("compare");capture("compare")
            page.goto(BASE+"#directory?source=nursing&min=100&reported=known&sort=capacity_desc");ready("directory")
            data=json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"]
            expected=[r for r in data if str(r["capacity"]).strip().isdigit() and int(r["capacity"])>=100]
            assert page.get_by_text(f"{len(expected):,} matching source records",exact=True).count()==1
            page.goto(BASE+"#directory?source=hospital&min=1");ready("error")
            assert page.get_by_text("Choose one capacity-qualified category",exact=False).count()==1
            page.goto(BASE+"#evidence");ready("evidence");capture("evidence")
            page.route("**/web/public-directory/hospital.json?*",lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("evidence")
            page.goto(BASE+"#directory?source=hospital");ready("error")
            assert page.get_by_text("Source edition changed",exact=False).count()==1
            assert not errors,errors
            ctx.close()
        b.close()
    (OUT/"report.json").write_text(json.dumps({"widths":[390,768,1024,1440],"scope":"isolated greenfield candidate; not production","status":"PASS"},indent=2))
finally:server.terminate();server.wait(timeout=5)
