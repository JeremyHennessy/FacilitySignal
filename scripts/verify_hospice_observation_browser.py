"""Verify hospice single-observation routing against the sealed public runtime."""
import csv
import hashlib
import json
import shutil
import sys
import tarfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from playwright.sync_api import expect, sync_playwright

TAR = "3c40745c4c945d1aa511935064c4809a3e6f8dac30528af07c13284cb97e84a7"
JS = "904178cc809d270a4b1045a48d3bd42982ccfb97b3a764d07668efd99a0f8e23"
HTML = "ea4ca3e3daac38af175ea5f5162952e8d1ae9158"
WIDTHS = [390,768,1024,1440,1920,2560,3440]
EDITION = "a553bf377fa9a6fb4ec27c11c822bfe4f65c22ca9a5cec84c2010623c9817ef6"
LIST = "#hospice-regulatory?state=AL"
PIN = LIST + "&row=710&edition=" + EDITION


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def export(x):
    if x is None:
        return ""
    if isinstance(x,bool):
        return str(x).lower()
    s=str(x)
    return "'" + s if s.lstrip().startswith(("=", "+", "@", "-")) else s


def main():
    artifact,index,js,out=map(Path,sys.argv[1:])
    raw=index.read_bytes()
    assert sha(artifact)==TAR and sha(js)==JS and hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()==HTML
    assert f"product.js?v={JS[:16]}".encode() in raw
    out.mkdir(parents=True,exist_ok=True)
    checks=[]
    with TemporaryDirectory() as tmp:
        app=Path(tmp)/"FacilitySignal"; app.mkdir()
        with tarfile.open(artifact,"r:") as tar:
            tar.extractall(app,filter="data")
        root=app/"web/cms-qcor-hospice"
        manifest=json.loads((root/"manifest.json").read_bytes())
        shard=root/"shards/AL.json"; assert sha(shard)==manifest["shards"]["AL"]["sha256"]
        source=manifest["source"]; assert source["source_sha256"]==EDITION
        rows=json.loads(shard.read_bytes())["rows"]; row,=[x for x in rows if x[0]==710]
        assert (row[1],row[4],row[17],row[23])==("AL","011500","L0529","nonmemo_tag")
        expected=[["source_id","source_sha256","source_period",*source["fields"]],
                  [source["source_id"],EDITION,source["report_period"],*map(export,row)]]
        shutil.copyfile(index,app/"product/index.html");shutil.copyfile(js,app/"product/product.js")
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=tmp)) as server:
            thread=Thread(target=server.serve_forever,daemon=True);thread.start()
            origin=f"http://127.0.0.1:{server.server_port}/"
            base=origin+"FacilitySignal/product/"
            try:
                with sync_playwright() as pw, pw.chromium.launch() as browser:
                    for width in WIDTHS:
                        ctx=browser.new_context(viewport={"width":width,"height":860},service_workers="block",accept_downloads=True)
                        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin) else r.abort())
                        page=ctx.new_page();page.set_default_timeout(16000)
                        try:
                            page.goto(base+LIST)
                            shown=page.get_by_role("button",name="710",exact=True)
                            shown.click()
                            link=page.get_by_role("link",name="Open permanent hospice observation link",exact=True)
                            expect(link).to_have_attribute("href",PIN)
                            link.click()
                            heading=page.get_by_role("heading",name="Exact reported hospice observation",exact=True)
                            expect(heading).to_be_visible()
                            expect(page.locator("#hospice-row-detail")).to_have_attribute("data-ordinal","710")
                            expect(page.locator("#hospice-results")).to_have_attribute("data-rows","1")
                            with page.expect_download() as d:
                                page.get_by_role("button",name="Export matching hospice observations",exact=True).click()
                            with d.value.path().open(encoding="utf-8-sig",newline="") as fp:
                                assert list(csv.reader(fp))==expected
                            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                            page.screenshot(path=out/f"{width}-hospice-exact.png",full_page=True)
                            page.go_back();expect(shown).to_be_visible()
                            page.go_forward();expect(heading).to_be_visible()
                            page.goto(base+"?utm_source=chatgpt.com"+PIN);expect(heading).to_be_visible()
                            page.reload();expect(page.locator("#hospice-results")).to_have_attribute("data-rows","1")
                            for bad in (PIN.replace("state=AL","state=AK"),PIN.replace("row=710","row=2"),PIN+"&event=AB",PIN.replace(EDITION,"0"*64)):
                                page.goto(base+"?utm_source=chatgpt.com"+bad)
                                expect(page.get_by_text("No broader results or compliance status are inferred.",exact=False)).to_be_visible()
                                expect(page.locator("#hospice-results")).to_have_count(0)
                            checks.append(width)
                        except Exception:
                            page.screenshot(path=out/f"{width}-failure.png",full_page=True)
                            raise
                        finally:
                            ctx.close()
            finally:
                server.shutdown();thread.join()
    (out/"report.json").write_text(json.dumps({"status":"PASS","widths":checks,"js":JS,
        "ordinal":710,"state":"AL","export_columns":34,"no_held_or_unrelated_rows":True},indent=2)+"\n")


if __name__=="__main__":
    main()
