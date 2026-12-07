"""Bounded read-only diagnosis of new 768px legacy HHA full-page blank-table capture.

Execute the exact pinned original common route actions and HHA fixture branch.
Preserve the original screenshot and assertions; separately prove complete visible
table text and capture direct table, viewport and post-scroll full page.
No application changes, public deployment, new data or full-acceptance claim.
"""
import argparse
import ast
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback
from urllib.request import urlopen

DEPLOYED = "ebfb17364fbdf2c8b6bec3c1bcf5ee88d3bf2390"
RUN = "47904201512"
TEST_BLOB = "1dd43d7e0026b2668a681002feabfb86d55d951b"
TAR_SHA = "05d6d5e8224716e1250bba792bb73932141b67b65c4d7e07faa10cd85b0e1c79"
MARKER = "34ed360c8377cedc22cace6c74ebb972d5c163b778ce384bb7714af0077f2ef6"
MANIFEST = "eb9f30b02922c528f759054c22dd929fcd3809a12bbfa4efeab1ad33b5197772"
PUBLIC = "https://jeremyhennessy.github.io/FacilitySignal/"
LOCAL = "http://127.0.0.1:8098/"
FIXTURE = "hha-medicare-handoff"
WIDTH = 768
# Exact first two cells from profileSources in the pinned unchanged legacy renderer.
EXPECTED = [
    ["Provider identity","Published source record"],
    ["Comparable capacity","No qualified unit"],
    ["Nursing citation aggregates","No facility-linked public evidence"],
    ["Certification registry evidence","Individual relationships not published"],
    ["Clinical service capability","Six same-source Care Compare service indicators"],
    ["PECOS organizational roles","Individual relationships not published"],
    ["Equipment and environment","Individual relationships not published"],
    ["Property / procurement","No qualified public facility relationships"],
]

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def git_blob(raw):
    return hashlib.sha1(("blob "+str(len(raw))+"\0").encode()+raw).hexdigest()

def original_actions(raw):
    require(git_blob(raw)==TEST_BLOB,"exact legacy acceptance source")
    tree=ast.parse(raw)
    run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="run")
    loops=[n for n in ast.walk(run) if isinstance(n,ast.For) and ast.unparse(n.target)=="(name, route, ready)" and ast.unparse(n.iter)=="ROUTES"]
    require(len(loops)==1,"exact original route loop")
    body=loops[0].body
    prefix=body[:10]
    require(len(prefix)==10 and ast.unparse(prefix[0])=="responses.clear()" and
            ast.unparse(prefix[1]).startswith("page.goto(base + '#' + route,") and
            ast.unparse(prefix[2])=="ready(page).wait_for(timeout=30000)" and
            isinstance(prefix[4],ast.Assert) and isinstance(prefix[5],ast.Assert) and
            ast.unparse(prefix[6])=="page.evaluate('window.scrollTo(0,0)')" and
            ast.unparse(prefix[8]).startswith("page.screenshot("),"original common route boundary")
    matches=[n for n in body if isinstance(n,ast.If) and ast.unparse(n.test)=="name in HHA_MEDICARE_FIXTURES"]
    require(len(matches)==1,"exact HHA fixture branch")
    branch=matches[0]
    require(any(isinstance(n,ast.Expr) and ast.unparse(n).startswith("page.reload(") for n in branch.body)
            and ast.unparse(branch.body[-1]).startswith("page.screenshot("),"original HHA reload and full capture")
    nodes=prefix+[branch]
    return compile(ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[])),"exact-original-hha-actions","exec")

def unpack(archive,root):
    require(archive.stat().st_size==715642880,"sealed tar size")
    with archive.open("rb") as f:
        require(hashlib.file_digest(f,"sha256").hexdigest()==TAR_SHA,"sealed tar digest")
    with tarfile.open(archive) as t:
        members=t.getmembers()
        require(len(members)==3818 and len({m.name for m in members})==3818 and
                sum(m.isfile() for m in members)==3762 and sum(m.isdir() for m in members)==56 and
                sum(m.size for m in members)==712724571,"exact sealed inventory")
        require(all((m.isfile() or m.isdir()) and not m.name.startswith("/") and ".." not in Path(m.name).parts for m in members),"safe sealed paths")
        t.extractall(root,filter="data")
    raw=(root/"regulatory-delivery.json").read_bytes()
    require(sha(raw)==MARKER,"exact marker")
    d=json.loads(raw)
    require(d["source_commit"]==DEPLOYED and d["workflow_run"]==RUN and d["runtime_manifest_sha256"]==MANIFEST and d["source_observations"]==4526547,"release lineage")

def load_original(source):
    path=source/"scripts/verify_pages_live_visual.py"
    code=original_actions(path.read_bytes())
    spec=importlib.util.spec_from_file_location("exact_legacy_acceptance",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module,code

def table_state(page,expect):
    table=page.locator(".profile-evidence-table")
    expect(page.get_by_role("heading",name="Evidence availability for this record",exact=True)).to_have_count(1)
    expect(table).to_have_count(1);expect(table.locator("tbody tr")).to_have_count(8)
    rows=[row.locator("td").all_inner_texts() for row in table.locator("tbody tr").all()]
    require([r[:2] for r in rows]==EXPECTED,"exact source-derived table contents")
    require(all(len(r)==3 and r[2].strip() for r in rows),"all research cells present")
    return table,{"rows":rows,"text_sha256":sha(table.inner_text().encode("utf-8"))}

def supplemental(page,folder,expect):
    table,before=table_state(page,expect)
    scroll=page.evaluate("()=>[scrollX,scrollY]")
    horizontal=table.evaluate("e=>e.scrollLeft")
    info={"before":before,"initial_scroll":scroll,"captures":{}}
    def capture(name,locator=None,full=False):
        shot=folder/(name+".png")
        if locator is not None:locator.screenshot(path=str(shot),animations="disabled")
        else:page.screenshot(path=str(shot),animations="disabled",full_page=full)
        _,after=table_state(page,expect)
        require(after==before,"table changed while capturing "+name)
        info["captures"][name]={"file":shot.name,"sha256":sha(shot.read_bytes())}
    try:
        table.scroll_into_view_if_needed(timeout=8000);expect(table).to_be_visible()
        info["visible_geometry"]=table.evaluate("""e=>{const r=e.getBoundingClientRect();return {rect:[r.x,r.y,r.width,r.height],client:[e.clientWidth,e.clientHeight],extent:[e.scrollWidth,e.scrollHeight],viewport:[innerWidth,innerHeight]}}""")
        capture("evidence-table",table)
        capture("evidence-viewport")
        page.evaluate("window.scrollTo(0,0)")
        capture("post-scroll-full",full=True)
    finally:
        table.evaluate("(e,x)=>e.scrollLeft=x",horizontal)
        page.evaluate("([x,y])=>window.scrollTo(x,y)",scroll)
    require(table_state(page,expect)[1]==before and page.evaluate("()=>[scrollX,scrollY]")==scroll,"restore exact original state")
    return info

def case_run(browser,module,actions,base,query,folder,expect):
    context=browser.new_context(viewport={"width":WIDTH,"height":900})
    page=context.new_page();errors=[];responses=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("response",lambda r:responses.append(r))
    case={"origin":base,"query":query,"width":WIDTH,"fixture":FIXTURE}
    try:
        # Verify ordinary/UTM fresh and warm entry bytes using the unchanged original helper.
        case["entry"]=module.ordinary_entry(browser,base,query,1)
        if query:
            # Retain the same UTM query for the fixture in this independent context.
            fixture_base=base+query
        else:fixture_base=base
        name,route,ready=next(r for r in module.ROUTES if r[0]==FIXTURE)
        # Original route block compares projection response URL with base+projection.
        # The route uses the ordinary base as originally authored; UTM is an independent
        # entry test above. Do not alter original assertions or source URLs.
        env=dict(vars(module),page=page,base=base,route=route,ready=ready,name=name,width=WIDTH,
                 errors=errors,responses=responses,OUT=folder)
        if query:page.goto(fixture_base+"#"+route,wait_until="load",timeout=30000)
        exec(actions,env)
        full=folder/f"{WIDTH}-{FIXTURE}-full.png"
        case["original_full_sha256"]=sha(full.read_bytes())
        case["supplemental"]=supplemental(page,folder,expect)
        require(not errors,"page errors")
        case["status"]="PASS"
    except Exception as e:
        case.update(status="FAIL",error_type=type(e).__name__,error=str(e)[:1800],
                    traceback=[{"line":f.lineno,"function":f.name} for f in traceback.extract_tb(e.__traceback__)[-8:]])
    finally:context.close()
    return case

def main():
    from playwright.sync_api import sync_playwright,expect
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--sealed",type=Path,required=True)
    p.add_argument("--source",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
    module,actions=load_original(a.source.resolve())
    report={"scope":"Exact original 768 HHA fixture + supplemental visible-table diagnostic; not full acceptance","deployed_commit":DEPLOYED,"test_git_blob":TEST_BLOB,"cases":[]}
    with tempfile.TemporaryDirectory(prefix="legacy-hha-exact-") as td:
        root=Path(td);unpack(a.sealed,root)
        for name in module.HASHES:
            require(sha((root/name).read_bytes())==module.HASHES[name],"checkout/sealed parity "+name)
        server=subprocess.Popen([sys.executable,"-m","http.server","8098","--bind","127.0.0.1","--directory",str(root)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    with urlopen(LOCAL,timeout=2) as response:require(response.status==200,"sealed local readiness")
                    break
                except OSError:time.sleep(.1)
            else:raise RuntimeError("sealed server unavailable")
            with sync_playwright() as pw:
                b=pw.chromium.launch(headless=True,args=["--no-sandbox"])
                try:
                    report["chromium"]=b.version
                    for base in (LOCAL,PUBLIC):
                        for query in ("","?utm_source=chatgpt.com"):
                            folder=a.out/(("local" if base==LOCAL else "public")+("-utm" if query else "-ordinary"));folder.mkdir()
                            report["cases"].append(case_run(b,module,actions,base,query,folder,expect))
                            (a.out/"legacy-hha-observation.json").write_text(json.dumps(report,indent=2)+"\n")
                finally:b.close()
        finally:server.terminate();server.wait(timeout=15)
    passed=len(report["cases"])==4 and all(c["status"]=="PASS" for c in report["cases"])
    same=passed and len({c["supplemental"]["before"]["text_sha256"] for c in report["cases"]})==1
    report["status"]="PASS_DIAGNOSTIC_ONLY" if same else "FAIL_DIAGNOSTIC"
    (a.out/"legacy-hha-observation.json").write_text(json.dumps(report,indent=2)+"\n")
    require(same,"targeted source/table diagnostic incomplete")

if __name__=="__main__":
    main()
