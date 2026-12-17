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
 for w in [390,1440]:
  page=browser.new_page(viewport=dict(width=w,height=950),service_workers="block")
  with page.expect_response(lambda r:"remaining-vha-behavioral-vha-unlinked-OK.json?" in r.url) as ok:
   page.goto(root+"#hospital-final-catalog?kind=remaining-vha-behavioral&state=")
  r=ok.value
  assert r.status==200 and hashlib.sha256(r.body()).hexdigest()=="57f6700fc5f1235f211c86c86b1beb7e7e71aa5ecbaa419b66ae183c85a6cc68"
  page.locator('main[data-ready=hospital-final-catalog]').wait_for()
  result=page.locator('#final-catalog-research-results')
  expect(result.locator('tbody tr')).to_have_count(25)
  assert result.locator("a[href^='#facility']").count()==0
  print('TARGET',w,result.inner_text()[:155])
  page.screenshot(path=out/f"{w}-vha.png")
  page.close()
