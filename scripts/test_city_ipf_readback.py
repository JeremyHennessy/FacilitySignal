from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import json,hashlib,csv,threading
from urllib.parse import urlencode,parse_qs,urlsplit
import os,base64,io
from PIL import Image
root='https://jeremyhennessy.github.io/FacilitySignal/product/'
out=Path(os.environ['RUNNER_TEMP'])/'public-check'
out.mkdir(exist_ok=True)

with sync_playwright() as p,p.chromium.launch() as browser:
 request=browser.new_context().request
 prefix="https://jeremyhennessy.github.io/FacilitySignal/web/cms-qcor-hospice/"
 m=request.get(prefix+"manifest.json")
 assert hashlib.sha256(m.body()).hexdigest()=="2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3"
 vi=m.json()['shards']['VI']
 r=request.get(prefix+"shards/VI.json?v="+vi['sha256'][:16])
 print("TARGET",r.status,vi['rows'],hashlib.sha256(r.body()).hexdigest())
 assert r.status==200 and hashlib.sha256(r.body()).hexdigest()==vi["sha256"]
 for w in [390,1440,768]:
  page=browser.new_page(viewport=dict(width=w,height=940),service_workers='block')
  page.on("response",lambda r: print("HTTP",r.status,urlsplit(r.url).path) if r.status>=400 else None)
  page.on("requestfailed",lambda r:print("failed",urlsplit(r.url).path,r.failure))
  with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(root+"#hospice-regulatory?state=AL")
  assert hashlib.sha256(response.value.body()).hexdigest()=="5bb5b5ed690884c37ad5830d9c9167d7919e6689dbca9e60a80c698e427887d4"
  page.locator("#hospice-results").wait_for()
  page.goto(root+"#hospice-regulatory?state=all")
  page.locator('main[data-ready=hospice-regulatory]').wait_for(timeout=90000)
  page.screenshot(path=out/f"{w}-hospital-state.png")
  assert page.locator("#hospice-results").get_attribute("data-rows")=="78509"
  print('TARGET',w,'78509')
  page.screenshot(path=out/f'{w}-hospice-national.png')
  page.close()
