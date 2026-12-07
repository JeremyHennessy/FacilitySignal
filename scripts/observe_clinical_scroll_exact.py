"""Target exact clinical scroll-reset failure on the sealed and public runtime.

Use the original source-oracle, dossier actions and strict assertions from the
pinned deployed test. Narrow only the scenario population, not its assertions.
Passive observation can affect timing. This control waits for native scrollend and six stable animation frames before the original endpoint assignment; original strict assertions remain. Diagnostic only, never full acceptance.
"""
import argparse
import ast
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import textwrap
import time
import traceback
from urllib.parse import urlencode
from urllib.request import urlopen

DEPLOYED = "cca912cb1a94412969f9fb913b1af05f529c698a"
RUN = "47830591352"
TEST_BLOB = "cadcd89333a6edd8826bad2623c413e45273ef94"
TAR_SHA = "1c2cc2b45da3af0bc06aa3f14b943b4dece64b5840329f7f828b3800e674be22"
MARKER = "385ddc2a1b29ffb5314ed176659f05d9bae07ed5f321e49c13a10dbc74e99315"
MANIFEST = "8e3da40ca9d69475cc2cfbfbcd62e0589533113d7cc320265c4886a48f14ed19"
PUBLIC = "https://jeremyhennessy.github.io/FacilitySignal/product/"
LOCAL = "http://127.0.0.1:8120/product/"
ASSETS = ("index.html", "product.css", "client.css", "product.js")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()

def unpack(archive, root):
    require(archive.stat().st_size == 715642880, "exact sealed tar size")
    with archive.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == TAR_SHA, "exact sealed tar SHA256")
    with tarfile.open(archive) as tar:
        members = tar.getmembers()
        require(len(members) == 3818 and sum(m.isfile() for m in members) == 3762
                and sum(m.isdir() for m in members) == 56
                and sum(m.size for m in members) == 712717254, "exact sealed inventory")
        require(len({m.name for m in members}) == len(members)
                and all((m.isfile() or m.isdir()) and not m.name.startswith("/")
                        and ".." not in Path(m.name).parts for m in members), "sealed path boundary")
        tar.extractall(root, filter="data")
    raw = (root/"regulatory-delivery.json").read_bytes()
    require(digest(raw) == MARKER, "exact marker bytes")
    marker = json.loads(raw)
    require(marker["source_commit"] == DEPLOYED and marker["workflow_run"] == RUN
            and marker["runtime_manifest_sha256"] == MANIFEST
            and marker["source_observations"] == 4526547, "exact deployment lineage")
    require(sum(p.is_file() for p in root.rglob("*")) == 3762, "sealed file population")

def original_code(raw):
    """The exact Git blob is required before extracting unchanged code blocks."""
    require(git_blob(raw) == TEST_BLOB, "exact deployed test blob")
    source = raw.decode("utf-8")
    tree = ast.parse(source)
    lines = source.splitlines(keepends=True)
    def named(name):
        matches = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == name]
        require(len(matches) == 1, "exact original function: "+name)
        node = matches[0]
        body = textwrap.dedent("".join(lines[node.lineno-1:node.end_lineno]))
        if name == "clinical_original_field_keyboard":
            # Add only instrumentation/synchronization to the exact pinned original.
            # Original keyboard movement, focus, geometry and reset assertions remain.
            before = '        page.keyboard.press("ArrowRight")'
            endpoint = '        region.evaluate("el=>el.scrollLeft=el.scrollWidth")'
            require(body.count(before) == body.count(endpoint) == 1, "exact control insertion points")
            body = body.replace(before, '        arm_native_scrollend(region)\n'+before)
            body = body.replace(endpoint, '        await_native_scrollend(region)\n'+endpoint)
        return compile(body, name, "exec")
    oracle = textwrap.dedent("".join(lines[182:200]))
    actions = textwrap.dedent("".join(lines[2486:2517]))
    require(oracle.startswith('clroot=ROOT/"web/cms-hospital-clinical"')
            and oracle.rstrip().splitlines()[-1].startswith("clbench="), "original oracle boundaries")
    nodes = ast.parse(actions).body
    require(len(nodes) == 5 and isinstance(nodes[-1], ast.For)
            and [type(n) for n in nodes[:-1]] == [ast.Expr, ast.Expr, ast.Assign, ast.Expr]
            and ast.unparse(nodes[1]) == "ready('facility')"
            and ast.unparse(nodes[3]) == "clsec.wait_for(timeout=30000)"
            and ast.unparse(nodes[-1].iter) == "clhospital"
            and ast.unparse(nodes[-1].body[-1]).endswith(".is_disabled()"), "original dossier action boundaries")
    return {name:named(name) for name in ("verified_revalidated_asset", "clinical_original_field_keyboard",
                "clinical_original_field_restore","ready","capture","csv_value")}, \
        compile(oracle, "original-clinical-oracle", "exec"), compile(actions, "original-clinical-dossier", "exec")

def arm_native_scrollend(region):
    region.evaluate("""el => {
        if (!("onscrollend" in el)) throw Error("native scrollend unavailable");
        el.__fsControlEnded = false;
        el.addEventListener("scrollend", () => { el.__fsControlEnded = true; }, {once:true});
    }""")

def await_native_scrollend(region):
    result = region.evaluate("""el => new Promise(resolve => {
        const start = performance.now();
        let previous = el.scrollLeft, stable = 0;
        function sample() {
            const x = el.scrollLeft;
            stable = x === previous ? stable+1 : 0;
            previous = x;
            if (el.__fsControlEnded && stable >= 6) {
                resolve({ended:true, stable, x, elapsed:performance.now()-start});
            } else if (performance.now()-start > 3000) {
                resolve({ended:el.__fsControlEnded, stable, x, elapsed:performance.now()-start});
            } else requestAnimationFrame(sample);
        }
        requestAnimationFrame(sample);
    })""")
    require(result["ended"] and result["stable"] >= 6 and result["x"] > 0,
            "native scroll settlement not established: "+json.dumps(result))
    return result

# Passive, bounded trace. No scrolling, preventDefault, focus changes or waits.
# Record geometry on changed animation-frame states and capture scroll/key/focus events.
TRACE = r"""(() => {
    const trace = [], selector = '.clinical-row-details > section > .table-scroll[aria-label="Clinical original source fields"]';
    let last = '', start = performance.now();
    function sample(event, target) {
        const el = target?.matches?.(selector) ? target : document.querySelector(selector);
        if (!el) return;
        const row = {t: Math.round(performance.now()-start), event,
            kind: el.closest('[data-kind]')?.dataset.kind ?? null,
            x: el.scrollLeft, max: el.scrollWidth-el.clientWidth,
            active: document.activeElement === el};
        const k = JSON.stringify([row.kind,row.x,row.max,row.active]);
        if (event === 'frame' && k === last) return;
        last = k; trace.push(row); if (trace.length > 2048) trace.shift();
    }
    for (const event of ['scroll','focusin','focusout','keydown','keyup']) {
        document.addEventListener(event, e => {
            if (event.startsWith('key') && e.key !== 'ArrowRight') return;
            if (e.target?.matches?.(selector)) sample(event, e.target);
        }, {capture:true,passive:true});
    }
    function frame() {sample('frame'); requestAnimationFrame(frame);}
    requestAnimationFrame(frame);
    window.__fsClinicalTrace = {read: () => trace.slice(), mark: () => {trace.length=0; last='';start=performance.now();}};
})();"""

def case_run(browser, origin, query, width, root, code, oracle_env, out, report, expect):
    context = browser.new_context(viewport={"width":width,"height":900}, accept_downloads=True)
    context.add_init_script(TRACE)
    page = context.new_page()
    hashes = {name:digest((root/"product"/name).read_bytes()) for name in ASSETS}
    asset_urls = {origin+name+"?v="+hashes[name][:16]:name for name in ASSETS[1:]}
    responses, events, wire, errors = [], [], [], []
    page.on("response",lambda r:responses.append(r) if r.url in asset_urls else None)
    page.on("pageerror",lambda e:errors.append(str(e)[:500]))
    cdp = context.new_cdp_session(page)
    cdp.send("Network.enable")
    cdp.on("Network.responseReceived",lambda e:events.append(e) if e["response"]["url"] in asset_urls else None)
    cdp.on("Network.responseReceivedExtraInfo",lambda e:wire.append((e["requestId"],e["statusCode"])))
    cold_verified = set()
    try:
        for warm in (False,True):
            label = ("public" if origin == PUBLIC else "local")+"-"+("utm" if query else "ordinary")+"-"+str(width)+"-"+("warm" if warm else "fresh")
            folder = out/label; folder.mkdir()
            case = {"label":label,"origin":origin,"query":query,"width":width,"warm":warm,"assets":{}}
            report["cases"].append(case)
            env = dict(oracle_env, ROOT=root, BASE=origin+query, width=width, page=page, OUT=folder,
                       expect=expect, csv=csv, re=re, urlencode=urlencode, layout_checks=[], hashlib=hashlib,
                       arm_native_scrollend=arm_native_scrollend, await_native_scrollend=await_native_scrollend)
            for item in code.values():
                exec(item,env)
            try:
                responses.clear();events.clear();wire.clear();errors.clear()
                if warm:
                    # Re-enter the original entry route before a real warm reload;
                    # the previous diagnostic ended on the dossier route.
                    page.goto(origin+query+"#landscape",wait_until="load",timeout=30000)
                    responses.clear();events.clear();wire.clear();errors.clear()
                    response=page.reload(wait_until="load",timeout=30000)
                else:
                    response=page.goto(origin+query+"#landscape",wait_until="load",timeout=30000)
                require(response is not None and response.status == 200 and digest(response.body()) == hashes["index.html"],"exact entry HTML")
                case["assets"]["index.html"] = hashes["index.html"]
                page.locator('main[data-ready]').wait_for(timeout=30000)
                for address,name in asset_urls.items():
                    found = [r for r in responses if r.url == address]
                    require(found,"missing browser asset "+name)
                    res = found[-1]
                    if res.status == 304:
                        value = env["verified_revalidated_asset"](res,address,hashes[name],warm=warm,
                            cold_verified=name in cold_verified,cdp=cdp,events=events,extras=wire)
                        case["assets"][name] = value
                    else:
                        require(res.status == 200 and digest(res.body()) == hashes[name],"exact browser asset "+name)
                        case["assets"][name] = {"status":res.status,"sha256":hashes[name]}
                        if not warm:cold_verified.add(name)
                page.evaluate("window.__fsClinicalTrace.mark()")
                exec(oracle_env["_actions"],env)
                require(not errors,"page errors")
                case["status"] = "PASS"
            except Exception as exc:
                case.update(status="FAIL",error_type=type(exc).__name__,error=str(exc)[:1500],
                    last_kind=env.get("kind"),stack=[{"file":Path(f.filename).name,"line":f.lineno,"function":f.name}
                        for f in traceback.extract_tb(exc.__traceback__)[-10:]])
            finally:
                try:
                    case["trace"] = page.evaluate("window.__fsClinicalTrace?.read() ?? []")
                    case["final"] = page.evaluate("""() => {const e=document.querySelector('.clinical-row-details > section > .table-scroll');
                        return e ? {x:e.scrollLeft,max:e.scrollWidth-e.clientWidth,active:document.activeElement===e,
                            kind:e.closest('[data-kind]')?.dataset.kind ?? null,scrollBehavior:getComputedStyle(e).scrollBehavior} : null;}""")
                    case["page_errors"] = errors[:32]
                    case["layout_checks"] = env["layout_checks"]
                    if case["status"] == "FAIL":
                        shot=folder/"failure.png"
                        page.screenshot(path=str(shot),animations="disabled",timeout=8000)
                        case["failure_screenshot_sha256"]=digest(shot.read_bytes())
                except Exception as observation_error:
                    case["observation_error"]=type(observation_error).__name__
                (out/"clinical-scroll-observation.json").write_text(json.dumps(report,indent=2)+"\n")
    finally:
        context.close()

def main():
    from playwright.sync_api import sync_playwright, expect
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sealed",type=Path,required=True)
    parser.add_argument("--source",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    require(not args.out.exists(),"new evidence directory")
    args.out.mkdir(parents=True)
    code,oracle,actions=original_code((args.source/"scripts/test_greenfield_product.py").read_bytes())
    report={"scope":"Native scrollend settlement control, original five clinical dossier categories and assertions, 390/768, sealed and public, ordinary/UTM fresh/warm; not full gate",
            "deployed_commit":DEPLOYED,"test_git_blob":TEST_BLOB,"sealed_tar_sha256":TAR_SHA,"cases":[]}
    with tempfile.TemporaryDirectory(prefix="clinical-exact-runtime-") as td:
        root=Path(td);unpack(args.sealed,root)
        for name in ASSETS:
            require((args.source/"product"/name).read_bytes()==(root/"product"/name).read_bytes(),"source/sealed asset parity "+name)
        env={"ROOT":root,"json":json,"hashlib":hashlib,"_actions":actions}
        exec(oracle,env)
        report["fixture"]={"state":env["clstate"],"ccn":env["clccn"],"categories":list(env["clhospital"])}
        report["verified_clinical_shards"]=len(env["clm"]["shards"])
        server=subprocess.Popen([sys.executable,"-m","http.server","8120","--bind","127.0.0.1","--directory",str(root)],
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    with urlopen(LOCAL,timeout=2) as response:
                        require(response.status==200,"local server ready")
                    break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("local sealed server unavailable")
            with sync_playwright() as playwright:
                browser=playwright.chromium.launch(headless=True,args=["--no-sandbox"])
                try:
                    report["chromium"]=browser.version
                    for width in (390,768):
                        for origin in (LOCAL,PUBLIC):
                            for query in ("","?utm_source=chatgpt.com"):
                                case_run(browser,origin,query,width,root,code,env,args.out,report,expect)
                finally:browser.close()
        finally:
            server.terminate();server.wait(timeout=15)
    report["status"]="PASS_DIAGNOSTIC_ONLY" if len(report["cases"])==16 and all(c["status"]=="PASS" and "observation_error" not in c for c in report["cases"]) else "FAIL_DIAGNOSTIC"
    (args.out/"clinical-scroll-observation.json").write_text(json.dumps(report,indent=2)+"\n")
    require(report["status"]=="PASS_DIAGNOSTIC_ONLY","one or more original targeted clinical assertions or evidence checks failed")

if __name__=="__main__":
    main()
