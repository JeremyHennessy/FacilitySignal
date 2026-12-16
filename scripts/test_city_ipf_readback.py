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

pin="6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56"
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in [390,768,1024,1440,1920,2560,3440]:
  for utm in ('','?utm_source=chatgpt.com'):
   page=browser.new_page(viewport=dict(width=width,height=900),service_workers='block')
   page.set_default_timeout(15000)
   url=root+utm+'#hha-regulatory?state=NC'
   with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:
    page.goto(url)
   assert hashlib.sha256(response.value.body()).hexdigest()=="94bf2b2911f98d837c1e5cf06fb6ad74844002fc87b240733670be9c51a03f82"
   page.locator('#hha-results tbody tr').first.get_by_role('button',name='70314',exact=True).click()
   link=page.get_by_role('link',name='Open permanent observation link')
   ref=link.get_attribute('href')
   assert parse_qs(ref.partition('?')[2])==dict(state=['NC'],row=['70314'],edition=[pin])
   link.click()
   detail=page.locator('#hha-row-detail')
   expect(detail).to_have_attribute('data-ordinal','70314')
   page.reload()
   expect(page.locator('#hha-results')).to_have_attribute('data-rows','1')
   expect(detail.locator('tbody tr')).to_have_count(30)
   expect(detail).to_contain_text('1D6959-H1')
   detail.scroll_into_view_if_needed()
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
   page.screenshot(path=out/f'{width}-hha-{bool(utm)}.png')
   with page.expect_download() as dl:page.get_by_role('button',name='Export matching home health observations').click()
   row,=list(csv.DictReader(dl.value.path().open(encoding='utf-8-sig')))
   assert row['source_ordinal']=='70314' and row['state_code']=='NC' and row['source_sha256']==pin and row['survey_event']=='1D6959-H1'
   for stale in [ref.replace(pin,"0"*64),ref+"&row=70314",ref.replace("state=NC","state=NY")]:
    page.goto("about:blank")
    page.goto(root+utm+stale)
    expect(page.locator('#hha-regulatory-history')).to_contain_text('does not identify a retained home health source observation')
    assert not page.locator('#hha-results').count()
   page.close()
server.shutdown()
