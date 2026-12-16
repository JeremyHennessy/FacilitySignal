"""Read-only #743 Chromium qualification using only an already-public sealed Pages bundle."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import expect, sync_playwright
from scripts import qualify_building_source_row_link_restore as sealed

ROOT = Path(__file__).resolve().parents[1]
PIN = "df29d25dcc6285a2ce17d8e0905a5dc3b08c08a09a8777be4132f9d80e0e4cfd"
HEAD_INDEX_BLOB = "2243597a925f1e0d12e4a7723f26e9096368c388"
ROUTES = {
    "dialysis": ("web/dialysis-service-evidence.json", "#dialysis-services",
                 "main[data-ready=dialysis-services]", "Research dialysis services"),
    "asc-md": ("web/cms-held-factual-asc/shards/catalog-asc-quality-facility-unmatched-MD.json",
               "#hospital-catalog-quality?" + urlencode({"kind":"catalog-asc-quality-facility","state":"MD"}),
               "main[data-ready=hospital-catalog-quality] #catalog-research-results", None),
}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    gate = sealed.gate
    gate.require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request"
                 and not os.environ.get("AZURE_STORAGE_KEY"), "read-only PR qualification")
    sealed.apply_exact_profile()
    out = Path(os.environ["RUNNER_TEMP"])
    captures = out / "pinned-clinical-recovery-743"
    captures.mkdir()
    with TemporaryDirectory(dir=out) as folder:
        site = Path(folder)
        before = gate.restore(out / "portfolio-sealed" / "artifact.tar", site)
        index = (ROOT/"product/index.html").read_bytes()
        git_index = hashlib.sha1(("blob " + str(len(index)) + "\0").encode()+index).hexdigest()
        gate.require(git_index == HEAD_INDEX_BLOB
                     and ("product.js?v="+PIN[:16]).encode() in index, "exact candidate index")
        js = ROOT/"product/product.js"
        gate.require(gate.file_sha(js) == PIN, "exact review candidate JavaScript")
        (site/"product/index.html").write_bytes(index)
        (site/"product/product.js").write_bytes(js.read_bytes())
        after = gate.inventory(site)
        gate.require(set(after)==set(before)
                     and {k for k in before if before[k]!=after[k]}
                     == {"product/index.html","product/product.js"}, "only two client overlays")
        with ThreadingHTTPServer(("127.0.0.1",0), partial(Quiet,directory=site)) as server:
            runner = Thread(target=server.serve_forever, daemon=True)
            runner.start()
            origin=f"http://127.0.0.1:{server.server_port}"
            records=[]
            try:
                with sync_playwright() as pw, pw.chromium.launch() as browser:
                    for width in gate.WIDTHS:
                        for route_name,(path,anchor,ready,title) in ROUTES.items():
                            exact = origin+"/"+path+"?v="+before[path][:16]
                            modes = ("recover","deny","repeat","corrupt") if width in (390,1440) else ("recover",)
                            for mode in modes:
                                ctx=browser.new_context(viewport={"width":width,"height":900},service_workers="block")
                                page=ctx.new_page()
                                hits=[]
                                def intercept(route):
                                    url=route.request.url
                                    gate.require(url==exact,"unchanged pinned request URL")
                                    hits.append(url)
                                    if mode=="deny":
                                        route.fulfill(status=403,body="candidate 403 fixture")
                                    elif len(hits)==1 or mode=="repeat":
                                        route.fulfill(status=503,body="candidate 503 fixture")
                                    elif mode=="corrupt":
                                        route.fulfill(status=200,content_type="application/json",body="{}")
                                    else:
                                        route.continue_()
                                pattern = re.compile(r"^"+re.escape(origin+"/"+path)+r"(?:\?.*)?$")
                                page.route(pattern,intercept)
                                try:
                                    with page.expect_response(lambda r: urlsplit(r.url).path=="/product/product.js") as res:
                                        page.goto(origin+"/product/"+anchor)
                                    gate.require(hashlib.sha256(res.value.body()).hexdigest()==PIN,"browser exact JS bytes")
                                    if mode=="recover":
                                        target = page.locator(ready)
                                        expect(target).to_be_visible(timeout=30000)
                                        if title:
                                            expect(target.get_by_role("heading",name=title,exact=True)).to_be_visible()
                                        else:
                                            expect(target.locator("tbody tr").first).to_be_visible()
                                            expect(target.locator("a[href^='#facility']")).to_have_count(0)
                                        gate.require(len(hits)==2, "one identical retry and no extra request")
                                        gate.require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"no page overflow")
                                        page.screenshot(path=captures/f"{width}-{route_name}-recovered.png",animations="disabled")
                                        page.unroute(pattern,intercept)
                                        page.goto(origin+"/product/?utm_source=chatgpt.com"+anchor)
                                        expect(target).to_be_visible(timeout=30000)
                                        page.reload()
                                        expect(target).to_be_visible(timeout=30000)
                                    else:
                                        expect(page.locator("main[data-ready=error]")).to_be_visible(timeout=15000)
                                        expect(page.locator(ready)).to_have_count(0)
                                        gate.require(len(hits)==(1 if mode=="deny" else 2),"no extra retry on terminal outcome")
                                        page.screenshot(path=captures/f"{width}-{route_name}-{mode}.png",animations="disabled")
                                    records.append(dict(width=width,route=route_name,mode=mode,attempts=len(hits)))
                                finally:
                                    ctx.close()
            finally:
                server.shutdown()
                runner.join()
        gate.require(len(records)==26,"complete two-route run")
        (captures/"report.json").write_text(json.dumps(dict(status="PASS",scope="candidate",
            suite="sealed existing public source only",records=records,widths=gate.WIDTHS,
            source_tar=gate.TAR,runtime_inventory=gate.INVENTORY,pinned={p[0]:before[p[0]] for p in ROUTES.values()},
            product_sha256=PIN,public_promotion=False),sort_keys=True)+"\n")


if __name__=="__main__":
    main()
