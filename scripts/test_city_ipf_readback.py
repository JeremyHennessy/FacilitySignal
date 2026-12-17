from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import json,hashlib,csv,threading
from urllib.parse import urlencode,parse_qs,urlsplit
import os,base64,io
from PIL import Image
root='https://jeremyhennessy.github.io/FacilitySignal/product/'
out=Path(os.environ['RUNNER_TEMP'])/'public-check'
out.mkdir(exist_ok=True)

sites=[("row-sknr-3873_pkvy","NORTH CENTRAL BRONX HOSPITAL","BRONX","10467"),("row-8z89~aafy.e6wk","JAMAICA HOSPITAL MEDICAL CENTER","QUEENS","11418"),("row-2mrz~49ni.93bv","FLUSHING HOSPITAL MEDICAL CENTER","QUEENS","11355")]
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in [390,768,1024,1440,1920,2560,3440]:
  for utm in ("","?utm_source=chatgpt.com"):
   page=browser.new_page(viewport=dict(width=width,height=940),service_workers="block")
   base=root+utm+"#commercial?context=building-water&"
   with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(base+"site=row-irzf.9xyj~vrbb")
   assert hashlib.sha256(response.value.body()).hexdigest()=="e10a673eeb4f0ff7a2776153fd0eb67bdb99b93cb0c5118a09054a318a900f41"
   for key,name,boro,zip in sites:
    label="Street address not reported · "+boro+", "+zip
    expect(page.locator('select[name=other] option[value="'+key+'"]')).to_have_text(name+" · "+label)
   for key,name,boro,zip in sites:
    label="Street address not reported · "+boro+", "+zip
    page.goto(base+urlencode(dict(q=name)))
    result=page.locator('main tbody tr').filter(has=page.get_by_role("link",name=name,exact=True)).filter(has_text=label)
    expect(result).to_contain_text(label)
    with page.expect_download() as dl:page.get_by_role("button",name="Export matching sites CSV").click()
    row,=[r for r in csv.DictReader(dl.value.path().open(encoding="utf-8-sig")) if r["row"]==key]
    assert row['address']==row['bin_bbl']=='' and row['boro']==boro and row['zipcode']==zip
    result.get_by_role("link",name=name,exact=True).click()
    item=page.locator("main dd").filter(has_text=label).first
    expect(item).to_be_visible()
    expect(page.locator('main')).to_contain_text('This city site record has no usable building and tax lot pair.')
    assert not page.get_by_role('button',name='Review building changes').count()
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    if key==sites[0][0]:
     item.evaluate("e=>e.scrollIntoView({block:'center'})")
     page.screenshot(path=out/f"{width}-street-{bool(utm)}.png")
   page.close()

pin="6595a4aaa3cafe026be88ec94979c8eabfeca8171911381e4e377c0da9940e56"
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in [390,768,1024,1440,1920,2560,3440]:
  for utm in ('','?utm_source=chatgpt.com'):
   page=browser.new_page(viewport=dict(width=width,height=900),service_workers='block')
   page.set_default_timeout(15000)
   url=root+utm+'#hha-regulatory?state=NC'
   with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:
    page.goto(url)
   assert hashlib.sha256(response.value.body()).hexdigest()=="e10a673eeb4f0ff7a2776153fd0eb67bdb99b93cb0c5118a09054a318a900f41"
   page.locator('#hha-results tbody tr').first.get_by_role('button',name='70314',exact=True).click()
   link=page.get_by_role('link',name='Open permanent observation link')
   ref=link.get_attribute('href')
   assert parse_qs(ref.partition('?')[2])==dict(state=['NC'],row=['70314'],edition=[pin])
   link.click()
   detail=page.locator('#hha-row-detail')
   expect(detail).to_have_attribute('data-ordinal','70314')
   page.reload()
   expect(page.locator('#hha-results')).to_have_attribute('data-rows','1')
   expect(detail.locator('tbody tr')).to_have_count(30)
   expect(detail).to_contain_text('1D6959-H1')
   detail.evaluate("e=>e.scrollIntoView({block:'start'})")
   assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
   page.screenshot(path=out/f'{width}-hha-{bool(utm)}.png')
   with page.expect_download() as dl:page.get_by_role('button',name='Export matching home health observations').click()
   row,=list(csv.DictReader(dl.value.path().open(encoding='utf-8-sig')))
   assert row['source_ordinal']=='70314' and row['state_code']=='NC' and row['source_sha256']==pin and row['survey_event']=='1D6959-H1'
   for stale in [ref.replace(pin,"0"*64),ref+"&row=70314",ref.replace("state=NC","state=NY")]:
    page.goto("about:blank")
    page.goto(root+utm+stale)
    expect(page.locator('#hha-regulatory-history')).to_contain_text('does not identify a retained home health source observation')
    assert not page.locator('#hha-results').count()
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

