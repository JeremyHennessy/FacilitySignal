"""Use a local restored Pages bundle with the candidate product installed."""
import csv
import sys
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

url = sys.argv[1]
if urlparse(url).hostname not in ("localhost", "127.0.0.1") or not url.endswith("/FacilitySignal/product/"):
    raise ValueError("Use local restored Pages URL")
with sync_playwright() as pw:
 b = pw.chromium.launch(executable_path=sys.argv[2] if len(sys.argv)>2 else None)
 p = b.new_page()
 p.set_default_timeout(15000)
 def go(h):
  p.goto(url+h)
  p.wait_for_function("v=>['error',v].includes(document.querySelector('main').dataset.ready)",arg=h.split('?')[0][1:])
  if p.locator("main").get_attribute("data-ready")=="error":raise Exception(p.locator("main").inner_text())
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),h
 for w in [390,768,1024,1440,1920,2560,3440]:
  p.set_viewport_size(dict(width=w,height=1000))
  for view in ['home','inspections','markets','financials']:
   go('#'+view)
   assert p.locator("#primary a[aria-current=page]").count()==1
   if view=='home':assert sum(int(i.replace(',','')) for i in p.locator('.category-list strong').all_text_contents())==48004
  print(w)
 for h in ['#facility?source=nursing&state=VA&ccn=495096','#facility?source=hospital&state=NY&ccn=330204']:
  go(h)
  assert p.locator(".client-jump-group").first.get_by_text("Source identity",exact=True).count()==1
 go('#inspections')
 for h in p.locator('.topic-list a').evaluate_all('a=>a.map(x=>x.hash)'):
  go(h)
  print(h,p.locator('main h1').inner_text())
  assert p.get_by_text("Export jurisdiction summary").count()==1
  p.locator('details').filter(has_text='Review findings by jurisdiction').locator('summary').click()
  a=p.locator('details table tbody tr').first
  count=a.locator('td').nth(1).inner_text()
  state=a.locator('a').get_attribute('href')
  go(state)
  assert p.get_by_text('Historical citation rows',exact=True).locator('..').locator('dd').inner_text()==count
  with p.expect_download() as d:p.get_by_text("Download all matching findings (CSV)").click()
  assert sum(1 for r in csv.reader(open(d.value.path(),encoding='utf-8-sig')))-1==int(count.replace(',',''))
  print('matched',state,count)
 for w in [390,768,1024,1440,1920,2560,3440]:
  p.set_viewport_size(dict(width=w,height=940))
  for tag in ['','?utm_source=chatgpt.com']:
   p.goto(url+tag+'#home')
   for warm in [0,1]:
    if warm:p.reload()
    p.locator('main[data-ready=home]').wait_for()
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert p.locator('#primary a').count()==7
    assert p.locator('#primary').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    assert p.locator('#primary a').evaluate_all('aa=>aa.every(a=>a.getBoundingClientRect().height>=43.5)'),w
  print(w)
 go('#home')
 for link,total in p.locator('.category-list a').evaluate_all('a=>a.map(x=>[x.hash,x.querySelector("strong").textContent])'):
  go(link)
  assert p.get_by_role('heading',name=total+' matching source records',exact=True).count()==1
 p.locator('#global-search input').fill('330204')
 p.locator('#global-search button').click()
 p.get_by_text('Save these filters',exact=True).click()
 p.locator('input[name=searchName]').fill('Bellevue')
 p.get_by_text('Save search',exact=True).click()
 p.get_by_text('Saved in My portfolio.',exact=True).wait_for()
 h=p.url
 go('#portfolio')
 p.reload()
 p.get_by_text('Bellevue',exact=True).click()
 p.wait_for_url(h)
 print('Reopened',h)
 go('#portfolio')
 p.get_by_label('Remove search Bellevue').click()
 assert not p.get_by_text('Bellevue',exact=True).count()
 print('Removed')
