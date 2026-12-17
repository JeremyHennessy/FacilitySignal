from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import json,hashlib,csv,threading
from urllib.parse import urlencode,parse_qs,urlsplit
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
class Local(SimpleHTTPRequestHandler):
 def log_message(self,*args): pass
server=ThreadingHTTPServer(('127.0.0.1',0),Local)
threading.Thread(target=server.serve_forever,daemon=True).start()
root=f'http://127.0.0.1:{server.server_port}/FacilitySignal/product/'
out=Path("review")
out.mkdir(exist_ok=True)

pin="4522aff6cf8242a7315814d1629c58729c2a17971038b51a3e717780ca8e4dda"
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in (390,768,1024,1440,1920,2560,3440):
  for utm in ("","?utm_source=chatgpt.com"):
   page=browser.new_page(viewport=dict(width=width,height=920),service_workers="block")
   page.set_default_timeout(30000)
   base=root+utm+'#additional-regulatory?'
   params=dict(sid="FS-031",ccn="10G087",event="HWLQ11",date="2025-07-30",edition=pin)
   with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(base+urlencode(params))
   assert hashlib.sha256(response.value.body()).hexdigest()=="5bb5b5ed690884c37ad5830d9c9167d7919e6689dbca9e60a80c698e427887d4"
   card=page.locator("#extension-qcor-history[data-ready=true]")
   expect(card.locator("tbody tr")).to_have_count(3,timeout=25000)
   card.get_by_role("link",name="Open ICF-IID source observation 61928",exact=True).press("Enter")
   expect(card.locator("tbody tr")).to_have_count(1)
   page.reload()
   expect(card.locator("tbody tr")).to_contain_text("Memo (not a deficiency citation)",timeout=25000)
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
   card.evaluate("e=>e.scrollIntoView({block:'start'})")
   page.screenshot(path=out/f"{width}-icf-{bool(utm)}.png")
   with page.expect_download() as dl:card.get_by_role("button",name="Export this exact ICF-IID observation",exact=True).click()
   row,=list(csv.DictReader(dl.value.path().open(encoding="utf-8-sig")))
   assert row['source_ccn']=='10G087' and row['source_sha256']==pin and row['source_state']=='' and list(row.values())[-4:]==['61928','HWLQ11','2025-07-30','memo']
   card.get_by_role("link",name="Back to this exact survey group",exact=True).click()
   expect(card.locator("tbody tr")).to_have_count(3)
   page.goto(base+urlencode(dict(params,observation="61928",ccn="45H307")))
   expect(page.locator("main")).to_contain_text("No other record was substituted.")
   page.close()
server.shutdown()
