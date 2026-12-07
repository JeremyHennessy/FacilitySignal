"""Instrument the exact existing live acceptance suite without changing its test actions.

The original source remains untouched. Insert only the already tested native
scroll settlement calls in the pinned clinical keyboard helper and wrap its
per-width body with read-only failure observation. Execute all original product
and legacy acceptance assertions against the actual public URL.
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
PRODUCT_TEST_BLOB = "cadcd89333a6edd8826bad2623c413e45273ef94"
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

# Reuse the exact already-qualified targeted diagnostic, including its sealed
# release pins and fail-closed native scroll settlement functions.
from scripts import observe_clinical_scroll_exact as control

def synchronized_source(raw):
    require(git_blob(raw)==PRODUCT_TEST_BLOB==control.TEST_BLOB,"exact original product test")
    control.original_code(raw)
    source=raw.decode("utf-8")
    tree=ast.parse(source)
    funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="clinical_original_field_keyboard"]
    require(len(funcs)==1,"exact clinical helper")
    lines=source.splitlines(keepends=True); fn=funcs[0]
    body="".join(lines[fn.lineno-1:fn.end_lineno])
    before='        page.keyboard.press("ArrowRight")'
    endpoint='        region.evaluate("el=>el.scrollLeft=el.scrollWidth")'
    require(body.count(before)==body.count(endpoint)==1,"exact tested synchronization insertion points")
    changed=body.replace(before,'        arm_native_scrollend(region)\n'+before).replace(endpoint,'        await_native_scrollend(region)\n'+endpoint)
    require(changed.replace('        arm_native_scrollend(region)\n','').replace('        await_native_scrollend(region)\n','')==body,"original clinical actions preserved")
    return ("".join(lines[:fn.lineno-1])+changed+"".join(lines[fn.end_lineno:])).encode("utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sealed",type=Path,required=True)
    p.add_argument("--source",type=Path,required=True)
    args=p.parse_args()
    source=args.source.resolve()
    product=source/"scripts/test_greenfield_product.py"
    legacy=source/"scripts/verify_pages_live_visual.py"
    raw=product.read_bytes()
    require(git_blob(raw)==PRODUCT_TEST_BLOB and git_blob(legacy.read_bytes())==LEGACY_TEST_BLOB,"exact original acceptance scripts")
    patched=synchronized_source(raw)
    tree=instrument(patched)
    OUT.mkdir(parents=True,exist_ok=True)
    report={"scope":"Full original ordinary/UTM warm-cache acceptance with tested native scroll settlement and read-only observer",
            "deployed_commit":control.DEPLOYED,"marker_sha256":control.MARKER,
            "sealed_tar_sha256":control.TAR_SHA,"product_test_blob":PRODUCT_TEST_BLOB,
            "product_test_sha256":digest(raw),"synchronized_source_sha256":digest(patched),
            "legacy_test_blob":LEGACY_TEST_BLOB,"legacy_test_sha256":digest(legacy.read_bytes()),
            "settlement_control_source_sha256":digest(Path(control.__file__).read_bytes()),
            "completed_widths":[],"status":"RUNNING"}
    try:
        with tempfile.TemporaryDirectory(prefix="full-live-sealed-") as td:
            sealed=Path(td)
            control.unpack(args.sealed,sealed)
            for name in ("index.html","product/index.html","product/product.js","product/product.css","product/client.css","web/pages.js","web/pages.css"):
                require((sealed/name).read_bytes()==(source/name).read_bytes(),"checkout versus sealed asset parity: "+name)
            (OUT/"observer-report.json").write_text(json.dumps(report,indent=2)+"\n")
            saved_argv=sys.argv
            try:
                sys.argv=[str(product),"--live"]
                globals_={"__name__":"__main__","__file__":str(product),
                          "arm_native_scrollend":control.arm_native_scrollend,
                          "await_native_scrollend":control.await_native_scrollend,
                          "_observer_factory":lambda page,width:FullLiveObserver(page,width,sealed,report)}
                exec(compile(tree,str(product),"exec"),globals_)
            finally:
                sys.argv=saved_argv
            require([x["width"] for x in report["completed_widths"]]==[390,768,1024,1440,1920,2560,3440],"complete product width evidence")
            report["product_pass"]=True
            (OUT/"observer-report.json").write_text(json.dumps(report,indent=2)+"\n")
            subprocess.run([sys.executable,str(legacy)],cwd=source,check=True)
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
