import csv,json,threading,http.server,functools
from playwright.sync_api import sync_playwright
s=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(http.server.SimpleHTTPRequestHandler,directory='.'))
threading.Thread(target=s.serve_forever,daemon=True).start()
base=f'http://127.0.0.1:{s.server_port}/FacilitySignal/product/'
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
  p.set_default_timeout(12000)
  p.on('pageerror',lambda e: print(str(e)[:200]))
  p.goto(base+'#commercial?context=building-water')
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
  p.close()
