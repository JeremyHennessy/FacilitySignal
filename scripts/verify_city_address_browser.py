"""Read-only exact candidate browser qualification on the accepted public Pages pack."""
import argparse
import csv
import hashlib
import json
import shutil
import tarfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import quote

from playwright.sync_api import expect, sync_playwright

TAR = "abe0cb7fa109e64631b6c68061b2e7d6f41855f4403fd20c712bdf0d47fe4951"
JS = "e10a673eeb4f0ff7a2776153fd0eb67bdb99b93cb0c5118a09054a318a900f41"
HTML = "7cc1bbb281ac3e0c8e52bce542698c910b1e4fdf"
WATER = "02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b"
OLD = "2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc"
WIDTHS = (390,768,1024,1440,1920,2560,3440)
FLUSH = "FLUSHING HOSPITAL MEDICAL CENTER"
LEN = "LENOX HILL HOSPITAL"
FLUSH_ID = "row-2mrz~49ni.93bv"
LEN_ID = "row-tcc9_564m-k5gy"
LABEL = "Street address not reported · QUEENS, 11355"
UID = "b3939c6f4a4940039117bc7c49e997a9"
FRAG = "#commercial?context=building-water"

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def main():
    ap=argparse.ArgumentParser()
    for arg in ("pages","html","js","evidence"):
        ap.add_argument(arg,type=Path)
    a=ap.parse_args()
    assert sha(a.pages)==TAR and sha(a.js)==JS
    html=a.html.read_bytes()
    assert hashlib.sha1(f"blob {len(html)}\0".encode()+html).hexdigest()==HTML
    assert f"product.js?v={JS[:16]}".encode() in html
    a.evidence.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory() as tmp:
        site=Path(tmp)/"FacilitySignal";site.mkdir()
        with tarfile.open(a.pages,"r:") as t:
            t.extractall(site,filter="data")
        for asset,pin in [("nyc-property-refresh",WATER),("institutional-water",OLD)]:
            asset_path=site/"web"/asset/"evidence.json"
            assert sha(asset_path)==pin
            raw=json.loads(asset_path.read_text())
            source=next(dict(zip(raw["columns"]["FS-182"],r)) for r in raw["sites"] if r[0]==FLUSH_ID)
            assert source["uid"]==UID and source["address"] is None and not source["bin_bbl"] and not source["address_candidates"]
        shutil.copyfile(a.html,site/"product/index.html")
        shutil.copyfile(a.js,site/"product/product.js")
        reports=[]
        with ThreadingHTTPServer(("127.0.0.1",0),partial(Quiet,directory=tmp)) as srv:
            thread=Thread(target=srv.serve_forever,daemon=True)
            thread.start()
            origin=f"http://127.0.0.1:{srv.server_port}/"
            root=origin+"FacilitySignal/product/"
            try:
                with sync_playwright() as pw, pw.chromium.launch() as chrome:
                    for width in WIDTHS:
                        ctx=chrome.new_context(viewport={"width":width,"height":860},service_workers="block",accept_downloads=True)
                        ctx.route("**/*",lambda r:r.continue_() if r.request.url.startswith(origin) else r.abort())
                        page=ctx.new_page()
                        page.set_default_timeout(12000)
                        try:
                            page.goto(root+FRAG+"&q="+quote(FLUSH))
                            row=page.get_by_role("row").filter(has_text=FLUSH)
                            expect(row).to_have_count(1)
                            expect(row).to_contain_text(LABEL)
                            expect(row).not_to_contain_text(UID)
                            with page.expect_download() as download:
                                page.get_by_role("button",name="Export matching sites CSV",exact=True).click()
                            with download.value.path().open(encoding="utf-8-sig",newline="") as f:
                                r,=list(csv.DictReader(f))
                                assert r["uid"]==UID and r["address"]=="" and r["bin_bbl"]==""
                            row.get_by_role("link",name=FLUSH,exact=True).click()
                            expect(page.get_by_role("heading",name=FLUSH,exact=True)).to_be_visible()
                            expect(page.get_by_text(LABEL,exact=True)).to_be_visible()
                            expect(page.get_by_text(UID,exact=True)).to_be_visible()
                            expect(page.get_by_text("A usable building and lot pair was unavailable. No equipment has been assigned.",exact=True)).to_be_visible()
                            expect(page.get_by_text("This city site record has no usable building and tax lot pair. No equipment or inspection records can be linked by that identifier. Property title remains unverified.",exact=True)).to_be_visible()
                            expect(page.get_by_text("The city reports these records for the same building and tax lot.",exact=False)).to_have_count(0)
                            assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
                            page.screenshot(path=a.evidence/f"{width}-dossier.png",full_page=True)
                            page.go_back()
                            expect(row).to_contain_text(LABEL)
                            page.go_forward()
                            expect(page.get_by_text(LABEL,exact=True)).to_be_visible()
                            page.goto(root+"?utm_source=chatgpt.com"+FRAG+"&site="+LEN_ID)
                            expect(page.get_by_text("100 EAST 77 STREET, MANHATTAN, 10075",exact=True)).to_be_visible()
                            expect(page.get_by_text("The city reports these records for the same building and tax lot.",exact=False)).to_be_visible()
                            combo=page.get_by_role("combobox",name="Compare with another city site")
                            expect(combo.locator(f'option[value="{FLUSH_ID}"]')).to_have_text(FLUSH+" · "+LABEL)
                            combo.select_option(FLUSH_ID)
                            page.get_by_role("button",name="Compare sites",exact=True).click()
                            table=page.get_by_role("region",name="Property comparison",exact=True).get_by_role("table")
                            expect(table).to_contain_text(FLUSH)
                            expect(table.get_by_role("row").filter(has_text="Building / lot")).to_contain_text("Unresolved")
                            assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
                            page.screenshot(path=a.evidence/f"{width}-comparison.png",full_page=True)
                        except Exception:
                            page.screenshot(path=a.evidence/f"{width}-failure.png",full_page=True)
                            raise
                        finally:
                            ctx.close()
                        reports.append({"width":width,"list":True,"raw_csv":True,"dossier":True,"back_forward":True,"comparison":True,
                                        "source_row":FLUSH_ID,"street_missing":True,"unmatched_scope":True,"matched_scope":True})
            finally:
                srv.shutdown();thread.join()
    (a.evidence/"report.json").write_text(json.dumps({"status":"PASS","product_js":JS,"public_tar":TAR,
        "widths":reports,"no_external_requests":True},indent=2)+"\n")

if __name__=="__main__":
    main()
