"""Run the exact home-care brief journey on a restored public Pages runtime, never against private inputs."""
import argparse,csv,hashlib,json,re
from datetime import date
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from threading import Thread
from urllib.parse import urlencode
from playwright.sync_api import sync_playwright

p=argparse.ArgumentParser();p.add_argument("--runtime",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
p.add_argument("--chromium");p.add_argument("--source-only",action="store_true");args=p.parse_args()
root=args.runtime.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
assets={name:hashlib.sha256((root/"product"/name).read_bytes()).hexdigest() for name in ("index.html","product.js","product.css","client.css")}
C="08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d"
N="ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a"
SPEC={"home-health":("hha-regulatory","cms-qcor-hha-factual","5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243","FS-032",27,28,29,"iqies_hha_registry_candidate","3"),
 "hospice":("hospice-regulatory","cms-qcor-hospice","2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3","FS-021",28,29,30,"iqies_hospice_registry_candidate","12")}
COLS=["directory_source","directory_state","directory_ccn","evidence_kind","evidence_status","source_id","source_sha256","source_period_or_capture","reported_event_date","source_reference","reported_detail","evidence_path"]
ID=[("home-health","MI","239074",2),("hospice","CA","051689",295),("hospice","AK","021500",None)]
def checked(name,sha,size=None):
 raw=(root/"web"/name).read_bytes()
 assert hashlib.sha256(raw).hexdigest()==sha and (size is None or len(raw)==size),name
 return json.loads(raw)
def shard(folder,m,key):
 pin=m["shards"][key]
 return checked(f"{folder}/shards/{key}.json",pin["sha256"],pin["bytes"])
nm=checked("cms-public-certification-notices/manifest.json",N)
notices=shard("cms-public-certification-notices",nm,"notices")["rows"]
cm=checked("cms-certification/manifest.json",C)
def ref(path,**args): return "#"+path+"?"+urlencode(args)
def source_oracle(source,state,ccn,notice_ordinal):
 view,folder,pin,sid,di,ri,oi,linkage,typ=SPEC[source]
 m=checked(folder+"/manifest.json",pin)
 sample=shard(folder,m,state)
 assert sample["source_sha256"]==m["source"]["source_sha256"] and m["source"]["certification_manifest_sha256"]==C
 episodes={}
 for a in sample["rows"]:
  if a[di] is not True or a[1]!=state or a[4]!=ccn or a[11]!="qualified" or not re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*",a[10]) or len(a[10])>64:continue
  try:
   if date.fromisoformat(a[9]).isoformat()!=a[9]:continue
  except ValueError:continue
  if source=="hospice":
   codes={"State Agency":"posted_state_agency_factual_review_candidate","ACHC":"posted_ao_factual_review_candidate","TJC":"posted_ao_factual_review_candidate"}
   if a[5]!="documented_same_state" or a[12]!="prior_qualified" or a[27]!="hospice_directory_candidate" or a[6] not in codes or a[26]!=codes[a[6]] or (a[6]!="State Agency" and a[9]<"2022-10-01") or not "2021-10-01"<=a[9]<="2026-09-30":continue
  elif not re.fullmatch(r"state agency|sa|chap|tjc|achc",a[6],re.I) or a[25] not in ("posted_ao_hha_factual_review_candidate","posted_sa_factual_review_candidate"):continue
  episodes.setdefault((a[9],a[10],a[6]),[]).append(a)
 assert episodes
 bucket="iqies-"+str(sum(map(ord,ccn))%128).zfill(3)
 reg=shard("cms-certification",cm,bucket)["records"][ccn]
 rr=reg["record"]
 assert len(reg["directory_candidates"])==1 and reg["directory_candidates"][0][:3]==[source,state,"same_state"]
 assert rr[1]==state and str(int(rr[2]))==typ
 matched=[a for a in notices if a[6]=="registry_and_directory_candidate" and a[8]==[source,state,ccn]]
 assert [a[0] for a in matched]==([notice_ordinal] if notice_ordinal else [])
 assert all(a[7]==["iqies",rr[0],ccn,state] for a in matched)
 exp=[]
 for k,v in sorted(episodes.items(),key=lambda z:(-int(z[0][0].replace("-","")),z[0][1],z[0][2])):
  dt,event,reporter=k
  exp.append(("Reported survey group","exact_historical_group",sid,sample["source_sha256"],m["source"]["report_period"],dt,event,
   reporter+" · "+f"{len(v):,}"+" retained observations"+(" · same separately retained iQIES row "+str(rr[0]) if all(a[ri]==linkage and a[oi]==rr[0] for a in v) else ""),
   ref(view,state=state,ccn=ccn,event=event,date=dt,reporter=reporter,edition=sample["source_sha256"])))
 ns=nm["source"];ed=ns["source_sha256"]
 for a in sorted(matched,key=lambda a:(-int(a[1].replace("-","")),a[0])):
  exp.append(("Historical legal notice","exact_historical_row","FS-181",ed,ns["source_capture"][:10],a[1],str(a[0]),a[4],
   ref("public-notices",row=a[0],state=state,edition=ed)))
 if not matched:exp.append(("Historical legal notice","no_match","FS-181",ed,ns["source_capture"][:10],"","","No matched row in this retained edition","#public-notices"))
 src=cm["sources"]["iqies"]
 exp.append(("Historical registry observation","exact_historical_registry_observation","CMS iQIES POS",src["source_sha256"],src["period"],"",str(rr[0]),
  "Reported registry status code: "+(rr[6] if rr[6] is not None else "unavailable"),ref("certification-registry",registry="iqies",key=ccn,edition=src["source_sha256"],ordinal=rr[0],provider=source,state=state)))
 return exp
expected={q[:3]:source_oracle(*q) for q in ID}
if args.source_only:
 (out/"expected-source-rows.json").write_text(json.dumps([{"provider":k,"rows":rows} for k,rows in expected.items()],indent=2)+"\n")
 print(json.dumps({"status":"PASS_SOURCE_ORACLE_ONLY","fixtures":len(expected),"expected_rows":[len(rows) for rows in expected.values()]}))
 raise SystemExit(0)
class Handler(SimpleHTTPRequestHandler):
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(root),**kw)
 def log_message(self,*args):pass
s=ThreadingHTTPServer(("127.0.0.1",0),Handler);Thread(target=s.serve_forever,daemon=True).start();base=f"http://127.0.0.1:{s.server_port}/product/"
ledger=[]
fault_ledger=[]
WIDTHS=(390,768,1024,1440,1920,2560,3440)
def ready(page,view):
 page.locator(f'#content[data-ready="{view}"]').wait_for(timeout=20000)
def export(page,brief):
 with page.expect_download() as d:brief.get_by_role("button",name="Download source-linked regulatory brief",exact=True).click()
 with open(d.value.path(),encoding="utf-8",newline="") as f:
  reader=csv.reader(f);assert next(reader)==COLS;return list(reader)
try:
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=args.chromium,headless=True)
  for width in WIDTHS:
   ctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
   page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   for source,state,ccn,_ in ID:
    args3=dict(source=source,state=state,ccn=ccn);key=(source,state,ccn)
    dossier=base+ref("facility",**args3);url=base+ref("home-care-brief",**args3)
    page.goto(dossier,wait_until="domcontentloaded");ready(page,"facility")
    page.get_by_role("link",name="Open historical regulatory brief",exact=True).press("Enter");ready(page,"home-care-brief")
    assert page.url==url
    brief=page.locator("#home-care-regulatory-brief[data-ready=true]");brief.wait_for()
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
    assert brief.get_by_text("These sources are independent historical observations.",exact=False).count()==1
    assert brief.locator("section").count()==3
    rows=export(page,brief)
    links=brief.locator("section ul a").evaluate_all("""els=>els.map(a=>{
      const r=a.getBoundingClientRect();return {href:a.getAttribute("href"),text:a.textContent,
        inside:r.left>=0&&r.right<=innerWidth+1&&r.width>0&&r.height>0}
    })""")
    assert [a["href"] for a in links]==[row[11] for row in rows] and all(a["inside"] and a["text"] for a in links),(width,key,links)
    assert all(tuple(a[:3])==key for a in rows) and [tuple(a[3:]) for a in rows]==expected[key],(key,rows,expected[key])
    assert page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')===null")
    assert all(a[11].startswith("#") and "records=" not in a[11] for a in rows)
    if source=="home-health" or state=="CA":page.screenshot(path=str(out/f"{width}-{source}-{state}-{ccn}-brief.png"),full_page=True,animations="disabled")
    if source=="home-health":
     pth=next(a[11] for a in rows if a[4]=="exact_historical_row")
     brief.locator(f'a[href="{pth}"]').press("Enter");ready(page,"public-notices")
     assert page.locator("#public-notice-results tbody tr").count()==1
     page.go_back();ready(page,"home-care-brief");assert page.url==url
     pth=next(a[11] for a in rows if a[4]=="exact_historical_group")
     brief.locator(f'a[href="{pth}"]').press("Enter");ready(page,"hha-regulatory")
     assert page.url==base+pth
     page.go_back();ready(page,"home-care-brief");assert page.url==url
    registry_row=next(a for a in rows if a[4]=="exact_historical_registry_observation")
    registry_url=base+registry_row[11]
    brief.locator(f'a[href="{registry_row[11]}"]').press("Enter");ready(page,"certification-registry")
    assert page.url==registry_url and page.locator("#certification-results").count()==1
    assert page.locator("#certification-results tbody tr").filter(has_text="Source row").get_by_text(registry_row[9],exact=True).count()==1
    page.get_by_role("link",name="Return to historical regulatory brief",exact=True).press("Enter");ready(page,"home-care-brief")
    assert page.url==url
    if source=="home-health" and width in (390,1440):
     for bad in (registry_url.replace("edition="+registry_row[6],"edition="+"0"*64),
                 registry_url.replace("ordinal="+registry_row[9],"ordinal=1"),
                 registry_url.replace("state="+state,"state=CA"),registry_url+"&ordinal="+registry_row[9]):
      page.goto(bad);ready(page,"certification-registry")
      assert page.locator("#certification-history[data-ready=invalid]").count()==1
      assert page.locator("#certification-results").count()==0
     page.goto(url);ready(page,"home-care-brief")
    page.get_by_role("link",name="Back to exact provider dossier",exact=True).press("Enter");ready(page,"facility");assert page.url==dossier
    ledger.append({"width":width,"provider":key,"export_rows":len(rows),"source_parity":True,"visible_source_links":True,"registry_exact_return":True,"dossier_return":True})
   if width in (390,1440):
    good=base+ref("home-care-brief",source="home-health",state="MI",ccn="239074")
    page.goto(good+"&ccn=239074");ready(page,"error");assert page.locator("#home-care-regulatory-brief").count()==0
    # A hash-only goto retains the application's already-validated in-memory
    # manifest. Start each injection in a new browser context and prove a hit.
    for source_file,pin,kind in (
      ("cms-certification/manifest.json",C,"registry"),
      ("cms-public-certification-notices/manifest.json",N,"notice"),
    ):
     fault=b.new_context(viewport={"width":width,"height":900},accept_downloads=True,service_workers="block")
     try:
      probe=fault.new_page()
      intercepted=[];probe_errors=[]
      probe.on("pageerror",lambda e:probe_errors.append(str(e)))
      pattern=re.compile(r"/web/"+re.escape(source_file)+r"\?v="+pin[:16]+r"$")
      def inject(route):
       intercepted.append(route.request.url)
       route.fulfill(status=200,content_type="application/json",body="{}")
      probe.route(pattern,inject)
      probe.goto(good,wait_until="domcontentloaded");ready(probe,"home-care-brief")
      assert intercepted,(width,kind,"no pinned manifest requests were intercepted")
      rows=export(probe,probe.locator("#home-care-regulatory-brief"))
      statuses={name:[(r[4],r[9]) for r in rows if r[3]==name]
                for name in ("Reported survey group","Historical legal notice","Historical registry observation")}
      assert statuses["Reported survey group"]==[("exact_historical_group",r[9]) for r in rows if r[3]=="Reported survey group"] and len(statuses["Reported survey group"])==3,(width,kind,statuses)
      if kind=="registry":
       assert statuses["Historical legal notice"]==[("registry_unverified","")],(width,kind,statuses)
       assert statuses["Historical registry observation"]==[("source_unavailable","")],(width,kind,statuses)
      else:
       assert statuses["Historical legal notice"]==[("source_unavailable","")],(width,kind,statuses)
       assert statuses["Historical registry observation"]==[("exact_historical_registry_observation","40378")],(width,kind,statuses)
      assert not probe_errors,probe_errors
      fault_ledger.append({"width":width,"source":kind,"intercepts":len(intercepted),"statuses":statuses})
     finally:
      fault.close()
   assert not errors,errors;ctx.close()
  b.close()
 (out/"report.json").write_text(json.dumps({"status":"PASS","assets":assets,"checks":ledger,"widths":WIDTHS,"fail_closed_widths":[390,1440],"fault_checks":fault_ledger},indent=2)+"\n")
 print(json.dumps({"status":"PASS","views":len(ledger),"assets":assets}))
finally:s.shutdown();s.server_close()
