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
raw=Path('FacilitySignal/web/institutional-water/evidence.json').read_bytes()
d=json.loads(raw)
site=next(s for s in d['sites'] if d['properties'].get(s[-2],{}).get('FS-094'))
r=d['properties'][site[-2]]['FS-094'][0]
r[0]='fiction-001'
r[-1]='Example'
fake=json.dumps(d,separators=(',',':')).encode()
pin=hashlib.sha256(fake).hexdigest()
js=Path('FacilitySignal/product/product.js').read_text().replace('__DIGEST__',pin)
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in [390,1440,768,1024,1920,2560,3440]:
  page=browser.new_page(viewport=dict(width=width,height=900),service_workers='block')
  page.route('**/product.js*',lambda r:r.fulfill(body=js,content_type='application/javascript'))
  page.route('**/nyc-property-refresh/evidence.json*',lambda r:r.fulfill(body=fake,content_type='application/json'))
  page.set_default_timeout(6000)
  page.on('pageerror',lambda e:print(e))
  page.goto(root+'#commercial?'+urlencode(dict(context='building-water',site=site[0])))
  measure="()=>[innerWidth,document.documentElement.scrollWidth,Array.from(document.querySelectorAll('main *')).filter(e=>e.getBoundingClientRect().right>innerWidth+1).slice(0,6).map(e=>[e.tagName,e.className,e.getBoundingClientRect().right,e.textContent.slice(0,40)])]"
  page.get_by_text('Review building changes',exact=True).wait_for()
  print('Before',page.evaluate(measure),flush=True)
  page.get_by_text('Review building changes',exact=True).click()
  export=page.get_by_text('Export building changes CSV',exact=True)
  with page.expect_download() as dl:export.click()
  rows=list(csv.DictReader(dl.value.path().open(encoding='utf-8-sig')))
  assert len(rows)==2 and rows[0]['evidence_sha256']==pin and rows[1]['evidence_sha256']==hashlib.sha256(raw).hexdigest(),rows[:1]
  print('After',page.evaluate(measure),flush=True)
  export.evaluate("e=>e.scrollIntoView({block:'center'})")
  page.screenshot(path=out/f'{width}-compare.png')
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
  for item in rows:
   page.goto(item['record_url'])
   expect(page.locator('#water-exact-record')).to_contain_text(item['row'])
  print(width,'PASS',flush=True)
  page.close()
server.shutdown()
