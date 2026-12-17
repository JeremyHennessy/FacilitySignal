from playwright.sync_api import sync_playwright
from pathlib import Path
import hashlib
base='https://jeremyhennessy.github.io/FacilitySignal/product/'
with sync_playwright() as pw:
 b=pw.chromium.launch()
 p=b.new_page(viewport=dict(width=1440,height=960))
 responses=[]
 p.on('response',lambda r:responses.append(r) if '/cms-qcor-hha-factual/' in r.url or '/product/product.js?' in r.url else None)
 p.goto(base+'#hha-regulatory?state=all')
 p.locator('#hha-regulatory-history[data-jurisdiction="all"][data-ready="true"],#hha-regulatory-history[data-ready="error"]').wait_for(timeout=120000)
 
 seen=set()
 for r in responses:
  name=r.url.split('?')[0].split('/')[-1]
  if r.status!=200:
   print('ERROR',name,r.status)
   continue
  digest=hashlib.sha256(r.body()).hexdigest()
  if name=='product.js':assert digest=='5831545ccc0f1923879a4688128481fff7dee15d30203e8d5157b9b4206cd554'
  else:assert digest==hashlib.sha256(Path('FacilitySignal/web/cms-qcor-hha-factual',r.url.split("?")[0].split("cms-qcor-hha-factual/")[-1]).read_bytes()).hexdigest()
  seen.add(name)
  if name.endswith(('OR.json','KS.json','.js')):print('TARGET',name,r.status,digest)
 assert len(seen)==57,len(seen)
 assert p.locator('#hha-results').get_attribute('data-rows')=='134770'
 print('CHECKED',len(seen))
 p.screenshot(path='review/hha.png')
