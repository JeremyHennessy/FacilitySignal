"""Observe the exact national VHA catalog route sequence that stopped live retry.
Read-only public/sealed runtime, no source acquisition, credentials or application changes.
The diagnostic records terminal errors separately from readiness timeouts.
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
DEPLOYED = "197a0e86cb0266516b13f21be273a44f3621375f"
MANIFEST = "000c5443bbf2af551f2eb8b44b09d804b65a89bb46e20827f5287643ef1c85f3"
PACK = "web/cms-hospital-remaining-vha/"
KINDS = ("remaining-vha-behavioral", "remaining-vha-provider", "remaining-vha-timely")
COUNTS = (660, 132, 2112)
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "vha-national-catalog-readiness"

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
    raw = (root / PACK / "manifest.json").read_bytes()
    require(digest(raw) == MANIFEST, "exact VHA manifest")
    m = json.loads(raw)
    require(tuple(m["sources"]) == KINDS and len(m["shards"]) == 147, "exact VHA scope")
    rows = {k: [] for k in KINDS}
    fields = {k: [f["field"] for f in m["sources"][k]["fields"]] for k in KINDS}
    pins = {}
    for name, p in m["shards"].items():
        raw = (root / PACK / "shards" / (name + ".json")).read_bytes()
        require(digest(raw) == p["sha256"] and len(raw) == p["bytes"], "exact VHA shard bytes")
        x = json.loads(raw)
        k = p["dataset"]
        require(x["dataset"] == k and x["group"] == p["group"] and len(x["rows"]) == p["rows"]
                and x["source_sha256"] == m["sources"][k]["source_sha256"], "VHA shard scope")
        pins[name] = k
        for row in x["rows"]:
            values = [x["dictionary"][i] for i in row[1:]]
            require(len(values) == len(fields[k]), "field parity")
            rows[k].append((row[0], values))
    for k, n in zip(KINDS, COUNTS):
        rows[k].sort()
        require([o for o, _ in rows[k]] == list(range(1, n+1))
                and sum(v == k for v in pins.values()) == 49, "exact ordered national population")
    return m, fields, rows

def safe_csv(v):
    s = str(v if v is not None else "")
    return "'" + s if s.lstrip().startswith(("=", "+", "@", "-")) else s

def state(page):
    return page.evaluate("""()=>{
      const app=document.querySelector('main'),result=document.querySelector('#final-catalog-research-results');
      return {ready:app?.dataset.ready??null,heading:app?.querySelector('h1')?.innerText??null,
        error:app?.querySelector('.error')?.innerText??null,
        loading:Boolean(app?.querySelector('.loading')),
        rows:result?.querySelectorAll('tbody tr').length??0,
        dataset:app?.querySelector('select[name=kind]')?.value??null,
        width:innerWidth,document_width:document.documentElement.scrollWidth};
    }""")

def wait_terminal(page):
    page.locator('main[data-ready="hospital-final-catalog"],main[data-ready="error"]').wait_for(
        state="attached",timeout=30000)

def qualify_observer(browser):
    page = browser.new_page()
    try:
        page.set_content('<main data-ready="hospital-final-catalog"></main>')
        wait_terminal(page)
        require(state(page)["ready"] == "hospital-final-catalog", "ready observer fixture")
        page.locator("main").evaluate("(e)=>e.dataset.ready='error'")
        wait_terminal(page)
        require(state(page)["ready"] == "error", "error observer fixture")
    finally:
        page.close()

def watched(url, base, root):
    p,b = urlsplit(url),urlsplit(base)
    if (p.scheme,p.netloc) != (b.scheme,b.netloc) or not p.path.startswith(b.path):
        return None
    rel = p.path[len(b.path):]
    if rel == "product/": rel = "product/index.html"
    if not (rel.startswith(PACK) or rel.startswith("product/")):
        return None
    if ".." in Path(rel).parts or not (root/rel).is_file(): return None
    return rel

def run_context(browser, root, base, label, query, direct, m, fields, rows, report):
    ctx = browser.new_context(viewport={"width":1440,"height":900},accept_downloads=True)
    page = ctx.new_page()
    reqs, responses, finished, failed, errors = [], [], set(), [], []
    page.on("request",lambda req:reqs.append(req))
    page.on("response",lambda res:responses.append(res))
    page.on("requestfinished",lambda req:finished.add(req))
    page.on("requestfailed",lambda req:failed.append(req))
    page.on("pageerror",lambda e:errors.append(str(e)[:500]))
    try:
        marker=ctx.request.get(base+"regulatory-delivery.json",timeout=15000)
        require(marker.status==200 and digest(marker.body())==MARKER,"exact runtime provenance")
        for visit in ("fresh","warm"):
            for index,k in enumerate((KINDS[1],) if direct else KINDS):
                reqs.clear();responses.clear();finished.clear();failed.clear();errors.clear()
                case={"target":label,"entry":"utm" if query else "ordinary","mode":"direct" if direct else "ordered",
                      "visit":visit,"dataset":k,"expected_rows":len(rows[k]),"expected_shards":49}
                stem=f"{label}-{'utm' if query else 'ordinary'}-{'direct' if direct else 'ordered'}-{visit}-{k}"
                url=base+"product/"+query+"#hospital-final-catalog?"+urlencode({"kind":k,"state":""})
                start=time.monotonic();stage="navigation"
                try:
                    page.goto(url,wait_until="domcontentloaded",timeout=30000)
                    if visit=="warm" and index==0:page.reload(wait_until="domcontentloaded",timeout=30000)
                    stage="terminal_readiness"
                    try:
                        wait_terminal(page)
                        case["terminal_reached"]=True
                    except BrowserTimeout as e:
                        case["terminal_reached"]=False
                        case["error_stage"]=stage
                        case["error_message"]=str(e).replace("\n"," ")[:1000]
                    case["elapsed_ms"]=round((time.monotonic()-start)*1000)
                    case["state"]=state(page)
                    if case["state"]["ready"]=="hospital-final-catalog":
                        stage="full_csv"
                        result=page.locator("#final-catalog-research-results")
                        case["table_count_exact"]=result.locator("tbody tr").count()==min(25,len(rows[k]))
                        with page.expect_download(timeout=15000) as dl:
                            result.get_by_role("button",name="Export matching final catalog source records",exact=True).click()
                        with dl.value.path().open(newline="",encoding="utf-8") as fi:
                            actual=list(csv.DictReader(fi))
                        case["csv_exact"]=[(int(x["Source ordinal"]),[x[f] for f in fields[k]]) for x in actual]==[(o,[safe_csv(v) for v in vs]) for o,vs in rows[k]]
                        case["source_pin_exact"]=all(x["Dataset ID"]==m["sources"][k]["dataset_id"]
                            and x["Source SHA-256"]==m["sources"][k]["source_sha256"] for x in actual)
                        stage="detail"
                        result.get_by_role("button",name="View final catalog source row 1",exact=True).click()
                        cells=result.locator(".final-catalog-fields tbody tr")
                        case["detail_exact"]=cells.count()==len(fields[k]) and all(
                            cells.nth(i).locator("td").nth(0).inner_text()==f and
                            cells.nth(i).locator("td").nth(1).inner_text().split()==
                            (rows[k][0][1][i] or "Not reported (blank)").split() for i,f in enumerate(fields[k]))
                        case["no_inferred_facility_links"]=result.locator("a[href^='#facility']").count()==0
                        result.locator(".final-catalog-row-details").scroll_into_view_if_needed(timeout=5000)
                except Exception as e:
                    case.update(error_stage=stage,error_type=type(e).__name__,error_message=str(e).replace("\n"," ")[:1000])
                    case["state"]=state(page)
                try:
                    shot=OUT/(stem+".png")
                    page.screenshot(path=str(shot),animations="disabled",timeout=10000)
                    case["screenshot"]=shot.name
                    case["screenshot_sha256"]=digest(shot.read_bytes())
                except Exception as e:
                    case["screenshot_error"]=type(e).__name__
                case["requests"]=[{"path":watched(req.url,base,root),"finished":req in finished,
                                  "failed":req.failure} for req in reqs if watched(req.url,base,root)]
                watched_res=[]
                for res in responses:
                    path=watched(res.url,base,root)
                    if not path:continue
                    expected=digest((root/path).read_bytes())
                    got=None
                    if res.request in finished:
                        try:got=digest(res.body())
                        except Exception:pass
                    watched_res.append({"path":path,"status":res.status,"sha256":got,"expected_sha256":expected,
                                        "exact":None if got is None else got==expected,
                                        "response_end_ms":res.request.timing.get("responseEnd")})
                case["responses"]=watched_res
                case["failed_requests"]=[{"path":watched(req.url,base,root),"failure":req.failure} for req in failed]
                case["page_errors"]=list(errors)
                case["qualified_observation"]=all(case.get(x) is True for x in ("terminal_reached","table_count_exact","csv_exact","source_pin_exact","detail_exact","no_inferred_facility_links")) and case["state"]["ready"]=="hospital-final-catalog" and all(x["exact"] is True and x["status"]==200 for x in watched_res)
                report["cases"].append(case)
                (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    finally:
        ctx.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sealed",type=Path,required=True)
    args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="vha-sealed-") as td:
        root=Path(td)
        unpack(args.sealed,root)
        m,fields,rows=oracle(root)
        report={"scope":"Read-only national VHA catalog diagnostic; not full live acceptance",
                "deployed_commit":DEPLOYED,"marker_sha256":MARKER,"vha_manifest_sha256":MANIFEST,
                "fixture_population":dict(zip(KINDS,COUNTS)),"cases":[]}
        server=subprocess.Popen(["python","-m","http.server","8132","--bind","127.0.0.1"],cwd=root,
                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        local="http://127.0.0.1:8132/"
        try:
            for _ in range(100):
                try:
                    with urlopen(local+"regulatory-delivery.json",timeout=2):break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("sealed local HTTP unavailable")
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True,args=["--no-sandbox"])
                qualify_observer(browser)
                report["observer_fixture_pass"]=True
                for base,label,query,direct in [(local,"sealed","",False),(PUBLIC,"public","",False),
                    (PUBLIC,"public","?utm_source=chatgpt.com",False),(PUBLIC,"public","",True)]:
                    run_context(browser,root,base,label,query,direct,m,fields,rows,report)
                browser.close()
        finally:
            server.terminate();server.wait(timeout=5)
        require(len(report["cases"])==20,"exact bounded case inventory")
        print("VHA_NATIONAL_CATALOG_OBSERVATIONS",json.dumps({"cases":20,
             "qualified_observations":sum(x["qualified_observation"] for x in report["cases"])}))
        require(any(x["qualified_observation"] for x in report["cases"]),"no qualified observations; inspect errors")
if __name__=="__main__":
    main()
