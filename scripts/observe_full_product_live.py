"""Instrument the exact existing live acceptance suite without changing its test actions.

The original source remains untouched. Wrap its per-width body with failure-only
observation, execute the same assertions and limits against the deployed public
URL, then execute the unchanged legacy suite only if product passes. Read-only.
"""
import argparse
import ast
from collections import Counter, deque
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tarfile
import time
import traceback
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
PRODUCT_TEST_BLOB = "a95a81e293df22e77a1b65ef7939ed0e57867120"
LEGACY_TEST_BLOB = "1dd43d7e0026b2668a681002feabfb86d55d951b"
BASE = "https://jeremyhennessy.github.io/FacilitySignal/"
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "full-live-observer"
TAIL = 256
MAX_PENDING = 2048
MAX_HASH_BYTES = 20_000_000

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def git_blob(raw):
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()

def instrument(raw):
    # The AST statements of the original loop are reused, not rewritten.
    # No changes to its routes, waits, assertions, screenshots or CSV comparisons.
    tree = ast.parse(raw)
    loops = [n for n in ast.walk(tree) if isinstance(n, ast.For) and
             isinstance(n.target, ast.Name) and n.target.id == "width" and
             isinstance(n.iter, ast.Name) and n.iter.id == "widths"]
    require(len(loops)==1,"exact width loop")
    loop = loops[0]
    starts = [i for i,n in enumerate(loop.body) if isinstance(n,ast.FunctionDef) and n.name=="ready"]
    require(len(starts)==1 and starts[0]==4,"exact observer insertion boundary")
    i = starts[0]
    require(ast.unparse(loop.body[0]).startswith("ctx = b.new_context(")
            and ast.unparse(loop.body[1]) == "page = ctx.new_page()"
            and ast.unparse(loop.body[2]) == "errors = []"
            and ast.unparse(loop.body[3]).startswith("page.on('pageerror',")
            and ast.unparse(loop.body[-1]) == "ctx.close()", "exact per-width boundary")
    original = loop.body[i:-1]
    before = ast.dump(ast.Module(body=original,type_ignores=[]))
    setup = ast.parse("_observer = _observer_factory(page, width)").body[0]
    guard = ast.parse("try:\n    pass\nexcept Exception as _failure:\n    _observer.capture_failure(_failure)\n    raise\nelse:\n    _observer.completed()").body[0]
    guard.body=original
    require(ast.dump(ast.Module(body=guard.body,type_ignores=[]))==before,
            "original assertions/action AST preserved")
    ast.copy_location(setup,original[0])
    ast.copy_location(guard,original[0])
    loop.body=loop.body[:i]+[setup,guard,loop.body[-1]]
    return ast.fix_missing_locations(tree)

def public_path(url):
    p,b=urlsplit(url),urlsplit(BASE)
    if (p.scheme,p.netloc)!=(b.scheme,b.netloc) or not p.path.startswith(b.path):
        return None
    rel=p.path[len(b.path):]
    if not rel: rel="index.html"
    if rel=="product/": rel="product/index.html"
    if not re.fullmatch(r"[A-Za-z0-9._/-]{1,512}",rel) or ".." in Path(rel).parts:
        return None
    return rel

class FullLiveObserver:
    def __init__(self,page,width,sealed,report):
        self.page,self.width,self.sealed,self.report=page,width,sealed,report
        self.started=time.monotonic()
        self.pending={}
        self.tail=deque(maxlen=TAIL)
        self.completed_responses=deque(maxlen=TAIL)
        self.counts=Counter()
        self.page_errors=deque(maxlen=32)
        self.instrumentation_errors=Counter()
        self.pending_overflow=0
        self.page.on("request",self.safe(self.on_request))
        self.page.on("response",self.safe(self.on_response))
        self.page.on("requestfinished",self.safe(self.on_finished))
        self.page.on("requestfailed",self.safe(self.on_failed))
        self.page.on("pageerror",self.safe(lambda e:self.page_errors.append(str(e)[:500])))
    def safe(self,fn):
        def record(event):
            try:fn(event)
            except Exception as e:self.instrumentation_errors[type(e).__name__]+=1
        return record
    def now(self):
        return round((time.monotonic()-self.started)*1000)
    def on_request(self,req):
        path=public_path(req.url)
        if path is None:return
        self.counts["started"]+=1
        if len(self.pending)>=MAX_PENDING:
            self.pending_overflow+=1
            return
        self.pending[req]={"path":path,"start_ms":self.now(),"resource_type":req.resource_type}
    def on_response(self,res):
        if res.request not in self.pending:return
        item=self.pending[res.request]
        item["status"]=res.status
        item["response_ms"]=self.now()
        item["_response"]=res
        self.counts["http_"+str(res.status)]+=1
    def settle(self,req,failed):
        item=self.pending.pop(req,None)
        if item is None:return
        res=item.pop("_response",None)
        item.update(end_ms=self.now(),failure=req.failure if failed else None)
        self.counts["failed" if failed else "finished"]+=1
        self.tail.append(item)
        if not failed and res is not None:
            self.completed_responses.append((item,res))
    def on_finished(self,req):
        self.settle(req,False)
    def on_failed(self,req):
        self.settle(req,True)
    def summary(self):
        return {"width":self.width,"elapsed_ms":self.now(),"network_counts":dict(self.counts),
                "pending_count":len(self.pending),"pending_overflow":self.pending_overflow,
                "observer_errors":dict(self.instrumentation_errors),"page_errors":list(self.page_errors)}
    def persist(self):
        OUT.mkdir(parents=True,exist_ok=True)
        (OUT/"observer-report.json").write_text(json.dumps(self.report,indent=2)+"\n")
    def completed(self):
        self.report["completed_widths"].append(self.summary())
        self.persist()
    def capture_failure(self,exc):
        # Never replace the original exception with a secondary diagnostic failure.
        try:
            result=self.summary()
            result.update(error_type=type(exc).__name__,error_message=str(exc)[:2000],
                          traceback=[{"file":Path(x.filename).name,"line":x.lineno,"function":x.name}
                                     for x in traceback.extract_tb(exc.__traceback__)[-12:]],
                          route=urlsplit(self.page.url).fragment[:1000])
            try:
                result["dom"]=self.page.evaluate("""()=>{
                  const a=document.querySelector('main');
                  return {ready:a?.dataset.ready??null,heading:a?.querySelector('h1')?.innerText??null,
                    error:a?.querySelector('.error')?.innerText?.slice(0,500)??null,
                    loading:a?.querySelector('.loading')?.innerText?.slice(0,500)??null,
                    terminal:[...document.querySelectorAll('main [data-ready]')].slice(0,100).map(e=>({
                        id:e.id,ready:e.dataset.ready,kind:e.dataset.kind??null})),
                    selects:[...document.querySelectorAll('main select[name]')].slice(0,30).map(e=>({name:e.name,value:e.value})),
                    extension_qcor: (()=>{const e=document.querySelector('#extension-qcor-history');const d=document.querySelector('#extension-qcor-results');return {section_ready:e?.dataset.ready??null,section_text:e?.innerText?.slice(0,1000)??null,results_present:!!d,rows:d?.querySelectorAll('tbody tr').length??null,first_ordinal:d?.querySelector('tbody tr td')?.innerText??null};})(),
                    width:innerWidth,document_width:document.documentElement.scrollWidth};
                }""")
            except Exception as e:result["dom_error"]=type(e).__name__
            try:
                shot=OUT/("failure-"+str(self.width)+".png")
                self.page.screenshot(path=str(shot),animations="disabled",timeout=8000)
                result["screenshot"]={"file":shot.name,"sha256":digest(shot.read_bytes())}
            except Exception as e:result["screenshot_error"]=type(e).__name__
            # Capture the test's bounded public fixture expectation without changing the assertion.
            tb=exc.__traceback__
            while tb is not None:
                frame=tb.tb_frame
                if Path(frame.f_code.co_filename).name=="test_greenfield_product.py" and tb.tb_lineno==2064:
                    local=frame.f_locals
                    rec=local.get("erec",{})
                    result["extension_fixture"]={"source_id":local.get("sid"),"source_ccn":local.get("ecc"),"shard":local.get("esh"),"expected_rows":min(25,len(rec.get("rows",[])))}
                tb=tb.tb_next
            result["pending"]=[{k:v for k,v in x.items() if k!="_response"} for x in self.pending.values()]
            result["recent_requests"]=list(self.tail)
            # Rehash only completed public responses from the bounded tail, and
            # only where the exact sealed file exists. Never read pending bodies.
            checked=[]
            for item,res in list(self.completed_responses):
                path=self.sealed/item["path"]
                if not path.is_file() or not 0<path.stat().st_size<=MAX_HASH_BYTES:continue
                record={"path":item["path"],"status":item["status"],"end_ms":item["end_ms"],
                        "expected_sha256":digest(path.read_bytes())}
                try:
                    record["actual_sha256"]=digest(res.body())
                    record["exact"]=record["actual_sha256"]==record["expected_sha256"]
                except Exception as e:record["body_error"]=type(e).__name__
                checked.append(record)
            result["completed_response_checks"]=checked
            self.report["failure"]=result
            self.persist()
        except Exception as e:
            print("OBSERVER_CAPTURE_SECONDARY_ERROR",type(e).__name__,flush=True)

MARKER = "6aad6a3e2c714655f8b07c1cd3355a2719cfa5ec3ded82a2d147f1d82a59f438"
DEPLOYED = "92153e341e6c2c1fa30af28330fa8487fb20c527"

def unpack(archive, root):
    # Exact independently rehashed public Pages tar; no private data or source acquisition.
    require(archive.stat().st_size == 715642880, "exact sealed tar size")
    with archive.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() ==
                "d1b6f89eb05c5044eeade44ccd9efb2edf3f3197fa803a43ccbeeef3749fb2c3",
                "exact sealed tar digest")
    with tarfile.open(archive) as t:
        members = t.getmembers()
        require(len(members) == 3818 and sum(m.isfile() for m in members) == 3762
                and sum(m.isdir() for m in members) == 56
                and sum(m.size for m in members) == 712717005, "exact sealed inventory")
        require(all((m.isfile() or m.isdir()) and not m.name.startswith("/")
                    and ".." not in Path(m.name).parts for m in members), "sealed paths")
        t.extractall(root, filter="data")
    raw = (root / "regulatory-delivery.json").read_bytes()
    require(digest(raw) == MARKER, "exact deployed marker")
    d = json.loads(raw)
    require(d["source_commit"] == DEPLOYED and d["workflow_run"] == "47780881084"
            and d["source_observations"] == 4526547
            and d["runtime_manifest_sha256"] == "16336fab9ab163fd59bce2f06aa52cdcb00b0c5c46636ee3fdd2e28faf8c6b90", "exact deployed scope")
    require(sum(p.is_file() for p in root.rglob("*")) == 3762, "sealed file population")

def legacy_fire_diagnostic(legacy):
    """Target the failed legacy function without replacing any assertion."""
    require(git_blob(legacy.read_bytes()) == LEGACY_TEST_BLOB, "exact legacy test")
    from scripts import verify_pages_live_visual as original
    from playwright.sync_api import sync_playwright
    result = {"scope": "1440 legacy fire ordinary and UTM fresh/warm only",
              "deployed_commit": DEPLOYED, "legacy_blob": LEGACY_TEST_BLOB, "cases": []}
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            for query in ("", "?utm_source=chatgpt.com"):
                context = browser.new_context(viewport={"width":1440,"height":900})
                case = {"query": query}
                result["cases"].append(case)
                try:
                    case["result"] = original.fire_ordinary_entry(context, BASE, 1440, query)
                    case["status"] = "PASS"
                except Exception as exc:
                    case.update(status="FAIL", error_type=type(exc).__name__, error=str(exc)[:1000])
                    tb = exc.__traceback__
                    while tb:
                        if tb.tb_frame.f_code.co_name == "fire_ordinary_entry":
                            local = tb.tb_frame.f_locals
                            case.update(line=tb.tb_lineno, visit=local.get("visit"))
                            if tb.tb_lineno == 319:
                                case.update(address=local.get("address"), expected_sha256=local.get("expected"), responses=[])
                                for res in local.get("seen", [])[-12:]:
                                    item = {"status":res.status, "path":public_path(res.url)}
                                    case["responses"].append(item)
                                    try:
                                        for label in ("redirected_to","redirected_from"):
                                            other = getattr(res.request,label)
                                            item[label] = public_path(other.url) if other else None
                                        if res.status == 200:
                                            item["sha256"] = digest(res.body())
                                            item["exact"] = item["sha256"] == case["expected_sha256"]
                                    except Exception as capture_error:
                                        item["capture_error"] = type(capture_error).__name__
                            try:
                                page = local["page"]
                                case["visible_rows"] = page.locator(".advanced-results tbody tr").count()
                                shot = OUT / ("legacy-fire-failure-" + ("utm" if query else "ordinary") + ".png")
                                page.screenshot(path=str(shot), animations="disabled", timeout=8000)
                                case["screenshot_sha256"] = digest(shot.read_bytes())
                            except Exception as capture_error:
                                case["capture_error"] = type(capture_error).__name__
                        tb = tb.tb_next
                finally:
                    context.close()
                    (OUT/"legacy-fire-diagnostic.json").write_text(json.dumps(result,indent=2)+"\n")
        finally:
            browser.close()
    require(all(c["status"]=="PASS" for c in result["cases"]), "legacy fire diagnostic failed")


# The prior partial observer and the fire-only diagnostic collectively captured
# 726 of the 756 prepared legacy PNGs. Execute only the 14 remaining
# independent entry functions in the original order, with their original contexts.
LEGACY_ENTRIES = (
    "water_benchmark_entry", "county_reference_entry", "minnesota_industry_entry",
    "irf_ordinary_entry", "fire_ordinary_entry", "hospice_zip_entry",
    "hha_zip_service_entry", "water_pathway_entry", "sprinkler_policy_entry",
    "dialysis_combined_entry",
)

def legacy_remaining_plan(raw):
    require(git_blob(raw) == LEGACY_TEST_BLOB, "exact legacy test")
    tree = ast.parse(raw)
    run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run")
    loops = [n for n in ast.walk(run) if isinstance(n, ast.For) and
             isinstance(n.target, ast.Name) and n.target.id == "query"]
    require(len(loops) == 1, "exact original query loop")
    loop = loops[0]
    require(ast.literal_eval(loop.iter) == ("", "?utm_source=chatgpt.com"), "exact original query order")
    require(len(loop.body) == 20, "ten exact context pairs")
    for i, name in enumerate(LEGACY_ENTRIES):
        ctx, guard = loop.body[2*i:2*i+2]
        require(isinstance(ctx, ast.Assign) and len(ctx.targets) == 1 and
                isinstance(ctx.targets[0], ast.Name), "exact context assignment")
        var = ctx.targets[0].id
        require(ast.unparse(ctx.value) == "browser.new_context(viewport={'width': width, 'height': 900})",
                "exact original context")
        require(isinstance(guard, ast.Try) and not guard.handlers and not guard.orelse and
                len(guard.body) == len(guard.finalbody) == 1 and
                ast.unparse(guard.body[0]) == f"results.append({name}({var}, base, width, query))" and
                ast.unparse(guard.finalbody[0]) == f"{var}.close()", "exact original entry action")
    return [("", n) for n in LEGACY_ENTRIES[5:]] + [
        ("?utm_source=chatgpt.com", n) for n in LEGACY_ENTRIES if n != "fire_ordinary_entry"]

def legacy_remaining_diagnostic(legacy):
    from scripts import verify_pages_live_visual as original
    from playwright.sync_api import sync_playwright
    plan = legacy_remaining_plan(legacy.read_bytes())
    report = {"scope": "1440 outstanding legacy ordinary/UTM entry assertions only",
              "deployed_commit": DEPLOYED, "legacy_blob": LEGACY_TEST_BLOB,
              "prior_partial_run": 47791774369, "fire_only_run": 47800901040,
              "cases": []}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=["--no-sandbox"])
        try:
            for query, name in plan:
                context = browser.new_context(viewport={"width":1440,"height":900})
                case = {"query":query, "function":name}
                report["cases"].append(case)
                try:
                    case["result"] = getattr(original, name)(context, BASE, 1440, query)
                    case["status"] = "PASS"
                except Exception as exc:
                    case.update(status="FAIL", error_type=type(exc).__name__, error=str(exc)[:1000])
                    tb = exc.__traceback__
                    while tb is not None:
                        if tb.tb_frame.f_code.co_name == name:
                            local = tb.tb_frame.f_locals
                            case.update(line=tb.tb_lineno, visit=local.get("visit"),
                                        address=local.get("address"), expected_sha256=local.get("expected"))
                            responses = local.get("seen", [])
                            if isinstance(responses, list):
                                case["responses"] = []
                                for res in responses[-12:]:
                                    item = {"status":res.status, "path":public_path(res.url)}
                                    case["responses"].append(item)
                                    try:
                                        if res.status == 200:
                                            item["sha256"] = digest(res.body())
                                    except Exception as capture_error:
                                        item["capture_error"] = type(capture_error).__name__
                            try:
                                shot = OUT / ("legacy-remaining-" + name + ("-utm" if query else "-ordinary") + ".png")
                                local["page"].screenshot(path=str(shot), animations="disabled", timeout=8000)
                                case["screenshot_sha256"] = digest(shot.read_bytes())
                            except Exception as capture_error:
                                case["capture_error"] = type(capture_error).__name__
                        tb = tb.tb_next
                finally:
                    context.close()
                    (OUT/"legacy-remaining-diagnostic.json").write_text(json.dumps(report,indent=2)+"\n")
        finally:
            browser.close()
    require(len(report["cases"]) == 14 and all(c["status"]=="PASS" for c in report["cases"]),
            "outstanding legacy entry diagnostic failed")


def main():
    # Browser-only dependencies belong to executable diagnostics, not pure unit-test imports.
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sealed",type=Path,required=True)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--legacy-fire-only",action="store_true")
    modes.add_argument("--legacy-remaining-only",action="store_true")
    args=p.parse_args()
    product=ROOT/"scripts/test_greenfield_product.py"
    legacy=ROOT/"scripts/verify_pages_live_visual.py"
    raw=product.read_bytes()
    require(git_blob(raw)==PRODUCT_TEST_BLOB and git_blob(legacy.read_bytes())==LEGACY_TEST_BLOB,
            "exact original acceptance scripts")
    tree=instrument(raw)
    OUT.mkdir(parents=True,exist_ok=True)
    report={"scope":"Read-only full ordinary/UTM warm-cache acceptance, original test AST preserved",
            "deployed_commit":DEPLOYED,"marker_sha256":MARKER,
            "product_test_blob":PRODUCT_TEST_BLOB,"product_test_sha256":digest(raw),
            "legacy_test_blob":LEGACY_TEST_BLOB,"legacy_test_sha256":digest(legacy.read_bytes()),
            "completed_widths":[],"status":"RUNNING"}
    try:
        with tempfile.TemporaryDirectory(prefix="full-live-sealed-") as td:
            sealed=Path(td)
            unpack(args.sealed,sealed)
            for name in ("index.html","product/index.html","product/product.js","product/product.css","product/client.css","web/pages.js","web/pages.css"):
                require(digest((sealed/name).read_bytes())==digest((ROOT/name).read_bytes()),"checkout versus sealed asset parity")
            (OUT/"observer-report.json").write_text(json.dumps(report,indent=2)+"\n")
            if args.legacy_remaining_only:
                legacy_remaining_diagnostic(legacy)
                report["status"]="REMAINING_LEGACY_DIAGNOSTIC_PASS"
                return
            if args.legacy_fire_only:
                legacy_fire_diagnostic(legacy)
                report["status"]="DIAGNOSTIC_ONLY_PASS"
                return
            sys.argv=[str(product),"--live"]
            globals_={"__name__":"__main__","__file__":str(product),
                      "_observer_factory":lambda page,width:FullLiveObserver(page,width,sealed,report)}
            exec(compile(tree,str(product),"exec"),globals_)
            require([x["width"] for x in report["completed_widths"]]==[390,768,1024,1440,1920,2560,3440],
                    "complete product width evidence")
            report["product_pass"]=True
            (OUT/"observer-report.json").write_text(json.dumps(report,indent=2)+"\n")
            subprocess.run([sys.executable,str(legacy)],cwd=ROOT,check=True)
            report["legacy_pass"]=True
            report["status"]="PASS"
    except Exception as e:
        report["status"]="FAIL"
        report["outer_error_type"]=type(e).__name__
        report["outer_error_message"]=str(e)[:1000]
        raise
    finally:
        (OUT/"observer-report.json").write_text(json.dumps(report,indent=2)+"\n")

if __name__=="__main__":
    main()
