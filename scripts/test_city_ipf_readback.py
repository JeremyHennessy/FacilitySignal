import os,csv
from pathlib import Path
from urllib.parse import urlsplit,urlencode
from playwright.sync_api import sync_playwright
import hashlib
BASE='https://jeremyhennessy.github.io/FacilitySignal/product/'
out=Path(os.environ["RUNNER_TEMP"])/'public-check'
out.mkdir()
with sync_playwright() as p,p.chromium.launch() as browser:
 for width in (390,768,1024,1440,1920,2560,3440):
  page=browser.new_page(viewport=dict(width=width,height=920),service_workers='block')
  page.on("response",lambda r:print(r.status,urlsplit(r.url).path) if r.status>=400 else None)
  page.on("requestfailed",lambda r:print("failed",urlsplit(r.url).path,r.failure))
  def ready(k):page.locator("main[data-ready="+k+"]").wait_for()
  with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(BASE)
  assert hashlib.sha256(response.value.body()).hexdigest()=="cc9564492353981c83e614943b3286e3ea57a153a6f453bfe7a874b869919966"
  expected_notice={"051331":[204,210,244],"748081":[42,51],"B31794":[64,65],"335148":[]}
  nrkey="facilitysignal.public.portfolio.v1"
  nrprev=page.evaluate("k=>localStorage.getItem(k)",nrkey)
  selected_notices=[
      {"source":"hospital","state":"CA","ccn":"051331","name":"Saved hospital notice fixture","release":"2026-11-12"},
      {"source":"home-health","state":"TX","ccn":"748081","name":"Saved home health notice fixture","release":"2026-10-21"},
      {"source":"hospice","state":"CA","ccn":"B31794","name":"Saved hospice notice fixture","release":"2026-11-20"},
      {"source":"nursing","state":"NY","ccn":"335148","name":"Saved nursing no-match fixture","release":"2026-10-28"},
  ]
  page.evaluate("([k,rows])=>localStorage.setItem(k,JSON.stringify(rows))",[nrkey,selected_notices])
  scid="|".join(":".join(r[k] for k in ("source","state","ccn")) for r in selected_notices)
  nrcmp=BASE+"#compare?"+urlencode({"records":scid})
  page.goto(nrcmp);ready("compare")
  page.get_by_role("link",name="Review historical CMS notices",exact=True).press("Enter");ready("compare")
  nrurl=page.url;review=page.locator("#saved-notice-review[data-ready=true]");review.wait_for()
  assert review.locator(".saved-notice-card[data-state=qualified]").count()==3
  assert review.locator(".saved-notice-card[data-state=no_match]").count()==1
  assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
  with page.expect_download() as dl:review.get_by_role("button",name="Export historical notice review",exact=True).click()
  with open(dl.value.path(),newline="",encoding="utf-8") as f:nrexport=list(csv.DictReader(f))
  assert len(nrexport)==8 and {r["directory_ccn"] for r in nrexport}==set(expected_notice)
  print("NOTICE",width,len(nrexport),flush=True)
  review.scroll_into_view_if_needed()
  page.screenshot(path=out/f'{width}-notices.png')
  page.close()
