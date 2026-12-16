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
def check(page,width,utm):
 base=root+utm
 page.goto(base+"#hospital-catalog-quality?kind=catalog-ipf-facility&state=NC")
 search=page.locator('input[name=catalog_q]')
 search.fill("MEMORIAL MISSION")
 sort=page.locator('select[name=catalog_sort]')
 sort.select_option('field:1')
 page.get_by_role('button',name='Apply ASC/IPF filters',exact=True).click()
 result=page.locator('#catalog-research-results')
 row=result.locator('tbody tr').filter(has_text='940').first
 link=row.locator('a').first
 expect(link).to_be_visible()
 back=page.url.split('#')[1]
 assert 'MEMORIAL+MISSION' in back and 'field%3A1' in back,back
 assert 'ccn=340002' in link.get_attribute('href')
 link.click()
 ret=page.get_by_role('link',name='Back to research',exact=True).first
 expect(ret).to_have_attribute('href','#'+back)
 ret.click()
 expect(search).to_have_value("MEMORIAL MISSION")
 expect(sort).to_have_value("field:1")
 expect(link).to_be_visible()
 page.reload()
 expect(link).to_be_visible()
 row.scroll_into_view_if_needed()
 assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
 page.screenshot(path=out/f'{width}-ipf{bool(utm)}.png')
 for folder in ['institutional-water','nyc-property-refresh']:
  raw=Path('FacilitySignal/web',folder,'evidence.json').read_bytes()
  d=json.loads(raw)
  pin=hashlib.sha256(raw).hexdigest()
  for sid in ['FS-094','FS-185','FS-186','FS-191','FS-192']:
   site=next(s for s in d['sites'] if d['properties'].get(s[-2],{}).get(sid))
   r=d['properties'][site[-2]][sid][0]
   ref=dict(context='building-water',site=site[0],family=sid,record=r[0],pack=pin)
   page.goto(base+'#commercial?'+urlencode(ref))
   card=page.locator('#water-exact-record')
   expect(card).to_contain_text(r[0])
   with page.expect_download() as download:
    card.get_by_role('button',name='Export exact city record CSV').click()
   with open(download.value.path(),encoding='utf-8-sig') as f:item,=csv.DictReader(f)
   assert item['evidence_sha256']==pin and item['building_lot']==site[-2] and item['row']==r[0]
   if sid=='FS-094' and not utm:page.screenshot(path=out/f'{width}-{folder}.png')
   if sid=='FS-192':
    page.goto(base+'#commercial?'+urlencode(dict(context='building-water',view='permits',record=r[0],pack=pin)))
    expect(page.locator('#city-permit')).to_contain_text(r[0])
 print(width,utm,'pass',flush=True)
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in [390,1440,768,1024,1920,2560,3440]:
  for utm in ('','?utm_source=chatgpt.com'):
   ctx=browser.new_context(viewport=dict(width=width,height=900),service_workers='block')
   page=ctx.new_page()
   page.set_default_timeout(9000)
   try:check(page,width,utm)
   except Exception:
    print(page.url,page.locator('main').inner_text()[:460],flush=True)
    raise
   finally:ctx.close()
server.shutdown()
