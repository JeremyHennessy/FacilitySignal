"""Read-only focused browser verification on the accepted public artifact."""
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
JS = "fb4c09eef3a352217f2945f1b574018186b4599fd94795ef295fc9fef9e99c3a"
HTML = "1ddc8c276eaf1c5b8255695c165ebdd762c87bd9"
EDITION = "6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56"
WIDTHS = (390, 768, 1024, 1440, 1920, 2560, 3440)
DOSSIER = "#facility?source=home-health&state=AL&ccn=017000"
TAG = "G0682"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def cell(x):
    if x is None:
        return ""
    if isinstance(x, bool):
        return str(x).lower()
    s = str(x)
    return "'" + s if s.lstrip().startswith(("=", "+", "@", "-")) else s


def main():
    artifact, index, js, out = map(Path, sys.argv[1:])
    assert sha(artifact) == TAR and sha(js) == JS
    html = index.read_bytes()
    assert hashlib.sha1(f"blob {len(html)}\0".encode()+html).hexdigest() == HTML
    assert f"product.js?v={JS[:16]}".encode() in html
    out.mkdir(parents=True, exist_ok=True)
    widths = []
    with TemporaryDirectory() as tmp:
        site = Path(tmp)/"FacilitySignal"
        site.mkdir()
        with tarfile.open(artifact, "r:") as t:
            t.extractall(site, filter="data")
        root = site/"web/cms-qcor-hha-factual"
        manifest = json.loads((root/"manifest.json").read_bytes())
        shard = root/"shards/AL.json"
        assert sha(shard) == manifest["shards"]["AL"]["sha256"]
        src = manifest["source"]
        assert src["source_sha256"] == EDITION
        rows = [r for r in json.loads(shard.read_bytes())["rows"]
                if (r[1],r[4],r[12],r[24],r[27]) == ("AL","017000",TAG,"nonmemo_tag",True)]
        assert [x[0] for x in rows] == [3,4,15]
        expected = [["source_id","source_sha256","source_period",*src["fields"]],
                    *[[src["source_id"],EDITION,src["report_period"],*map(cell,x)] for x in rows]]
        shutil.copyfile(index, site/"product/index.html")
        shutil.copyfile(js, site/"product/product.js")
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=tmp)) as server:
            thread=Thread(target=server.serve_forever,daemon=True)
            thread.start()
            origin=f"http://127.0.0.1:{server.server_port}/"
            base=origin+"FacilitySignal/product/"
            try:
                with sync_playwright() as p, p.chromium.launch() as chrome:
                    for width in WIDTHS:
                        ctx=chrome.new_context(viewport={"width":width,"height":880},
                                               accept_downloads=True,service_workers="block")
                        ctx.route("**/*",lambda route:route.continue_() if route.request.url.startswith(origin) else route.abort())
                        page=ctx.new_page()
                        page.set_default_timeout(17000)
                        try:
                            page.goto(base+DOSSIER)
                            group=page.locator(".client-summary-detail").filter(has=page.get_by_role(
                                "heading",name="Most frequent retained home health deficiency tags",exact=True))
                            link=group.get_by_role("link",name=TAG,exact=True)
                            tagroute=f"#hha-regulatory?state=AL&provider=017000&tag={TAG}&edition={EDITION}"
                            expect(link).to_have_attribute("href",tagroute)
                            link.click()
                            exact=page.get_by_role("heading",name="Exact home health provider deficiency tag",exact=True)
                            expect(exact).to_be_visible()
                            expect(page.locator("#hha-results")).to_have_attribute("data-rows","3")
                            assert [b.inner_text() for b in page.locator("#hha-results tbody tr td:first-child button").all()] == ["3","4","15"]
                            with page.expect_download() as event:
                                page.get_by_role("button",name="Export matching home health observations",exact=True).click()
                            with event.value.path().open(encoding="utf-8-sig",newline="") as f:
                                assert list(csv.reader(f)) == expected
                            page.screenshot(path=out/f"{width}-provider-tag.png",full_page=True)
                            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                            page.go_back()
                            expect(link).to_have_attribute("href",tagroute)
                            page.go_forward()
                            expect(exact).to_be_visible()
                            page.get_by_role("link",name="Return to home health dossier",exact=True).click()
                            expect(link).to_have_attribute("href",tagroute)
                            page.goto(base+"?utm_source=chatgpt.com"+tagroute)
                            expect(exact).to_be_visible()
                            page.reload()
                            expect(page.locator("#hha-results")).to_have_attribute("data-rows","3")
                            bad=[tagroute.replace("state=AL","state=AK"),tagroute+"&row=3",
                                 tagroute.replace(EDITION,"0"*64),tagroute.replace("017000","999999")]
                            for wrong in bad:
                                page.goto(base+"?utm_source=chatgpt.com"+wrong)
                                expect(page.get_by_text("No broader results or compliance status are inferred.",
                                                        exact=False)).to_be_visible()
                                expect(page.locator("#hha-results")).to_have_count(0)
                            page.goto(base+"#hha-regulatory?state=AL&q=G0682&kind=nonmemo_tag")
                            expect(page.locator("#hha-results")).to_have_attribute("data-rows","95")
                            widths.append(width)
                        except Exception:
                            page.screenshot(path=out/f"{width}-failure.png",full_page=True)
                            raise
                        finally:
                            ctx.close()
            finally:
                server.shutdown()
                thread.join()
    (out/"report.json").write_text(json.dumps({"status":"PASS","widths":widths,"js":JS,
                "site": "AL/017000","ordinals":[3,4,15],"export_columns":33,
                "statewide_count":95,"external_network":False},indent=2)+"\n")


if __name__ == "__main__":
    main()
