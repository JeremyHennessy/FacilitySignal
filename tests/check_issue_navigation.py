"""Use a local restored Pages bundle with the candidate product installed."""
import csv
import sys
from urllib.parse import urlparse
from pathlib import Path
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
 import statistics,collections,json
 for src,query,filename,i in [('hospital','finance=maintenance','cms-hospital-fy2024/property-periods',0),('nursing','snf_cost=plant','cms-snf-expenses/statement',2),('hospital','finance=net_income','cms-hospital-fiscal-detail/statement',20)]:
  groups=collections.defaultdict(list)
  for record in json.load(open(str(Path(__file__).resolve().parents[1]/'web')+'/'+filename+'.json'))['records']:
   k,v=record[:2]
   groups['/'.join(k[3:])].append(None if v[i] is None else int(v[i]))
  p.set_viewport_size(dict(width=390,height=930))
  go('#historical-reports?source='+src+'&'+query)
  p.get_by_text('Compare reported amounts by fiscal period').click()
  p.locator('.evidence-breakdown').first.evaluate('el=>el.scrollIntoView()')
  assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
  with p.expect_download() as d:p.get_by_text('Export period comparison').click()
  data=list(csv.DictReader(open(d.value.path(),encoding='utf-8-sig')))
  print(src,query,len(groups),len(data),data[0])
  assert len(groups)==len(data)
  for row in data:
   vals=groups[row['period']]
   a=[v for v in vals if v is not None]
   assert len(vals)==int(row['reports']) and len(a)==int(row['reported'])
   assert (float(row['median_usd'])==statistics.median(a) if len(a)>=2 else not row['median_usd']),row
  print('verified',sum(len(v) for v in groups.values()))
 for w in [390,768,1024,1440,1920,2560,3440]:
  p.set_viewport_size(dict(width=w,height=930))
  go('#inspections')
  links=p.locator('.client-task-grid a').evaluate_all('a=>a.slice(0,6).map(x=>x.hash)')
  assert len(links)==6
  if w==390:
   for h in links:
    go(h);assert not p.locator('main .error').count()
   for f in ['FS-094','FS-095']:
    go('#sources?id='+f)
    assert p.locator("main a[href*='family="+f+"']").count()==1
  go('#commercial?context=nursing-systems&topic=sprinkler&state=CA')
  d=p.locator('details').filter(has_text='Compare survey years and reported tags').first
  d.locator('summary').click()
  d.locator("#survey-tags").wait_for(state="visible")
  d.scroll_into_view_if_needed()
  assert p.evaluate("document.documentElement.scrollWidth<=innerWidth")
  for i in [0,1]:
   table=d.locator('table').nth(i)
   table.wait_for(state="visible")
   totals=table.locator('tbody tr td:nth-child(2)').all_text_contents()
   assert sum(int(x.replace(',','')) for x in totals)==2729
   if w==390:
    a=table.locator('a').first.get_attribute('href')
    go(a)
    assert p.get_by_text('Historical citation rows',exact=True).locator('..').locator('dd').inner_text()==totals[0]
    print(a,totals[0])
    go('#commercial?context=nursing-systems&topic=sprinkler&state=CA')
    d.locator('summary').click()
  print(w)
 import json,collections
 data=json.load(open(Path(__file__).resolve().parents[1]/'web/nyc-property-refresh/evidence.json'))
 expected={r[0]:(pair,r) for pair,s in data['properties'].items() for r in s.get('FS-095',[])}
 h='#commercial?context=building-water&family=FS-095'
 for w in [390,768,1024,1440,1920,2560,3440]:
  p.set_viewport_size(dict(width=w,height=940))
  go(h)
  d=p.locator("details").filter(has_text="Review inspection rows by reported violation type").first
  d.locator(':scope > summary').click()
  found=set()
  for part in d.locator('details').all():
   part.locator('summary').click()
   part.locator('table').wait_for()
   assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
   if part.locator('summary').inner_text().startswith("Critical"):
    part.evaluate('e=>e.scrollIntoView()')
    first=part.locator('tbody a').first.get_attribute('href')
    part.get_by_text('More records').click()
    assert first!=part.locator('tbody a').first.get_attribute('href')
    part.get_by_text('Previous records').click()
    assert first==part.locator('tbody a').first.get_attribute('href')
   with p.expect_download() as dl:part.get_by_text('Export these inspection rows').click()
   items=list(csv.DictReader(open(dl.value.path(),encoding='utf-8-sig')))
   for row in items:
    pair,raw=expected[row['row']]
    assert row['row'] not in found and pair==row['building_lot']
    assert [row[k] for k in data['columns']['FS-095']]==[str(x or '') for x in raw]
    from urllib.parse import unquote
    assert 'record='+row['row'] in unquote(row['source_row_url']), (row['row'],row['source_row_url'])
    found.add(row['row'])
   part.locator('summary').click()
  assert found==set(expected),len(found)
  p.goto(url+first)
  p.wait_for_function("()=>document.querySelector('main').dataset.ready==='commercial'")
  print(w,len(found),first[:100],p.locator('main .error').count())
  assert unquote(first).split('record=')[1].split('&')[0] in p.locator('main').inner_text()
