"""Read-only bounded observation of the original portfolio entry test.

Run against the exact prepared 25-pack runtime, with the same localhost server,
browser navigation, viewport and warm reload. Inspect actual response metadata
and hashes, never source records or body text. No full-gate acceptance claim.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit
from urllib.request import urlopen

BASE = "http://127.0.0.1:8120/product/"
ASSETS = ("index.html", "product.css", "client.css", "product.js")
def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def local_url(url):
    u = urlsplit(url)
    return u.scheme == "http" and u.netloc == "127.0.0.1:8120"

def chain(req):
    items = []
    while req is not None and len(items) < 12:
        items.append(req.url if local_url(req.url) else "[nonlocal]")
        req = req.redirected_from
    return list(reversed(items))

def response_info(response, expected):
    item = {
        "url": response.url if local_url(response.url) else "[nonlocal]",
        "status": response.status,
        "redirect_chain": chain(response.request),
        "redirected_to": response.request.redirected_to is not None,
        "response_headers": {
            k: v for k, v in response.headers.items()
            if k.lower() in ("cache-control", "etag", "last-modified", "content-length")
        },
        "conditional_request": {
            k: v for k, v in response.request.headers.items()
            if k.lower() in ("if-modified-since", "if-none-match", "cache-control")
        },
    }
    try:
        item["body_sha256"] = digest(response.body())
        item["body_matches"] = item["body_sha256"] == expected
    except Exception as e:
        item["body_error"] = type(e).__name__
        item["body_unavailable_for_redirect"] = "Response body is unavailable for redirect responses" in str(e)
    return item

def observe(browser, query, hashes, use_cdp):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    page = ctx.new_page()
    responses = []
    page.on("response", lambda r: responses.append(r))
    target = {BASE + query: "index.html"}
    target.update({BASE + p + "?v=" + hashes[p][:16]: p for p in ASSETS[1:]})
    events, extras = [], []
    cdp = None
    if use_cdp:
        cdp = ctx.new_cdp_session(page)
        cdp.send("Network.enable")
        def receive(e):
            if e["response"]["url"] in target and len(events) < 64:
                events.append(e)
        def extra(e):
            if len(extras) < 4096:
                extras.append((e["requestId"], e["statusCode"]))
        cdp.on("Network.responseReceived", receive)
        cdp.on("Network.responseReceivedExtraInfo", extra)
    results = []
    try:
        for warm in (False, True):
            responses.clear()
            events.clear()
            extras.clear()
            response = page.reload(wait_until="load") if warm else page.goto(BASE+query+"#landscape",wait_until="load",timeout=30000)
            item = {"query": query, "warm": warm, "cdp": use_cdp, "assets": {}}
            # The original gate reads the document body before waiting for readiness.
            item["document"] = response_info(response, hashes["index.html"]) if response else None
            page.locator('main[data-ready="landscape"]').wait_for(timeout=30000)
            for path in ASSETS[1:]:
                url = BASE + path + "?v=" + hashes[path][:16]
                found = [r for r in responses if r.url == url]
                associated = [r for r in responses if r.url != url and url in chain(r.request)]
                item["assets"][path] = {
                    "expected_url": url,
                    "expected_sha256": hashes[path],
                    "exact_url_responses": [response_info(r, hashes[path]) for r in found],
                    "other_chain_responses": [response_info(r, hashes[path]) for r in associated],
                    "original_last_response_index": len(found)-1 if found else None,
                }
            item["workspace_visible"] = page.get_by_text("Facility intelligence workspace",exact=True).count()==1
            item["no_legacy_overview_link"] = page.locator('a[href="../#overview"]').count()==0
            if cdp:
                item["cdp_responses"] = []
                for e in events:
                    r=e["response"]; rid=e["requestId"]; path=target[r["url"]]
                    v={"path":path,"url":r["url"],"status":r["status"],
                       "wire_statuses":[s for k,s in extras if k==rid],
                       "from_disk_cache":r.get("fromDiskCache",False),
                       "from_service_worker":r.get("fromServiceWorker",False)}
                    try:
                        raw=cdp.send("Network.getResponseBody",{"requestId":rid})
                        body=base64.b64decode(raw["body"]) if raw["base64Encoded"] else raw["body"].encode("utf-8")
                        v["body_sha256"]=digest(body)
                        v["body_matches"]=v["body_sha256"]==hashes[path]
                    except Exception as e:
                        v["body_error"]=type(e).__name__
                    item["cdp_responses"].append(v)
            results.append(item)
    finally:
        ctx.close()
    return results

def main():
    from playwright.sync_api import sync_playwright
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    hashes={f:digest((args.runtime/"product"/f).read_bytes()) for f in ASSETS}
    report={"status":"RUNNING","scope":"Exact local sealed portfolio runtime entry diagnostics only",
            "hashes":hashes,"cases":[],"full_gate_executed":False,"public_promotion":False}
    server=subprocess.Popen([sys.executable,"-m","http.server","8120","--bind","127.0.0.1"],
                            cwd=args.runtime,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                with urlopen(BASE,timeout=2):break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("HTTP unavailable")
        with sync_playwright() as p:
            b=p.chromium.launch(headless=True,args=["--no-sandbox"])
            # Baseline first, then CDP in new contexts. Do not change cache settings.
            for use_cdp in (False,True):
                for query in ("","?utm_source=chatgpt.com"):
                    report["cases"].extend(observe(b,query,hashes,use_cdp))
            b.close()
        assert len(report["cases"])==8
        assert all(c["workspace_visible"] and c["no_legacy_overview_link"] for c in report["cases"])
        report["status"]="ENTRY_OBSERVED_FULL_GATE_NOT_RUN"
    except Exception as e:
        report["status"]="DIAGNOSTIC_FAILED"
        report["error_type"]=type(e).__name__
        raise
    finally:
        server.terminate()
        try:server.wait(timeout=5)
        except subprocess.TimeoutExpired:server.kill();server.wait()
        args.output.write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
    main()
