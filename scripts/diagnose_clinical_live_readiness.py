"""Read-only bounded diagnostic of the actual unplanned clinical dossier timeout.
Use the exact deployed sealed artifact as local oracle; no app modifications,
publisher requests, private data or Azure credentials. Observations, not acceptance.
"""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import time
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen

from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout

PUBLIC = "https://jeremyhennessy.github.io/FacilitySignal/"
MARKER = "1693a7b36999e74749741e028fa1f6f7c07ce1b00a8fe1269b410985f7ca84ae"
MANIFEST = "d391abe9c2b7a98e6d9b6f1cc0feb711885ec1437e13db40ace36ba9bc035c97"
PREVIOUS = "22df22c2d2be62ec14e380dee13993042e5f6d56"
DEPLOYED = "197a0e86cb0266516b13f21be273a44f3621375f"
STATE = "AK"
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "clinical-live-readiness"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError(message)

def unpack(archive, root):
    # Independently measured exact retained artifact, not a generic enlarged bound.
    require(archive.stat().st_size == 715622400, "exact sealed tar size")
    h = hashlib.sha256()
    with archive.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    require(h.hexdigest() == "a58383b66ca927ef4f87e62680c6c681330782444562862f16a80d34fd0a898a",
            "exact sealed tar checksum")
    with tarfile.open(archive) as t:
        members = t.getmembers()
        require(len(members) == 3818 and sum(m.isfile() for m in members) == 3762
                and sum(m.isdir() for m in members) == 56
                and sum(m.size for m in members) == 712699976,
                "exact sealed archive inventory")
        require(all((m.isfile() or m.isdir()) and not m.name.startswith("/") and
                    ".." not in Path(m.name).parts for m in members), "sealed archive paths")
        t.extractall(root, filter="data")
    marker = (root/"regulatory-delivery.json").read_bytes()
    require(digest(marker) == MARKER, "exact deployed marker")
    d = json.loads(marker)
    require(d["source_commit"] == DEPLOYED and d["workflow_run"] == "47377165884"
            and d["source_observations"] == 4526547, "exact deployed scope")
    require(sum(p.is_file() for p in root.rglob("*")) == 3762, "sealed file population")

def oracle(root):
    clroot = root/"web/cms-hospital-clinical"
    raw = (clroot/"manifest.json").read_bytes()
    require(digest(raw) == MANIFEST, "exact clinical manifest")
    m = json.loads(raw)
    kinds = [k for k in m["sources"] if k.endswith("-hospital")]
    require(len(kinds) == 5 and "unplanned-hospital" in kinds, "five hospital families")
    rows, fields = {}, {}
    for kind in kinds:
        fields[kind] = [f["field"] for f in m["sources"][kind]["fields"]]
        name = kind+"-"+STATE
        pin = m["shards"][name]
        raw = (clroot/"shards"/(name+".json")).read_bytes()
        require(digest(raw) == pin["sha256"] and len(raw) == pin["bytes"], "exact fixture shard")
        doc = json.loads(raw)
        require(len(doc["rows"]) == pin["rows"] and doc["dataset"] == kind, "fixture rows")
        rows[kind] = [(x[0],[doc["dictionary"][i] for i in x[1:]]) for x in doc["rows"]]
    ids = [{v[0].strip().upper() for _,v in rows[k] if v[4].strip().upper() == STATE} for k in kinds]
    ccn = sorted(set.intersection(*ids))[0]
    selected = {k:[(o,v) for o,v in rows[k] if v[0].strip().upper() == ccn] for k in kinds}
    require(all(selected.values()), "exact common AK fixture")
    return kinds, fields, ccn, selected

def safe_csv(v):
    s = str(v if v is not None else "")
    return "'"+s if s.lstrip().startswith(("=", "+", "@", "-")) else s

def dom(page):
    return page.evaluate("""()=>{
      const app=document.querySelector('main'),sec=document.querySelector('#hospital-clinical'),
      d=document.querySelector('#clinical-dossier-content');
      return {app_ready:app?.dataset.ready??null,section_ready:sec?.dataset.ready??null,
        content_ready:d?.dataset.ready??null,kind:d?.dataset.kind??null,
        selected:sec?.querySelector('select[name=clinical_category]')?.value??null,
        rows:d?.querySelectorAll('#clinical-dossier-results tbody tr').length??0,
        notice:d?.querySelector('.notice')?.innerText??null,
        loading:Boolean(d?.querySelector('.loading')),viewport:innerWidth,
        document_width:document.documentElement.scrollWidth};
    }""")

def watched(url, base, root):
    p, b = urlsplit(url), urlsplit(base)
    if (p.scheme,p.netloc) != (b.scheme,b.netloc) or not p.path.startswith(b.path):
        return None
    rel = p.path[len(b.path):]
    if rel == "product/": rel = "product/index.html"
    if not (rel.startswith("product/") or rel.startswith("web/cms-hospital-clinical/")
            or rel.startswith("web/cms-hospital-reference-hcahps/")
            or rel == "web/public-directory/hospital.json"):
        return None
    if ".." in Path(rel).parts or not (root/rel).is_file():
        return None
    return rel

def observations(responses, root, base):
    items=[]
    for res in responses:
        path = watched(res.url,base,root)
        if path is None: continue
        expected = digest((root/path).read_bytes())
        try:
            got = digest(res.body())
        except Exception:
            got = None
        items.append({"path":path,"http_status":res.status,"sha256":got,"expected_sha256":expected,
                      "exact":None if got is None else got==expected,
                      "response_end_ms":res.request.timing.get("responseEnd")})
    return items

def wait_app(page):
    page.locator('main[data-ready="facility"],main[data-ready="error"]').wait_for(
        state="attached",timeout=90000)

def wait_category(page, kind):
    # The production qualification already uses locator waits for these exact
    # attributes. Observe both terminal outcomes without changing their meaning.
    require(kind in ("complications-hospital","imaging-hospital","infections-hospital",
                     "timely-hospital","unplanned-hospital"),"known category")
    page.locator('#clinical-dossier-content[data-kind="'+kind+'"][data-ready="true"],'
                 '#clinical-dossier-content[data-kind="'+kind+'"][data-ready="error"]').wait_for(
                     state="attached",timeout=30000)

def error_record(exc, stage):
    return {"error_type":type(exc).__name__,"error_stage":stage,
            "error_message":str(exc).replace("\n"," ")[:1000]}

def qualify_observer(browser):
    page=browser.new_page()
    try:
        page.set_content("""<!doctype html><meta http-equiv="Content-Security-Policy"
          content="default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self';
          img-src 'self' data:; object-src 'none'; base-uri 'none'; form-action 'self'">
          <main data-ready="facility"><div id="clinical-dossier-content"
          data-kind="unplanned-hospital" data-ready="true"></div></main>""")
        wait_app(page);wait_category(page,"unplanned-hospital")
        require(dom(page)["content_ready"]=="true","ready fixture")
        page.locator("#clinical-dossier-content").evaluate("(e)=>e.dataset.ready='error'")
        wait_category(page,"unplanned-hospital")
        require(dom(page)["content_ready"]=="error","error fixture")
        page.locator("main").evaluate("(e)=>e.dataset.ready='error'")
        wait_app(page)
        require(dom(page)["app_ready"]=="error","app error fixture")
    finally:page.close()

def run_case(browser, root, base, label, width, query, kinds, fields, ccn, expected, report):
    ctx = browser.new_context(viewport={"width":width,"height":900},accept_downloads=True)
    page = ctx.new_page()
    res, failed, errors = [], [], []
    page.on("response",lambda r:res.append(r))
    page.on("requestfailed",lambda r:failed.append({"path":watched(r.url,base,root),"failure":r.failure}))
    page.on("pageerror",lambda e:errors.append(type(e).__name__))
    url = base+"product/"+query+"#facility?"+urlencode({"source":"hospital","state":STATE,"ccn":ccn})
    try:
        marker = ctx.request.get(base+"regulatory-delivery.json",timeout=15000)
        require(marker.status==200 and digest(marker.body())==MARKER,"exact actual/local marker")
        for visit in ("fresh","warm"):
            res.clear();failed.clear();errors.clear()
            case={"target":label,"width":width,"entry":"utm" if query else "ordinary","visit":visit,
                  "fixture":{"state":STATE,"ccn":ccn},"selections":[]}
            prefix=f"{label}-{width}-{'utm' if query else 'ordinary'}-{visit}"
            stage="navigation"
            try:
                start=time.monotonic()
                if visit=="fresh":page.goto(url,wait_until="load",timeout=30000)
                else:page.reload(wait_until="load",timeout=30000)
                stage="app_readiness_locator"
                wait_app(page)
                stage="initial_clinical_dom"
                case["initial"]=dom(page)
                case["initial_ms"]=round((time.monotonic()-start)*1000)
                if case["initial"]["app_ready"]!="facility" or case["initial"]["section_ready"]!="true":
                    raise ValueError("initial clinical dossier did not qualify")
                sec=page.locator("#hospital-clinical")
                for kind in kinds:
                    start=time.monotonic()
                    selection={"kind":kind,"expected_rows":len(expected[kind])}
                    selection_stage="select_category"
                    try:
                        sec.locator("select[name=clinical_category]").select_option(kind)
                        selection_stage="category_readiness_locator"
                        try:
                            wait_category(page,kind)
                            selection["terminal_reached"]=True
                        except BrowserTimeout as exc:
                            selection["terminal_reached"]=False
                            selection.update(error_record(exc,selection_stage))
                        selection_stage="category_dom"
                        selection["state"]=dom(page)
                        selection["elapsed_ms"]=round((time.monotonic()-start)*1000)
                        selection_stage="screenshot"
                        detail=page.locator("#clinical-dossier-content")
                        detail.scroll_into_view_if_needed(timeout=5000)
                        shot=prefix+"-"+kind+".png"
                        page.screenshot(path=str(OUT/shot),animations="disabled")
                        selection["screenshot"]=shot
                        selection["screenshot_sha256"]=digest((OUT/shot).read_bytes())
                        if selection["state"]["content_ready"]=="true" and selection["state"]["kind"]==kind:
                            selection_stage="csv_and_detail"
                            result=detail.locator("#clinical-dossier-results")
                            with page.expect_download(timeout=15000) as dl:
                                result.get_by_role("button",name="Export matching clinical source records").click()
                            with dl.value.path().open(newline="",encoding="utf-8") as f:
                                exported=list(csv.DictReader(f))
                            selection["csv_exact"]=[(int(x["Source ordinal"]),[x[k] for k in fields[kind]]) for x in exported]==[(o,[safe_csv(v) for v in values]) for o,values in expected[kind]]
                            result.get_by_role("button",name="View clinical source row "+str(expected[kind][0][0]),exact=True).click()
                            selection["detail_field_count"]=result.locator(".clinical-row-details > section > .table-scroll tbody tr").count()
                            detail.locator("input[name=clinical_q]").fill("no-match-clinical-fixture")
                            detail.get_by_role("button",name="Apply clinical filters").click()
                            selection["empty_filter_export_disabled"]=result.get_by_role("button",name="Export matching clinical source records").is_disabled()
                    except Exception as e:
                        selection.update(error_record(e,selection_stage))
                    case["selections"].append(selection)
                case["status"]="OBSERVED" if len(case["selections"])==len(kinds) and all(
                    "state" in x for x in case["selections"]) else "INCOMPLETE"
            except Exception as e:
                case["status"]="INCOMPLETE"
                case.update(error_record(e,stage))
                case["final"]=dom(page)
                shot=prefix+"-incomplete.png"
                page.screenshot(path=str(OUT/shot),animations="disabled")
                case["screenshot"]=shot
            case["responses"]=observations(res,root,base)
            case["failed_requests"]=list(failed)
            case["page_error_types"]=list(errors)
            report["cases"].append(case)
            (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    finally:ctx.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sealed",type=Path,required=True)
    args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="clinical-sealed-") as temp:
        root=Path(temp)
        unpack(args.sealed,root)
        kinds,fields,ccn,expected=oracle(root)
        report={"scope":"read-only exact clinical failure diagnostic, not full release acceptance",
                "deployed_commit":DEPLOYED,"previous_accepted_commit":PREVIOUS,"marker_sha256":MARKER,
                "manifest_sha256":MANIFEST,"fixture":{"state":STATE,"ccn":ccn},
                "categories":kinds,"cases":[]}
        server=subprocess.Popen(["python","-m","http.server","8131","--bind","127.0.0.1"],cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        local="http://127.0.0.1:8131/"
        try:
            for _ in range(100):
                try:
                    with urlopen(local+"regulatory-delivery.json",timeout=2):break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("local sealed HTTP unavailable")
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
                qualify_observer(browser)
                report["observer_fixture_pass"]=True
                for base,label,width,query in [(local,"sealed",390,""),(PUBLIC,"public",390,""),
                                               (PUBLIC,"public",390,"?utm_source=chatgpt.com"),
                                               (PUBLIC,"public",1440,"")]:
                    run_case(browser,root,base,label,width,query,kinds,fields,ccn,expected,report)
                browser.close()
        finally:
            server.terminate();server.wait(timeout=5)
        require(len(report["cases"])==8,"bounded scenario population")
        print("CLINICAL_READINESS_OBSERVATIONS",json.dumps({"cases":len(report["cases"]),
              "observed":sum(x["status"]=="OBSERVED" for x in report["cases"]),
              "unplanned_ready":sum(s.get("state",{}).get("content_ready")=="true" and s.get("csv_exact") is True
                                    for c in report["cases"] for s in c["selections"] if s["kind"]=="unplanned-hospital")}))
        require(any(c["status"]=="OBSERVED" for c in report["cases"]),
                "no complete diagnostic observation; inspect retained errors")
if __name__=="__main__":
    main()
