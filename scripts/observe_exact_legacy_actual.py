"""Only observe the existing exact legacy browser gate; do not alter its assertions."""
import json
import os
from urllib.parse import urlencode

from scripts import verify_pages_live_visual as oracle
from scripts.observe_minnesota_live_cache import only_headers

EXPECTED="b277ad46936d0243ac1e2c765d5b4bb7f793056b"
records=[]
original_minnesota=oracle.minnesota_industry_entry

class InspectMinnesotaContext:
    def __init__(self, actual, record, base):
        self.actual=actual
        self.record=record
        self.ids=set()
        self.targets={base+v for v in oracle.VERSIONS.values()}

    def new_page(self):
        page=self.actual.new_page()
        cdp=self.actual.new_cdp_session(page)
        cdp.send("Network.enable")
        r=self.record
        def browser_response(reply):
            if reply.url not in self.targets:
                return
            req=reply.request
            r["browser"].append({
                "url":reply.url,"status":reply.status,"method":req.method,
                "redirect":bool(req.redirected_from or req.redirected_to),
                "worker":reply.from_service_worker,"request":only_headers(req.headers),
                "response":only_headers(reply.headers),
            })
        def network_response(event):
            data=event["response"]
            if data["url"] in self.targets:
                self.ids.add(event["requestId"])
                r["cdp"].append({"id":event["requestId"],"url":data["url"],"status":data["status"],
                                 "from_disk":data.get("fromDiskCache",False),"worker":data.get("fromServiceWorker",False)})
        page.on("response",lambda reply:browser_response(reply))
        cdp.on("Network.responseReceived",lambda event:network_response(event))
        cdp.on("Network.responseReceivedExtraInfo",lambda event:r["extra"].append((event["requestId"],event["statusCode"])))
        self.cdp=cdp
        return page

def record_minnesota(context,base,width,utm):
    r={"width":width,"entry":"utm" if utm else "ordinary","browser":[],"cdp":[],"extra":[]}
    proxy=InspectMinnesotaContext(context,r,base)
    records.append(r)
    try:
        result=original_minnesota(proxy,base,width,utm)
        r["verdict"]="PASS"
        return result
    except Exception as exc:
        r["verdict"]="FAIL";r["error"]=str(exc)[:950]
        raise
    finally:
        r["extra"]=[x for x in r["extra"] if x[0] in proxy.ids]
        print("MINNESOTA_ORIGINAL_PACKET",json.dumps(r),flush=True)
        (oracle.OUT/"legacy-minnesota-original-packets.json").write_text(json.dumps(records,indent=2)+"\n")

def settled_portfolio():
    with oracle.sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        context=browser.new_context(viewport={"width":768,"height":900})
        page=context.new_page()
        base=oracle.PUBLIC_URL
        first=next(route for name,route,_ in oracle.ROUTES if name=="profile-summary")
        second=oracle.DIALYSIS_ROWS[0]
        routes=(first,"detail?"+urlencode({"source":"dialysis","id":second["ccn"],"state":second["state"]}))
        for route in routes:
            page.goto(base+"#"+route,wait_until="load")
            page.get_by_role("button",name="Save to research portfolio",exact=True).click()
            page.get_by_role("link",name="Open saved portfolio",exact=True).click()
            page.locator(".portfolio-count").wait_for()
        assert "2 saved source records" in page.locator(".portfolio-count").inner_text()
        wrap=page.locator(".portfolio-results")
        scroll=wrap.evaluate("(e)=>{e.scrollLeft=e.scrollWidth;return e.scrollLeft}")
        assert scroll>0 and page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        note=page.get_by_text("Source names and dates are saved snapshots.",exact=False)
        foot=page.locator("footer").filter(has_text="Independent research; no government endorsement.")
        note.scroll_into_view_if_needed()
        foot.scroll_into_view_if_needed()
        # Use settled compositor frames without touching the application or earlier captures.
        page.evaluate("()=>document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))")
        assert wrap.evaluate("(e)=>e.scrollLeft")==scroll
        assert note.is_visible() and foot.is_visible()
        assert wrap.get_by_role("button",name="Remove",exact=True).count()==2
        rects={"note":note.bounding_box(),"footer":foot.bounding_box()}
        assert all(r and r["y"]>=0 and r["y"]+r["height"]<=900 for r in rects.values())
        name="768-settled-actual-scrolled-portfolio-viewport.png"
        page.screenshot(path=str(oracle.OUT/name),animations="disabled")
        result={"viewport":[768,900],"table_scroll_left":scroll,"bounds":rects,"remove_buttons":2,
                "image_sha256":oracle.sha((oracle.OUT/name).read_bytes())}
        (oracle.OUT/"settled-actual-scrolled-portfolio.json").write_text(json.dumps(result,indent=2)+"\n")
        browser.close()

def main():
    assert os.environ.get("GITHUB_SHA")==EXPECTED, "exact source revision required"
    oracle.minnesota_industry_entry=record_minnesota
    oracle.run(oracle.PUBLIC_URL,False)
    settled_portfolio()

if __name__=="__main__":
    main()
