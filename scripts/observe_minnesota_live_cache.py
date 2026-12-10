"""One exact read-only 1024px ordinary/UTM observation of the deployed Minnesota route."""
from __future__ import annotations

import base64
import json

from scripts import verify_pages_live_visual as oracle

WIDTH = 1024
PUBLIC = oracle.PUBLIC_URL

def only_headers(headers):
    return {key.lower():value for key,value in headers.items()
            if key.lower() in ("etag","last-modified","if-none-match","if-modified-since")}

def verify_asset(reply, asset, target, visit, cold, cdp, responses, extras):
    assert reply.url == target and reply.request.method == "GET", "wrong browser request"
    assert not reply.request.redirected_from and not reply.request.redirected_to, "true redirect in static asset"
    assert not reply.from_service_worker, "service worker supplied static asset"
    expected=oracle.HASHES[asset]
    wire=[e for e in responses if e["response"]["url"]==target]
    assert len(wire)==1, "ambiguous CDP response"
    hit=wire[0]; reqid=hit["requestId"]
    extra=[code for rid,code in extras if rid==reqid]
    assert not hit["response"].get("fromServiceWorker",False), "CDP service-worker source"
    # Keep ordinary exact 200 bytes strict. Any revalidation requires original strict evidence.
    if reply.status==304:
        result=oracle.verify_irf_asset(reply,target,expected,warm=visit=="warm",
            cold_validators=cold,cdp=cdp,events=responses,extras=extras)
        return result
    assert reply.status==200, "unexpected static response status"
    if extra==[304]:
        assert visit=="warm" and cold, "no cold validator for browser-synthesized 200"
        req=reply.request.all_headers()
        if req.get("if-none-match"):
            assert req["if-none-match"]==cold.get("etag"), "warm ETag differs from cold bytes"
        else:
            assert req.get("if-modified-since") and req["if-modified-since"]==cold.get("last-modified"), "no exact warm date validator"
        raw=cdp.send("Network.getResponseBody",{"requestId":reqid})
        data=base64.b64decode(raw["body"],validate=True) if raw["base64Encoded"] else raw["body"].encode("utf-8")
        assert oracle.sha(data)==expected, "wrong recovered revalidated bytes"
        return {"browser_status":200,"wire_status":304,"sha256":oracle.sha(data)}
    assert extra in ([],[200]), "unexpected/ambiguous static wire status"
    actual=oracle.sha(reply.body())
    assert actual==expected, "wrong ordinary browser bytes"
    return {"browser_status":200,"wire_status":extra[0] if extra else None,"sha256":actual}

def observe(browser, query, label, report):
    context=browser.new_context(viewport={"width":WIDTH,"height":900})
    page=context.new_page()
    seen=[];requested=[];errors=[];responses=[];extras=[];wire_redirects=[]
    page.on("response",lambda response:seen.append(response))
    page.on("request",lambda req:requested.append(req.url))
    page.on("pageerror",lambda exc:errors.append(str(exc)))
    cdp=context.new_cdp_session(page); cdp.send("Network.enable")
    cdp.on("Network.responseReceived",lambda response:responses.append(response))
    cdp.on("Network.responseReceivedExtraInfo",lambda e:extras.append((e["requestId"],e["statusCode"])))
    cdp.on("Network.requestWillBeSent",lambda e:wire_redirects.append(e) if "redirectResponse" in e else None)
    cold={}
    url=PUBLIC+query+"#industry?state=MN"
    title=page.get_by_role("heading",name="Minnesota boiler registration research")
    card=page.locator(".industry-panel").filter(has=title)
    try:
        for visit in ("fresh","warm"):
            seen.clear();requested.clear();responses.clear();extras.clear();wire_redirects.clear()
            item={"entry":label,"width":WIDTH,"visit":visit,"assets":[]};report["cases"].append(item)
            try:
                doc=(page.goto(url,wait_until="load",timeout=30000) if visit=="fresh"
                     else page.reload(wait_until="load",timeout=30000))
                assert doc and doc.status==200 and not doc.request.redirected_from and oracle.sha(doc.body())==oracle.HASHES["index.html"],"incorrect public entry document"
                assert page.url==url,"incorrect resulting route"
                title.wait_for(timeout=10000)
                assert card.get_by_text("CMS provider records are not a full list of physical campuses.",exact=False).is_visible()
                assert "A certificate for one address does not verify equipment at another campus." in card.inner_text()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                assert not errors and all(u.startswith(PUBLIC) for u in requested),(errors,requested)
                for source in ("hospital","nursing"):
                    link=card.get_by_role("link",name=f"Minnesota {source} provider records")
                    assert link.get_attribute("href")==f"#advanced?source={source}&state=MN&run=1"
                state_link=card.get_by_role("link",name="Minnesota DLI certificate lookup instructions",exact=False)
                assert state_link.get_attribute("href")=="https://dli.mn.gov/workers/boiler-engineer/certificate-registration-boilers-and-pressure-vessels"
                assert state_link.get_attribute("target")=="_blank"
                card.screenshot(path=str(oracle.OUT/f"1024-minnesota-observer-{label}-{visit}.png"),animations="disabled")
                item["route"]="PASS"
            except Exception as exc:  # record and still persist the first packet
                item["route"]="FAIL";item["route_error"]=str(exc)[:500]
            for asset,version in oracle.VERSIONS.items():
                target=PUBLIC+version
                matching=[r for r in seen if r.url==target]
                wire=[r for r in responses if r["response"]["url"]==target]
                redirects=[r["redirectResponse"]["status"] for r in wire_redirects
                           if r["request"]["url"]==target or r["redirectResponse"]["url"]==target]
                row={"asset":asset,"url":target,"redirect_wire":redirects,
                     "matches":[{"status":r.status,"method":r.request.method,
                                 "redirect":bool(r.request.redirected_from or r.request.redirected_to),
                                 "service_worker":r.from_service_worker,"response_validators":only_headers(r.all_headers()),
                                 "request_validators":only_headers(r.request.all_headers())} for r in matching],
                     "cdp":[{"id":r["requestId"],"status":r["response"]["status"],
                             "extra":[x for k,x in extras if k==r["requestId"]]} for r in wire]}
                item["assets"].append(row)
                try:
                    assert len(matching)==1 and not redirects,"ambiguous or redirected static response"
                    row["proof"]=verify_asset(matching[0],asset,target,visit,cold.get(asset),cdp,responses,extras)
                    if visit=="fresh":
                        cold[asset]=only_headers(matching[0].all_headers())
                except Exception as exc:
                    row["proof_error"]=str(exc)[:500]
                print("MINNESOTA_ACTUAL_ASSET",json.dumps({"entry":label,"visit":visit,**row}),flush=True)
    finally:
        context.close()

def main():
    report={"actual_only":True,"source_revision":"b277ad46936d0243ac1e2c765d5b4bb7f793056b","cases":[],"status":"FAIL"}
    try:
        with oracle.sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
            observe(browser,"?utm_source=chatgpt.com","utm",report)
            observe(browser,"","ordinary",report)
            browser.close()
        assert len(report["cases"])==4
        assert all(c.get("route")=="PASS" and len(c["assets"])==len(oracle.VERSIONS)
                   and all("proof" in a for a in c["assets"]) for c in report["cases"])
        report["status"]="PASS"
    finally:
        (oracle.OUT/"minnesota-actual-cache-observer.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
    main()
