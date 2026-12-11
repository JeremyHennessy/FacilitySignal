"""Bounded browser-assisted FS-022 public report search, no rows retained."""
import argparse
import hashlib
import json
import re
from urllib.parse import urlsplit
from scripts import probe_qcor_hospital_deficiency_result as report
from scripts.qualify_qcor_hospital_deficiency_contract import URL, require

ORIGIN="qcor.cms.gov"
SUBMIT_LABELS={"submit","submit report","run report","view report","display report","generate report","get report","show report","submit query","run query","view results"}

def allowed(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.netloc==ORIGIN and not p.username and not p.password

def choose_submit(labels):
    matches=[i for i,x in enumerate(labels) if " ".join(x.split()).casefold() in SUBMIT_LABELS]
    require(len(matches)==1,"one recognized public report submit control")
    return matches[0]

def choose_equivalent_submit(labels, controls):
    # The official page has two visible Run Report controls. Admit a duplicate
    # only when both are enabled unnamed inputs in the same form, no overrides,
    # and the same nonempty inline handler. No unknown-control fallback.
    if len(labels)==2 and all(" ".join(x.split()).casefold()=="run report" for x in labels):
        require(len(controls)==2 and controls[0]==controls[1],"duplicate report controls differ")
        control=controls[0]
        require(control["tag"]=="INPUT" and control["type"]=="submit" and not control["name"]
                and not control["disabled"] and not control["overrides"] and control["handler"]
                and control["same_form"],"duplicate report control behavior")
        return 0
    return choose_submit(labels)

def safe_control_label(label):
    value=" ".join(label.split())
    return value if re.fullmatch(r"[A-Za-z0-9 /&()_-]{1,60}",value) else None

def shape_stop(exc):
    if isinstance(exc,UnicodeDecodeError):return "non_utf8"
    if isinstance(exc,ValueError):
        return {"result byte bound":"result_byte_bound","table structure bound":"table_structure_bound",
                "report row bound":"report_row_bound"}.get(str(exc),"other_value_guard")
    return "unclassified_shape_error"

def probe(control_diagnostic=False):
    stage="browser_setup"
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
            try:
                context=browser.new_context(accept_downloads=False,service_workers="block")
                posts=[]
                def route(r):
                    req=r.request
                    if not allowed(req.url):
                        r.abort();return
                    if req.method not in ("GET","HEAD"):
                        if req.method!="POST" or posts:
                            r.abort();return
                        posts.append(req.url)
                    r.continue_()
                context.route("**/*",route)
                page=context.new_page()
                stage="report_form_load"
                initial=page.goto(URL,wait_until="domcontentloaded",timeout=45000)
                require(initial is not None and initial.status==200 and page.url==URL,"official form response")
                raw=initial.body()
                contract=report.qualify(raw)
                require(contract["method"]=="post" and contract["same_origin_action_path"]=="/Deficiency_Count_Hospitals","report contract")
                stage="explicit_report_selection"
                f=page.locator("form").filter(has=page.locator('select[name="year_type"]'))
                require(f.count()==1,"one report form")
                selector=f.locator('select[name="year_type"]')
                labels=selector.locator("option").all_text_contents()
                matches=[v for v in labels if " ".join(v.split()).casefold() in {"calendar","calendar year"}]
                require(len(matches)==1,"calendar choice")
                selector.select_option(label=matches[0])
                for name in ("begin_year","end_year"):
                    sel=f.locator('select[name="'+name+'"]')
                    require(sel.count()==1,"year control")
                    sel.select_option(label=report.YEAR)
                box=f.locator('input[type="checkbox"][name="uncorrected"]')
                require(box.count()==1,"uncorrected filter")
                box.check()
                require(box.is_checked(),"correction filter checked")
                stage="report_submit_control"
                submits=f.locator('input[type="submit"]:visible, button[type="submit"]:visible')
                labels=submits.evaluate_all("(els) => els.map(e=>e.tagName==='INPUT'?e.value:e.textContent||'')")
                if control_diagnostic:
                    meta=submits.evaluate_all("""els => els.map(e => ({
                        tag:e.tagName.toLowerCase(), type:e.type,
                        named:!!e.name, disabled:e.disabled,
                        form_overrides:['formaction','formmethod','formenctype','formtarget','formnovalidate'].filter(a=>e.hasAttribute(a)),
                        inline_handler:e.hasAttribute('onclick')
                    }))""")
                    require(len(meta)==len(labels)<=12 and not posts,"bounded controls, no prior submit")
                    for item,label in zip(meta,labels):
                        item["label"]=safe_control_label(label)
                    return {"status":"SUBMIT_CONTROL_DIAGNOSTIC","source_id":"FS-022","source_sha256":hashlib.sha256(raw).hexdigest(),
                            "controls":meta,"query_submissions":0,"retained_source_rows":0,"azure_writes":0,"public_promotion":False}
                descriptors=submits.evaluate_all("""els => els.map(e => ({
                    tag:e.tagName,type:e.type,name:e.name,disabled:e.disabled,
                    overrides:['formaction','formmethod','formenctype','formtarget','formnovalidate'].filter(a=>e.hasAttribute(a)),
                    handler:e.getAttribute('onclick'),same_form:e.form===els[0].form
                }))""")
                index=choose_equivalent_submit(labels,descriptors)
                require(not posts,"unexpected prior submission")
                stage="one_report_query"
                with context.expect_event("response",predicate=lambda x:x.request.method=="POST" and allowed(x.url),timeout=45000) as result:
                    submits.nth(index).click(timeout=10000,no_wait_after=True)
                response=result.value
                require(len(posts)==1,"one report request")
                require(response.status==200 and allowed(response.url) and "text/html" in response.headers.get("content-type",""),"official result response")
                size=response.headers.get("content-length")
                require(size is None or size.isdigit() and int(size)<=report.MAX_RESULT,"declared response bound")
                stage="result_body_read"
                raw_result=response.body()
                stage="result_shape"
                try:
                    out=report.result_contract(raw_result,hashlib.sha256(raw).hexdigest())
                except Exception as exc:
                    reason=shape_stop(exc)
                    metadata=report.table_shape_metadata(raw_result) if reason=="table_structure_bound" else None
                    if (metadata and metadata["unclosed_table_depth"]==2
                            and metadata["open_table_pending_cell_count"]==0):
                        stage="normalized_result_diagnostic"
                        # Browser HTML parser only, detached document; no script evaluation
                        # or user-provided markup insertion into the live application.
                        normalized=page.evaluate("(html) => new DOMParser().parseFromString(html, 'text/html').documentElement.outerHTML",raw_result.decode("utf-8",errors="strict")).encode()
                        try:
                            out=report.normalized_result_probe(raw_result,normalized,hashlib.sha256(raw).hexdigest())
                            out["transport"]="publisher_browser_form"
                            out["official_same_origin"]=True
                            return out
                        except ValueError as exc:
                            rejection={"normalized table structure":"normalized_table_structure","complete table cell parity":"complete_table_cell_parity","observed incomplete layout shape":"incomplete_layout_shape","result byte bound":"result_byte_bound"}.get(str(exc),"other_shape_guard")
                            return {"status":"BROWSER_QUERY_STOP","stage":stage,"shape_stop_reason":rejection,
                                    "closed_table_diagnostic":report.closed_table_header_diagnostic(raw_result,normalized),
                                    "table_shape_metadata":metadata,"query_submissions":len(posts),
                                    "retained_source_rows":0,"azure_writes":0,"public_promotion":False}
                    return {"status":"BROWSER_QUERY_STOP","stage":stage,"shape_stop_reason":reason,"table_shape_metadata":metadata,
                            "response_bytes":len(raw_result),"response_sha256":hashlib.sha256(raw_result).hexdigest(),
                            "query_submissions":len(posts),"retained_source_rows":0,"azure_writes":0,"public_promotion":False}
                out["transport"]="publisher_browser_form"
                out["official_same_origin"]=True
                out["status"]="RESULT_CONTRACT_PROBE"
                return out
            finally:browser.close()
    except Exception:
        return {"status":"BROWSER_QUERY_STOP","stage":stage,"retained_source_rows":0,"azure_writes":0,"public_promotion":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);m=p.add_mutually_exclusive_group(required=True);m.add_argument("--actual",action="store_true");m.add_argument("--control-diagnostic",action="store_true");args=p.parse_args()
    result=probe(control_diagnostic=args.control_diagnostic)
    print("FACILITYSIGNAL_FS022_BROWSER_RESULT",json.dumps(result,sort_keys=True),flush=True)
    if result["status"] not in {"RESULT_CONTRACT_PROBE","SUBMIT_CONTROL_DIAGNOSTIC","NORMALIZED_RESULT_SHAPE_PROBE"}:raise SystemExit(1)
