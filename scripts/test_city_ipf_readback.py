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

sites=[("row-sknr-3873_pkvy","NORTH CENTRAL BRONX HOSPITAL","BRONX","10467"),("row-8z89~aafy.e6wk","JAMAICA HOSPITAL MEDICAL CENTER","QUEENS","11418"),("row-2mrz~49ni.93bv","FLUSHING HOSPITAL MEDICAL CENTER","QUEENS","11355")]
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in [390,768,1024,1440,1920,2560,3440]:
  for utm in ("","?utm_source=chatgpt.com"):
   page=browser.new_page(viewport=dict(width=width,height=940),service_workers="block")
   base=root+utm+"#commercial?context=building-water&"
   with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(base+"site=row-irzf.9xyj~vrbb")
   assert hashlib.sha256(response.value.body()).hexdigest()=="e10a673eeb4f0ff7a2776153fd0eb67bdb99b93cb0c5118a09054a318a900f41"
   for key,name,boro,zip in sites:
    label="Street address not reported · "+boro+", "+zip
    expect(page.locator('select[name=other] option[value="'+key+'"]')).to_have_text(name+" · "+label)
   for key,name,boro,zip in sites:
    label="Street address not reported · "+boro+", "+zip
    page.goto(base+urlencode(dict(q=name)))
    result=page.locator('main tbody tr').filter(has=page.get_by_role("link",name=name,exact=True)).filter(has_text=label)
    expect(result).to_contain_text(label)
    with page.expect_download() as dl:page.get_by_role("button",name="Export matching sites CSV").click()
    row,=[r for r in csv.DictReader(dl.value.path().open(encoding="utf-8-sig")) if r["row"]==key]
    assert row['address']==row['bin_bbl']=='' and row['boro']==boro and row['zipcode']==zip
    result.get_by_role("link",name=name,exact=True).click()
    item=page.locator("main dd").filter(has_text=label).first
    expect(item).to_be_visible()
    expect(page.locator('main')).to_contain_text('This city site record has no usable building and tax lot pair.')
    assert not page.get_by_role('button',name='Review building changes').count()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    if key==sites[0][0]:
     item.evaluate("e=>e.scrollIntoView({block:'center'})")
     page.screenshot(path=out/f"{width}-street-{bool(utm)}.png")
   page.close()
server.shutdown()
