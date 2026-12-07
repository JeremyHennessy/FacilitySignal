"""Synthetic browser diagnostic only; not an actual FacilitySignal release gate.
Run with Playwright installed and Chromium at /usr/bin/chromium. Do not use this
probe to relax the original product acceptance assertions.
"""
import json
from playwright.sync_api import sync_playwright, expect
HTML='''<style>.table-scroll{overflow:auto;max-width:100%;border:1px solid #ccc;border-radius:7px}.table-scroll table{width:100%;border-collapse:collapse;min-width:560px;font-size:.88rem;text-align:left}.table-scroll th{padding:11px 14px;white-space:nowrap}.table-scroll td{padding:13px 14px;border-top:1px solid #ccc;vertical-align:top}</style><div style="width:510px"><div class="table-scroll" role="region" aria-label="Clinical original source fields" tabindex="0"><table><thead><tr><th>Original source field</th><th>Published value</th><th>Source field unit / semantics</th><th>Footnote definition</th></tr></thead><tbody><tr><td>synthetic</td><td>synthetic</td><td>synthetic</td><td>synthetic</td></tr></tbody></table></div></div>'''
# Same native actions and strict final assertion as current test; synthetic fixture, not production.
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
 out={'browser':b.version,'fixture':'synthetic HTML, exact table styles/header and helper actions; no production bytes','cases':[]}
 for mode in ('original','settled-before-end'):
  pg=b.new_page(viewport={'width':768,'height':900})
  for i in range(3):
   pg.set_content(HTML); region=pg.get_by_role('region',name='Clinical original source fields')
   expect(region).to_have_count(1);expect(region).to_have_attribute('role','region');expect(region).to_have_attribute('aria-label','Clinical original source fields');expect(region).to_have_attribute('tabindex','0');region.scroll_into_view_if_needed();region.evaluate('el=>el.scrollLeft=0');region.focus();assert region.evaluate('el=>document.activeElement===el')
   assert region.evaluate('el=>el.scrollWidth>el.clientWidth+1')
   pg.keyboard.press('ArrowRight');expect(region).not_to_have_js_property('scrollLeft',0,timeout=30000);assert region.evaluate('el=>el.scrollLeft>0')
   if mode=='settled-before-end':
    # Record 20 animation frames; this is a diagnostic control, not a proposed acceptance change.
    samples=region.evaluate('''el=>new Promise(resolve=>{const a=[];function f(){a.push(el.scrollLeft);if(a.length===20)resolve(a);else requestAnimationFrame(f)}requestAnimationFrame(f)})''')
   else: samples=[]
   region.evaluate('el=>el.scrollLeft=el.scrollWidth');end=region.evaluate("el=>{const r=el.getBoundingClientRect(),last=el.querySelector('thead th:last-child').getBoundingClientRect();return Math.abs(el.scrollWidth-el.clientWidth-el.scrollLeft)<=2&&last.right<=r.right+1}")
   region.evaluate('el=>{el.blur();el.scrollLeft=0}')
   # Frame samples for diagnostics; strict original expectation still runs.
   start=region.evaluate('el=>el.scrollLeft')
   try:expect(region).to_have_js_property('scrollLeft',0);passed=True
   except AssertionError:passed=False
   after=region.evaluate('''el=>new Promise(resolve=>{const a=[];function f(){a.push(el.scrollLeft);if(a.length===20)resolve(a);else requestAnimationFrame(f)}requestAnimationFrame(f)})''')
   out['cases'].append({'mode':mode,'iteration':i,'end_geometry_pass':end,'reset_assertion_pass':passed,'initial_reset':start,'before_end_samples':samples,'after_reset_samples':after})
  pg.close()
 b.close()
print(json.dumps(out,indent=2))
