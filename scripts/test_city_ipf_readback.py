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
 request=browser.new_context().request
 source="https://jeremyhennessy.github.io/FacilitySignal/web/cms-qcor-clia/"
 manifest=request.get(source+"manifest.json")
 assert hashlib.sha256(manifest.body()).hexdigest()=="805a4ef4baaadb6c48335a22717ba8a5813ed4d6d30e41f9ae59a4d8ab8b3cfb"
 raw=request.get(source+"shards/AK.json")
 assert hashlib.sha256(raw.body()).hexdigest()==manifest.json()['shards']['AK']['sha256']
 rows=raw.json()["rows"]
 key=next(x[1] for x in rows if x[8]=="clia_registry_candidate" and x[5]=="nonmemo_tag")
 expected=[x for x in rows if x[1]==key]
 for width in [390,768,1024,1440,1920,2560,3440]:
  page=browser.new_page(viewport=dict(width=width,height=900),service_workers="block")
  page.on("response",lambda r:print("HTTP",r.status,urlsplit(r.url).path) if r.status>=400 else None)
  with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(root+"#clia-regulatory?state=AK")
  assert hashlib.sha256(response.value.body()).hexdigest()=="5bb5b5ed690884c37ad5830d9c9167d7919e6689dbca9e60a80c698e427887d4"
  sec=page.locator("#clia-history[data-ready=true]")
  sec.locator('input[name=q]').fill(key)
  sec.get_by_role("button",name="Search CLIA surveys").click()
  page.locator("#clia-results").get_by_role("link",name=key,exact=True).first.click()
  page.locator('main[data-ready=certification-registry]').wait_for()
  assert page.locator("#certification-history[data-ready=true]").count()==1
  assert sec.locator("#clia-results tbody tr").count()==min(25,len(expected))
  sec.get_by_role("link",name="Search source CLIA observations",exact=True).click()
  expect(sec.locator("input[name=q]")).to_have_value(key)
  print("TARGET",width,key,len(expected))
  page.close()
