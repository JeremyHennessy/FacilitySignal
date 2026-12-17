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
 for w in [390,768,1024,1440,1920,2560,3440]:
  page=browser.new_page(viewport=dict(width=w,height=950),service_workers="block")
  page.on("response",lambda r:print("HTTP",r.status,urlsplit(r.url).path) if r.status>=400 else None)
  with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(root+"#additional-regulatory?sid=FS-025&ccn=01C0001056")
  assert hashlib.sha256(response.value.body()).hexdigest()=="5bb5b5ed690884c37ad5830d9c9167d7919e6689dbca9e60a80c698e427887d4"
  page.locator("main[data-ready=additional-regulatory]").wait_for()
  rows=page.locator("#extension-qcor-results tbody tr")
  assert rows.count()==16
  shown=page.locator("#extension-qcor-results").get_by_role("link",name="1E316F-H1",exact=True)
  expect(shown).to_have_count(5)
  shown.first.press("Enter")
  table=page.locator("#asc-survey-event[data-ready=true] #asc-survey-event-rows")
  expect(table.locator('tbody tr')).to_have_count(5)
  assert table.locator("td:nth-child(2)").all_text_contents()==["1E316F-H1"]*5
  assert table.locator("td:nth-child(3)").all_text_contents()==["2026-02-11"]*5
  print("TARGET",w,table.locator("td:first-child").all_text_contents())
  page.screenshot(path=out/f"{w}-asc.png")
  page.close()
