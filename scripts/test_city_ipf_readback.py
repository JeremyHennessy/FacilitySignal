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
 for width in (390,768,1024,1440,1920,2560,3440):
  for utm in ('','?utm_source=chatgpt.com'):
   page=browser.new_page(viewport=dict(width=width,height=960),service_workers="block")
   page.set_default_timeout(30000)
   base=root+utm
   with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(base+"#facility?source=home-health&state=AL&ccn=017000")
   assert hashlib.sha256(response.value.body()).hexdigest()=="97b923b3afc72f78fceb2189867f034f74cece94ddba5f73294fb259d4e5288a"
   tag=page.locator('a[href*="provider=017000"][href*="tag=G0682"]').first
   tag.click()
   res=page.locator('#hha-results')
   expect(res).to_have_attribute("data-rows","3")
   page.reload()
   expect(res).to_have_attribute("data-rows","3")
   with page.expect_download() as dl:res.get_by_role('button',name="Export matching home health observations").click()
   rows=list(csv.DictReader(dl.value.path().open(encoding='utf-8-sig')))
   assert sorted(int(r['source_ordinal']) for r in rows)==[3,4,15]
   assert all(r['qualified_ccn_literal']=='017000' and r['deficiency_tag']=='G0682' for r in rows)
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
   res.evaluate("e=>e.scrollIntoView({block:'start'})")
   page.screenshot(path=out/f'{width}-tag-{bool(utm)}.png')
   page.get_by_role('link',name="Return to home health dossier").click()
   expect(tag).to_be_visible(timeout=30000)
   page.goto(base+"#hospice-regulatory?state=NC")
   page.locator('#hospice-results tbody tr').first.get_by_role('button',name='34479',exact=True).click()
   link=page.get_by_role('link',name='Open permanent hospice observation link')
   href=link.get_attribute("href")
   link.click()
   detail=page.locator("#hospice-row-detail")
   expect(detail).to_have_attribute("data-ordinal","34479")
   page.reload()
   expect(page.locator('#hospice-results')).to_have_attribute('data-rows','1')
   expect(detail.locator("tbody tr")).to_have_count(31)
   with page.expect_download() as dl:page.get_by_role('button',name="Export matching hospice observations").click()
   row,=list(csv.DictReader(dl.value.path().open(encoding='utf-8-sig')))
   assert row['source_ordinal']=='34479' and row['state_code']=='NC' and row['qualified_ccn_literal']=='341500'
   assert row['source_sha256']=='a553bf377fa9a6fb4ec27c11c822bfe4f65c22ca9a5cec84c2010623c9817ef6'
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
   detail.evaluate("e=>e.scrollIntoView({block:'start'})")
   page.screenshot(path=out/f'{width}-hospice-{bool(utm)}.png')
   for bad in [href.replace('state=NC','state=AL'),href+'&row=34479',href.replace(row['source_sha256'],'0'*64)]:
    page.goto('about:blank')
    page.goto(base+bad)
    expect(page.locator('#hospice-regulatory-history')).to_contain_text('does not identify a retained hospice source observation')
    assert not page.locator('#hospice-results').count()
   page.close()
files=sorted(out.glob('*-False.png'))
assert len(files)==14
board=Image.new("RGB",(960,1200),"white")
for i,f in enumerate(files):
 other=f.with_name(f.name.replace("False","True"))
 print("TARGET",f.name,f.read_bytes()==other.read_bytes())
 im=Image.open(f).convert("RGB")
 im.thumbnail((318,238))
 board.paste(im,((i%3)*320,(i//3)*240))
buf=io.BytesIO()
board.save(buf,format="JPEG",quality=80)
data=base64.b64encode(buf.getvalue()).decode()
for i in range(0,len(data),1900): print("SCREEN",data[i:i+1900])
print("CHECKED",len(data))

