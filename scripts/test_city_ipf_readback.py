from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from urllib.parse import urlsplit,parse_qs
import time
import hashlib,csv,os,json,collections
base="https://jeremyhennessy.github.io/FacilitySignal/"
out=Path(os.environ["RUNNER_TEMP"])/"public-check"
out.mkdir()
pins={"institutional-water":"2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc","nyc-property-refresh":"02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b"}
with sync_playwright() as p,p.chromium.launch() as browser:
 page=browser.new_page(viewport=dict(width=1440,height=940),service_workers='block')
 page.on("response",lambda r:print("HTTP",r.status,urlsplit(r.url).path) if r.status>=400 else None)
 def read(k):
  r=page.request.get(base+"web/"+k+"/evidence.json")
  assert r.ok and hashlib.sha256(r.body()).hexdigest()==pins[k]
  return r.json()
 old,new=map(read,pins)
 with page.expect_response(lambda r:"/product/product.js?" in r.url) as response:page.goto(base+"product/#commercial?context=building-water")
 assert hashlib.sha256(response.value.body()).hexdigest()=="cc9564492353981c83e614943b3286e3ea57a153a6f453bfe7a874b869919966"
 changed=set()
 unique=set()
 sites=0
 for s in new["sites"]:
  k=s[-2]
  if not k:continue
  expected=collections.Counter()
  for family in ("FS-094","FS-185","FS-186","FS-191","FS-192"):
   a,b=(collections.Counter(tuple(r[1:]) for r in d["properties"][k].get(family,[])) for d in (old,new))
   for edition,items in zip(pins,(a-b,b-a)):
    for row,count in items.items():expected[(pins[edition],family,row)]+=count
  if not expected:continue
  sites+=1
  changed.add(k)
  page.goto(base+"product/#commercial?context=building-water&site="+s[0])
  page.get_by_role("button",name="Review building changes").click()
  button=page.get_by_role("button",name="Export building changes CSV")
  print("Checking site",sites,s[0],flush=True)
  time.sleep(1.1)
  with page.expect_download() as dl:button.click()
  entries=list(csv.DictReader(dl.value.path().open(encoding="utf-8-sig")))
  assert len(entries)==expected.total()
  for item in entries:
   pin=item["evidence_sha256"]
   d=old if pin==pins["institutional-water"] else new
   family=item["family"]
   ref=urlsplit(item["record_url"])
   assert item["building_lot"]==k and item["site"]==s[0] and item["record_url"].startswith(base+"product/#commercial?")
   assert parse_qs(ref.fragment.partition("?")[2])==dict(context=["building-water"],site=[s[0]],family=[family],pack=[pin],record=[item["row"]])
   r,=[r for r in d["properties"][k][family] if r[0]==item["row"]]
   assert dict(zip(d["columns"][family],r,strict=True))==json.loads(item["reported_fields"])
   expected[(pin,family,tuple(r[1:]))]-=1
   unique.add((pin,family,item["row"]))
  assert not any(expected.values())
  if sites==1:
   button.evaluate("e=>e.scrollIntoView({block:'center'})")
   page.screenshot(path=out/"changes.png")
  for item in entries:
   page.goto(item["record_url"])
   expect(page.locator("#water-exact-record")).to_contain_text(item["row"])
   print("Exact row",item["family"],item["row"],flush=True)
   time.sleep(1.1)
   with page.expect_download() as dl:page.get_by_role("button",name="Export exact city record CSV").click()
   row,=list(csv.DictReader(dl.value.path().open(encoding="utf-8-sig")))
   assert row["row"]==item["row"] and row["evidence_sha256"]==item["evidence_sha256"] and row["building_lot"]==k
 assert (sites,len(changed),len(unique))==(36,31,117)
 (out/"verified.json").write_text(json.dumps(dict(sites=sites,properties=len(changed),distinct_records=len(unique))))
