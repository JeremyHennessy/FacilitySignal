"""Public-only, non-deploying qualification of #749's exact candidate assets.
Requires the verified #746 public Pages TAR, Python Playwright and Chromium.
Usage: python verify_hha_observation_browser.py PAGES_TAR PRODUCT_HTML PRODUCT_JS
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit
import argparse
import csv
import hashlib
import json
import re
import shutil
import tarfile

from playwright.sync_api import expect, sync_playwright

PAGES = "3a6d8d2c60bcb8565bb91a2f462045c80f5a296f3c1f323add5c64ddff09599e"
BASE_JS = "b2f0698648ef9c966b92c216d2cd10169f52eb78483df41f664e4d08a3003a76"
CANDIDATE_JS = "94bf2b2911f98d837c1e5cf06fb6ad74844002fc87b240733670be9c51a03f82"
CANDIDATE_HTML_BLOB = "f3772844214ae81ae39c1fa83e526e9b8ee66594"
EDITION = "6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56"
PUBLIC = "web/cms-qcor-hha-factual/"
WIDTHS = (390, 768, 1024, 1440, 1920, 2560, 3440)

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def hashed(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def as_csv(x):
    if x is None:
        return ""
    if isinstance(x, bool):
        return str(x).lower()
    x = str(x)
    return ("'" if re.match(r"^\s*[=+@-]", x) else "") + x

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pages",type=Path)
    ap.add_argument("html",type=Path)
    ap.add_argument("js",type=Path)
    ap.add_argument("--chromium")
    ap.add_argument("--evidence",type=Path,required=True)
    args=ap.parse_args()
    assert hashed(args.pages) == PAGES and hashed(args.js) == CANDIDATE_JS
    args.evidence.mkdir(parents=True,exist_ok=True)
    html = args.html.read_bytes()
    assert hashlib.sha1(f"blob {len(html)}\0".encode()+html).hexdigest() == CANDIDATE_HTML_BLOB
    assert f"product.js?v={CANDIDATE_JS[:16]}".encode() in html
    with TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        site=tmp/"FacilitySignal"
        site.mkdir()
        with tarfile.open(args.pages,mode="r:") as t:
            t.extractall(site,filter="data")
        assert hashed(site/"product/product.js")==BASE_JS
        shutil.copyfile(args.html,site/"product/index.html")
        shutil.copyfile(args.js,site/"product/product.js")
        manifest=json.loads((site/PUBLIC/"manifest.json").read_bytes())
        states = {st:site/PUBLIC/f"shards/{st}.json" for st in ("AL","NC")}
        assert all(hashed(file)==manifest["shards"][st]["sha256"] for st,file in states.items())
        assert not any(x[0]==2 for x in json.loads(states["NC"].read_bytes())["rows"])
        raw = next(x for x in json.loads(states["AL"].read_bytes())["rows"] if x[0]==2)
        assert raw[1:3]==["AL","AL"] and raw[4]=="017000" and raw[10]=="FEB2024_ETJ_219_HH"
        source=manifest["source"]
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=tmp)) as srv:
            th=Thread(target=srv.serve_forever,daemon=True)
            th.start()
            root=f"http://127.0.0.1:{srv.server_port}/FacilitySignal/product/"
            exact=f"#hha-regulatory?state=AL&row=2&edition={EDITION}"
            coarse="#hha-regulatory?state=AL&q=017000"
            report=[]
            try:
                with sync_playwright() as pw, pw.chromium.launch(executable_path=args.chromium) as chrome:
                    for width in WIDTHS:
                        ctx=chrome.new_context(viewport={"width":width,"height":900}, service_workers="block",accept_downloads=True)
                        # Deny anything outside the restored local files.
                        ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(root.split("/FacilitySignal/")[0]+"/") else route.abort())
                        p=ctx.new_page()
                        p.set_default_timeout(12000)
                        hha=p.locator("#hha-regulatory-history")
                        h=p.locator("#hha-row-detail")
                        rows=p.locator("#hha-results")
                        requests=[]
                        p.on("request",lambda r:requests.append(urlsplit(r.url).path.split(PUBLIC,1)[1]) if PUBLIC in urlsplit(r.url).path else None)
                        p.goto(root+coarse)
                        expect(hha).to_have_attribute("data-ready","true")
                        r=rows.get_by_role("row").filter(has=p.get_by_role("button",name="2",exact=True))
                        try:
                            r.get_by_role("button",name="2",exact=True).click()
                        except Exception:
                            (args.evidence/f"{width}-failure-status.json").write_text(json.dumps({
                                "route":urlsplit(p.url).fragment, "source_requests":requests,
                                "ready":hha.get_attribute("data-ready"), "row_count":rows.get_attribute("data-rows") if rows.count() else None,
                                "ordinals":rows.get_by_role("button").all_text_contents()[:30] if rows.count() else [],
                            },indent=2),encoding="utf-8")
                            p.screenshot(path=args.evidence/f"{width}-failure.png",full_page=True)
                            raise
                        expect(h).to_have_attribute("data-ordinal","2")
                        # Retained survey group remains separate from the source-row link.
                        group=r.get_by_role("link",name=re.compile("Open reported home health survey"))
                        group_href=group.get_attribute("href")
                        jump=h.get_by_role("link",name="Open permanent observation link")
                        expect(jump).to_have_attribute("href",exact)
                        jump.click()
                        expect(hha.get_by_role("heading",name="Exact reported home health observation")).to_be_visible()
                        expect(rows).to_have_attribute("data-rows","1")
                        expect(h).to_have_attribute("data-ordinal","2")
                        expect(h.get_by_role("row").filter(has_text="qualified ccn literal")).to_contain_text("017000")
                        assert p.evaluate("document.documentElement.scrollWidth===innerWidth")
                        p.screenshot(path=args.evidence/f"{width}-exact.png", full_page=True)
                        with p.expect_download() as job:
                            hha.get_by_role("button",name="Export matching home health observations").click()
                        with job.value.path().open(encoding="utf-8",newline="") as f:
                            out=list(csv.reader(f))
                        assert out==[["source_id","source_sha256","source_period",*source["fields"]],
                            [source["source_id"],EDITION,source["report_period"],*map(as_csv,raw)]]
                        p.go_back()
                        expect(rows).not_to_have_attribute("data-rows","1")
                        p.go_forward()
                        expect(h).to_have_attribute("data-ordinal","2")
                        p.reload()
                        expect(h).to_have_attribute("data-ordinal","2")
                        p.goto(root+"?utm_source=bookmark"+exact)
                        expect(h).to_have_attribute("data-ordinal","2")
                        p.screenshot(path=args.evidence/f"{width}-warm.png", full_page=True)
                        p.goto(root+group_href)
                        expect(hha.get_by_role("heading",name="Exact reported home health survey",exact=True)).to_be_visible()
                        assert p.locator("#hha-results").get_attribute("data-rows")!="0"
                        if width in (390,1440):
                            for frag,reads in (
                                (exact.replace("state=AL","state=NC"),["manifest.json","shards/NC.json"]),
                                (exact.replace(EDITION,"0"*64),[]),
                                (exact+"&row=19",[]),
                                (exact+"&event=x",[]),
                            ):
                                q=ctx.new_page()
                                log=[]
                                q.on("request",lambda r:log.append(urlsplit(r.url).path.split(PUBLIC,1)[1]) if PUBLIC in urlsplit(r.url).path else None)
                                q.goto(root+frag)
                                expect(q.locator("#hha-regulatory-history")).to_have_attribute("data-ready","invalid")
                                expect(q.locator("#hha-results")).to_have_count(0)
                                assert log==reads,log
                                q.close()
                        assert set(x for x in requests if x.startswith("shards/"))=={"shards/AL.json"}
                        report.append(dict(width=width,ordinal=raw[0],ccn=raw[4],exported_fields=len(out[0]),legacy_survey=True,history_and_utm=True))
                        ctx.close()
            finally:
                srv.shutdown()
                th.join()
        receipt=json.dumps(dict(pages_tar=PAGES,candidate_js=CANDIDATE_JS,edition=EDITION,results=report),indent=2)+"\n"
        (args.evidence/"report.json").write_text(receipt,encoding="utf-8")
        print(receipt)
if __name__=="__main__":
    main()
