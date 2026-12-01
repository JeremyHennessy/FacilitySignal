"""Exercise exact CMS chain membership research on actual public records."""
import argparse,csv,hashlib,io,json,os,subprocess,time
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import urlopen
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument("--live",action="store_true");args=parser.parse_args()
URL="https://jeremyhennessy.github.io/FacilitySignal/" if args.live else "http://127.0.0.1:8106/"
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/("chain-live-evidence" if args.live else "chain-browser-evidence");OUT.mkdir(exist_ok=True)
ASSETS=("index.html","web/pages.js","web/pages.css","web/nursing-chain-evidence.json","web/public-directory/nursing.json")
HASHES={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in ASSETS}
pack=json.loads((ROOT/"web/nursing-chain-evidence.json").read_text())
directory=json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"]
by={(r["ccn"],r["state"]):r for r in directory}
groups={r[0]:(r[1],r[2]) for r in pack["groups"]}
membership={(c,s):cid for c,s,cid in pack["members"]}
group=max(groups,key=lambda cid:groups[cid][1])
members=[by[k] for k,cid in membership.items() if cid==group]
state=next(s for s in sorted({r["state"] for r in members}) if 25<sum(r["state"]==s for r in members)<=100)
expected=[r for r in members if r["state"]==state]
fixture=expected[0];unknown=next(by[k] for k,cid in membership.items() if cid is None)
def profile(r):
    return "#detail?"+urlencode({"source":"nursing","id":r["ccn"],"state":r["state"]})
def scope(page,n):
    loc=page.locator(".chain-explorer[data-ready=true]");loc.wait_for(timeout=30000)
    assert loc.locator(".chain-status").get_attribute("data-total")==str(n)
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    return loc
def entry(browser,query):
    origin=URL+query+"#nursing-portfolios?"+urlencode({"chain":group,"chain_state":state})
    for attempt in range(30 if args.live else 1):
        ctx=browser.new_context(viewport={"width":1440,"height":900});page=ctx.new_page()
        responses=[];page.on("response",lambda r:responses.append(r))
        try:
            for reload in (False,True):
                responses.clear()
                res=page.reload(wait_until="load") if reload else page.goto(origin,wait_until="load",timeout=30000)
                assert res and res.status==200 and hashlib.sha256(res.body()).hexdigest()==HASHES["index.html"],"stale chain entry point"
                loc=scope(page,len(expected));assert loc.locator(".chain-portfolio-handoff").count()==1
                for path in ASSETS[1:]:
                    version=URL+path+"?v="+HASHES[path][:16]
                    seen=[r for r in responses if r.url==version]
                    assert seen and hashlib.sha256(seen[-1].body()).hexdigest()==HASHES[path],"stale chain asset "+path
            return {"url":URL+query,"warm_reload":True,"browser_asset_sha256":HASHES}
        except Exception:
            if not args.live or attempt==29:raise
            time.sleep(5)
        finally:ctx.close()

server=None
try:
    if not args.live:
        server=subprocess.Popen(["python","-m","http.server","8106","--bind","127.0.0.1"],cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                with urlopen(URL,timeout=2):break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("HTTP unavailable")
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,args=["--no-sandbox"])
        entries=[entry(b,q) for q in ("","?utm_source=chatgpt.com")]
        for width in (390,768,1024,1440):
            ctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            page.goto(URL+"#nursing-portfolios")
            loc=scope(page,612)
            assert loc.locator(".chain-groups tbody tr").count()==25
            if width<=720:
                assert loc.locator(".chain-scroll-hint").is_visible()
                assert loc.locator(".chain-groups").evaluate("(e)=>{const frame=e.getBoundingClientRect(),row=e.querySelector(\"tbody tr\"),a=row.cells[0].getBoundingClientRect(),b=row.cells[1].getBoundingClientRect();return a.left>=frame.left-2&&b.right<=frame.right+2&&b.width>=95}"),"Matching group counts clipped on mobile"
            loc.screenshot(path=str(OUT/f"{width}-group-directory.png"))
            loc.locator("input[name=chain_q]").fill(groups[group][0])
            loc.get_by_role("button",name="Find groups").click()
            loc=scope(page,sum(name.lower().find(groups[group][0].lower())>=0 for name,_ in groups.values()))
            loc.locator(".chain-groups").get_by_role("link",name=groups[group][0],exact=True).click()
            loc=scope(page,len(members))
            assert loc.locator(".chain-members tbody tr").count()==min(25,len(members))
            assert len(members)>100
            loc.get_by_role("button",name="Save matching members to portfolio").click()
            assert "Portfolio limit reached" in loc.locator(".chain-portfolio-status").inner_text()
            assert page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')") is None
            loc.locator("select[name=chain_state]").select_option(state)
            loc.get_by_role("button",name="Filter members").click()
            loc=scope(page,len(expected))
            assert 25<len(expected)<=100 and loc.locator(".chain-members tbody tr").count()==25
            actual=loc.locator(".metrics .metric strong").all_inner_texts()
            known=[int(r["capacity"]) for r in expected if str(r["capacity"]).strip().isdigit()]
            assert actual==[f"{len(members):,}",f"{len(expected):,}",f"{sum(known):,}" if known else "—","1"],actual
            if width<=720:
                assert loc.locator(".chain-scroll-hint").is_visible()
                assert loc.locator(".chain-members").evaluate("(e)=>{const frame=e.getBoundingClientRect(),row=e.querySelector(\"tbody tr\"),a=row.cells[0].getBoundingClientRect(),b=row.cells[1].getBoundingClientRect();return a.left>=frame.left-2&&b.right<=frame.right+2&&b.width>=95}"),"Member bed capacity clipped on mobile"
            loc.screenshot(path=str(OUT/f"{width}-group-detail.png"))
            with page.expect_download() as dl:loc.get_by_role("button",name="Export matching members (CSV)").click()
            records=list(csv.DictReader(io.StringIO(dl.value.path().read_text())))
            assert {(r["ccn"],r["state"]) for r in records}=={(r["ccn"],r["state"]) for r in expected}
            assert all(r["cms_chain_id"]==group and r["release"]==pack["release"] for r in records)
            origin=urlsplit(page.url).fragment
            handoff=loc.locator(".chain-portfolio-handoff")
            key="facilitysignal.public.portfolio.v1"
            assert handoff.is_visible()
            handoff.screenshot(path=str(OUT/f"{width}-chain-portfolio-handoff.png"))
            save=handoff.get_by_role("button",name="Save matching members to portfolio")
            page.evaluate("(k)=>localStorage.setItem(k,'invalid JSON')",key)
            save.click()
            assert "Unable to save" in handoff.locator(".chain-portfolio-status").inner_text()
            assert page.evaluate("(k)=>localStorage.getItem(k)",key)=="invalid JSON"
            page.evaluate("(k)=>localStorage.removeItem(k)",key)
            expected_keys={(r["ccn"],r["state"]) for r in expected}
            filler=[{"source":"nursing","state":r["state"],"ccn":r["ccn"],"name":r["name"],"release":pack["release"]} for r in directory if (r["ccn"],r["state"]) not in expected_keys][:100]
            assert len(filler)==100
            page.evaluate("([k,rows])=>localStorage.setItem(k,JSON.stringify(rows))",[key,filler])
            save.click()
            assert "Portfolio limit reached" in handoff.locator(".chain-portfolio-status").inner_text()
            assert page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))",key)==filler
            page.evaluate("(k)=>localStorage.removeItem(k)",key)
            save.click()
            assert f"{len(expected):,} new records saved" in handoff.locator(".chain-portfolio-status").inner_text()
            saved=page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))",key)
            assert len(saved)==len(expected) and {(r["ccn"],r["state"]) for r in saved}==expected_keys
            assert all(r["source"]=="nursing" and r["release"]==pack["release"] for r in saved)
            save.click()
            assert "0 new records saved" in handoff.locator(".chain-portfolio-status").inner_text()
            assert page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))",key)==saved
            handoff.screenshot(path=str(OUT/f"{width}-chain-portfolio-saved.png"))
            loc.get_by_role("link",name="Next groups or members").click()
            loc=scope(page,len(expected))
            assert loc.locator(".chain-members tbody tr").count()==len(expected)-25
            loc.get_by_role("button",name="Save matching members to portfolio").click()
            assert "0 new records saved" in loc.locator(".chain-portfolio-status").inner_text()
            assert page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))",key)==saved
            loc.get_by_role("link",name="First page").click()
            loc=scope(page,len(expected));handoff=loc.locator(".chain-portfolio-handoff")
            # The explicit First page link may encode chain_page=1; capture the actual origin.
            origin=urlsplit(page.url).fragment
            handoff.get_by_role("link",name="Open saved portfolio").click()
            page.locator(".portfolio-results").wait_for()
            assert page.locator(".portfolio-results tbody tr").count()==len(expected)
            link=page.get_by_role("link",name="Return to CMS group research")
            assert link.get_attribute("href")=="#"+origin
            link.click()
            loc=scope(page,len(expected))
            loc.locator(".chain-members tbody tr a").first.click()
            prof=page.locator(".nursing-chain-profile[data-evidence=assigned]");prof.wait_for(timeout=30000)
            assert prof.get_by_role("link",name=groups[group][0],exact=True).count()==1
            prof.screenshot(path=str(OUT/f"{width}-member-profile.png"))
            assert page.get_by_role("link",name="Back to results").get_attribute("href")=="#"+origin
            page.get_by_role("link",name="Back to results").click();scope(page,len(expected))
            page.goto(URL+profile(unknown))
            page.locator(".nursing-chain-profile[data-evidence=unassigned]").wait_for()
            assert page.get_by_text("does not establish that the facility is independent",exact=False).count()==1
            page.goto(URL+"#nursing-portfolios?chain_q=NO_SUCH_GROUP_ZZZZZ")
            scope(page,0)
            page.route("**/web/nursing-chain-evidence.json?*",lambda route:route.fulfill(status=200,content_type="application/json",body='{}'))
            page.goto(URL+"#nursing-portfolios?chain="+group)
            page.locator(".chain-explorer[data-ready=false] .error").wait_for()
            assert page.locator(".chain-members").count()==0
            assert page.locator(".chain-portfolio-handoff").count()==0
            page.goto(URL+profile(fixture))
            page.locator(".nursing-chain-profile[data-evidence=unavailable]").wait_for()
            assert not errors,errors
            ctx.close()
        b.close()
    report={"mode":"ordinary_live" if args.live else "candidate","entry_checks":entries,"viewport_widths":[390,768,1024,1440],"exact_fixture_records":len(expected),"all_page_scope":True,"duplicate_invalid_storage_limit_unavailable_pack_return":True}
    (OUT/"report.json").write_text(json.dumps(report,indent=2))
    print("NURSING_CHAIN_BROWSER_PASS",json.dumps(report,sort_keys=True),flush=True)
finally:
    if server:server.terminate();server.wait(timeout=5)
