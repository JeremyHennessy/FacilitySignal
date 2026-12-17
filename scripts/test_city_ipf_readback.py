from playwright.sync_api import sync_playwright
from pathlib import Path
import hashlib
base='https://jeremyhennessy.github.io/FacilitySignal/product/'
with sync_playwright() as pw:
 b=pw.chromium.launch()
 p=b.new_page(viewport=dict(width=2560,height=960))
 responses=[]
 p.on('response',lambda r:responses.append(r) if 'remaining-vha-behavioral-vha-unlinked-' in r.url or '/product/product.js?' in r.url else None)
 p.goto(base+'#hospital-final-catalog?kind=remaining-vha-behavioral&state=')
 p.locator('main[data-ready= "hospital-final-catalog"]').wait_for(timeout=45000)
 assert p.locator('#final-catalog-research-results tbody tr').count()==25
 seen=set()
 for r in responses:
  name=r.url.split('?')[0].split('/')[-1]
  if r.status!=200:
   print('ERROR',name,r.status)
   continue
  digest=hashlib.sha256(r.body()).hexdigest()
  if name=='product.js':assert digest=='5831545ccc0f1923879a4688128481fff7dee15d30203e8d5157b9b4206cd554'
  else:assert digest==hashlib.sha256(Path('FacilitySignal/web/cms-hospital-remaining-vha/shards',name).read_bytes()).hexdigest()
  seen.add(name)
  if name.endswith(('OR.json','KS.json','.js')):print('TARGET',name,r.status,digest)
 assert len(seen)==50,len(seen)
 print('CHECKED',len(seen))
 p.screenshot(path='review/vha.png')
