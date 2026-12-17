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
 req=browser.new_context().request
 raw=req.get("https://jeremyhennessy.github.io/FacilitySignal/web/cms-qcor-opo/shards/observations.json")
 assert hashlib.sha256(raw.body()).hexdigest()=="b7213eccf433f5b797aa43ec6d8fbde4625010e951a05b7302dfa3c77f46fc31"
 rows=raw.json()["rows"]
 key=rows[0][1]
 expected=[x for x in rows if x[1]==key]
 for width in [390,768,1024,1440,1920,2560,3440]:
  page=browser.new_page(viewport=dict(width=width,height=915),service_workers='block')
  page.on('response',lambda r:print('HTTP',r.status,urlsplit(r.url).path) if r.status>=400 else None)
  with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(root+'#opo-regulatory')
  assert hashlib.sha256(response.value.body()).hexdigest()=="5bb5b5ed690884c37ad5830d9c9167d7919e6689dbca9e60a80c698e427887d4"
  op=page.locator("#opo-history[data-ready=true]")
  od=op.locator("#opo-results")
  op.locator("input[name=opo_q]").fill(key)
  op.get_by_role("button",name="Apply OPO filters").click()
  with page.expect_download() as dl:od.get_by_role("button",name="Export matching OPO observations",exact=True).click()
  assert [int(x["source_ordinal"]) for x in csv.DictReader(dl.value.path().open(encoding="utf-8-sig"))]==[x[0] for x in expected]
  od.get_by_role("link",name=key,exact=True).first.click()
  page.locator('main[data-ready=certification-registry]').wait_for()
  assert od.locator("tbody tr").count()==min(25,len(expected))
  op.get_by_role("link",name="Search all historical OPO observations",exact=True).click()
  expect(op.locator('input[name=opo_q]')).to_be_visible()
  print("TARGET",width,key,len(expected))
  page.close()
