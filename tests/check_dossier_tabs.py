"""Exercise exact provider profiles against a restored local Pages build."""
import sys,json
from pathlib import Path
from urllib.parse import parse_qs,urlparse
from playwright.sync_api import sync_playwright
url=sys.argv[1]
assert urlparse(url).hostname in ('127.0.0.1','localhost')
root=Path(__file__).resolve().parents[1]/'web/public-directory'
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=sys.argv[2] if len(sys.argv)>2 else None)
 p=b.new_page()
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 for w in [390,768,1024,1440,1920,2560,3440]:
  p.set_viewport_size(dict(width=w,height=960))
  for source in ['nursing','hospital','long-term-hospital','rehabilitation','home-health','hospice','dialysis']:
   r=json.loads((root/(source+'.json')).read_text())['records'][0]
   state,ccn={'nursing':('AL','015456'),'hospital':('NY','330204')}.get(source,(r['state'],r['ccn']))
   route=url+'#facility?source='+source+'&state='+state+'&ccn='+ccn
   p.goto(route)
   p.locator('main[data-ready=facility]').wait_for(timeout=15000)
   tabs=p.locator('.dossier-topics button')
   assert tabs.count()==9
   for i in range(9):
    tab=tabs.nth(i)
    tab.click()
    target=tab.get_attribute('aria-controls')
    assert p.locator('.dossier-answer:visible').count()==1
    pane=p.locator('#'+target)
    assert pane.is_visible() and tab.get_attribute('aria-selected')=='true'
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth'),(w,source,target)
    if source in ('nursing','hospital') and i==2:
     assert pane.locator('table a').count()
     p.reload()
     pane.wait_for()
     assert pane.locator('table a').first.inner_text()==('F0880' if source=='nursing' else 'A0750')
     pane.locator('table a').first.click()
     p.locator('#nursing-finding-water-guidance' if source=='nursing' else '#hospital-water-guidance').wait_for()
     p.go_back()
     pane.wait_for()
     # The visible return link must work without relying on browser history.
     finding=pane.locator('table a').first
     exact=finding.get_attribute('href')
     finding.click()
     back=p.get_by_role('link',name='Back to water and infection control',exact=True)
     back.wait_for()
     expected='#facility?source='+source+'&state='+state+'&ccn='+ccn+'&section=water'
     assert back.get_attribute('href')==expected
     back.click()
     pane.wait_for()
     assert p.url.endswith(expected)
     assert pane.locator('table a').first.get_attribute('href')==exact
     assert parse_qs(p.url.split('?',1)[1])['ccn']==[ccn]
   tabs.last.press('ArrowRight')
   assert tabs.first.get_attribute('aria-selected')=='true'
   assert not errors, errors
   print(w,source)
