import csv,json,threading,http.server,functools
from playwright.sync_api import sync_playwright
import hashlib
base='https://jeremyhennessy.github.io/FacilitySignal/product/'
d=json.load(open('FacilitySignal/web/nyc-property-refresh/evidence.json'))
expected={}
for pair in {x[-2] for x in d['sites'] if d['properties'].get(x[-2],{}).get('FS-094')}:
 for i,k in enumerate(('FS-094','FS-095')):
  for r in d['properties'][pair].get(k,[]):
   key=(pair,str(r[d['columns'][k].index('system_id')] or '').strip())
   expected.setdefault(key,[0,0])[i]+=1
def download(name,tag):
 btn=p.get_by_role('button',name=name,exact=True)
 btn.evaluate("e=>e.scrollIntoView({block:'center'})")
 assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
 p.screenshot(path=f'review/{w}-{tag}.png')
 with p.expect_download() as event:btn.click()
 with open(event.value.path(),encoding='utf-8-sig') as f:return list(csv.DictReader(f))
with sync_playwright() as pw:
 b=pw.chromium.launch(args=['--no-sandbox'])
 for w in [390,768,1024,1440,1920,2560,3440]:
  p=b.new_page(viewport=dict(width=w,height=960))
  p.set_default_timeout(45000)
  recorded=[]
  p.on('response',lambda response:recorded.append(response) if '/product/product.js?' in response.url else None)
  p.on('response',lambda response:print("HTTP",response.status,response.url.split("?")[0],flush=True) if response.status>=400 and response.url.startswith("https://jeremyhennessy.github.io/FacilitySignal/") else None)
  p.on('requestfailed',lambda request:print("FAILED",request.url.split("?")[0],request.failure,flush=True) if request.url.startswith("https://jeremyhennessy.github.io/FacilitySignal/") else None)
  p.on('pageerror',lambda e: print(str(e)[:200]))
  p.goto(base+'#commercial?context=building-water')
  assert recorded and hashlib.sha256(recorded[-1].body()).hexdigest()=='70e7434cc5617fd27d4116370253fe139e90eef748e563d9946ca080b7a6964e'
  p.locator('select[name=family]').select_option('FS-094')
  p.get_by_role('button',name='Find city sites').click()
  a=download('Export cooling tower review CSV','towers')
  assert len(a)==len(expected) and {(r['building_lot'],r['system_id']):[int(r['registration_rows']),int(r['inspection_rows'])] for r in a}==expected
  p.goto(base+'#hospital-brief?source=hospital&state=NY&ccn=330204')
  rows=download('Download hospital evidence brief CSV','brief')
  vals=[r['value'] for r in rows if r['evidence_section']=='NYC address candidates']
  assert vals[:3]==['2','10','3'],vals
  p.get_by_role('heading',name='NYC address candidates').evaluate("e=>e.scrollIntoView({block:'center'})")
  p.screenshot(path=f'review/{w}-brief.png')
  p.goto(base+'#additional-regulatory?sid=FS-031&ccn=10G087&event=HWLQ11&date=2025-07-30&edition=4522aff6cf8242a7315814d1629c58729c2a17971038b51a3e717780ca8e4dda')
  links=download('Export ICF-IID group with source links','links')
  assert [r['source_ordinal'] for r in links]==['61928','61929','61930']
  print(w,len(a),vals,len(links),flush=True)
  p.goto(base+'#historical-reports?source=hospital&finance=maintenance'+('' if w==1440 else '&state=NY'))
  matrix=download('Export all 38 measures for matching reports','finance')
  def raw(file):
   return json.load(open('FacilitySignal/web/'+file+'.json'))['records']
  costs={tuple(k):v for k,v,_ in raw('cms-hospital-fy2024/property-periods') if w==1440 or k[2]=='NY'}
  detail={tuple(k):v for k,v in raw('cms-hospital-fiscal-detail/statement')}
  assert len(matrix)==len(costs)>25
  for r in matrix:
   k=tuple(r[c] for c in ['report_key','ccn','state','period_begin','period_end'])
   v=detail[k]
   assert list(r.values())[6:44]==['' if x is None else str(int(float(x))) for x in costs.pop(k)+v[15:]+v[:15]],k
   assert r['report_url'].startswith(base+'#historical-report?') and 'report='+k[0] in r['report_url']
  assert not costs
  print('FINANCIAL',w,len(matrix),flush=True)
  p.goto(matrix[0]['report_url'])
  p.locator('main[data-ready=historical-report]').wait_for()
  p.get_by_role('button',name='Export all 38 financial measures CSV',exact=True).wait_for()
  p.goto(base+'?utm_source=chatgpt.com#historical-reports?source=hospital&finance=maintenance&state=NY')
  p.get_by_role('button',name='Export all 38 measures for matching reports',exact=True).wait_for()
  p.reload()
  again=download('Export all 38 measures for matching reports','warm')
  assert len(again)==66
  assert hashlib.sha256(recorded[-1].body()).hexdigest()=='70e7434cc5617fd27d4116370253fe139e90eef748e563d9946ca080b7a6964e'
  print("WARM",w,len(again),flush=True)
  p.goto(base+'#facility-brief?source=nursing&state=VA&ccn=495096')
  individual=download("Download evidence brief CSV","nursing")
  def snfrows(rows):
   return [r for r in rows if r['evidence_section']=='Nursing costs and charges (USD)' and r['source_reference']=='1404701']
  amounts=snfrows(individual)
  assert len(amounts)==10 and amounts[0]['value']=='14846029' and amounts[1]['value']==amounts[2]['value']=='' and amounts[1]['evidence_state']=='not_reported' and amounts[2]['evidence_state']=='split_category',amounts
  p.get_by_role('heading',name='Nursing costs and charges (USD)',exact=True).evaluate("e=>e.scrollIntoView({block:'center'})")
  p.screenshot(path=f'review/{w}-nursing.png')
  p.goto(base+'#compare?providers=nursing%3AVA%3A495096%3A36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce%7Chospital%3ANY%3A330204%3A222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a')
  combined=download("Download combined evidence CSV","combined")
  assert [{k:r[k] for k in amounts[0]} for r in snfrows(combined)]==amounts
  assert [r['value'] for r in combined if r['evidence_section']=='NYC address candidates']==vals
  print("BRIEF",w,len(amounts),flush=True)
  p.close()
