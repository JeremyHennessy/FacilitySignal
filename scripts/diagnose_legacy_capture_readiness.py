"""Read-only ordinary/UTM evidence: initial vs terminal legacy capture, not release acceptance."""
import hashlib
import json
import os
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://jeremyhennessy.github.io/FacilitySignal/"
OUT = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "legacy-capture-readiness"
ASSETS = ("index.html", "web/pages.js", "web/pages.css")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))

def detail(source, row, section=None):
    params = {"source": source, "id": row["ccn"], "state": row["state"]}
    if section:
        params["section"] = section
    return "detail?" + urlencode(params)

def fixtures():
    hha = load("web/hha-service-evidence.json")["records"]
    h = next(r for r in load("web/public-directory/home-health.json")["records"]
             if hha[r["state"] + ":" + r["ccn"]]["Nursing Care"] == "dash_marker")
    obs = load("web/dialysis-service-evidence.json")["records"]
    d = next(r for r in load("web/public-directory/dialysis.json")["records"] if r["ccn"] in obs)
    n = load("web/public-directory/nursing.json")["records"][0]
    return (
        ("hha-profile", detail("home-health", h, "services"),
         ".hha-profile[data-evidence=qualified]", "[data-hha-national-zip]", "data-hha-national-zip", ("qualified", "unavailable")),
        ("dialysis-linked", detail("dialysis", d, "services"),
         ".dialysis-profile[data-evidence=corroborated]", ".dialysis-profile", "data-home-pd", ("ready", "unavailable")),
        ("saved-portfolio-populated", "saved-portfolio", ".portfolio-count", ".portfolio-results", None, ()),
    ), n

def snapshot(page, selector, state_selector, attr, filename):
    page.evaluate("window.scrollTo(0,0)")
    app = page.locator("#app")
    # DOM sampled immediately before screenshot; screenshot can itself allow mutation.
    def measure():
        return page.evaluate("""([selector,stateSelector,attr])=>{
          const app=document.querySelector('#app'), panel=document.querySelector(selector),
                state=document.querySelector(stateSelector);
          const rect=e=>{if(!e)return null;const r=e.getBoundingClientRect();
            return {x:r.x,y:r.y,width:r.width,height:r.height};};
          return {text:app?.innerText||'',panel_text:panel?.innerText||'',
            headings:[...app.querySelectorAll('h1,h2,h3')].map(e=>e.innerText),
            state:attr?state?.getAttribute(attr):Boolean(state),
            app_rect:rect(app),panel_rect:rect(panel),state_rect:rect(state),
            scroll_y:window.scrollY,document_height:document.documentElement.scrollHeight,
            document_width:document.documentElement.scrollWidth,
            portfolio_rows:app.querySelectorAll('.portfolio-results tbody tr').length,
            nursing_care:app.querySelector('.hha-profile [data-field="Nursing Care"] dd')?.innerText||null};
        }""", [selector,state_selector,attr])
    def minimize(m):
        for k in ("text","panel_text"):
            m[k+"_sha256"]=sha(m.pop(k).encode("utf-8"))
        return m
    before=minimize(measure())
    page.screenshot(path=str(OUT / filename), animations="disabled")
    after=minimize(measure())
    return {"before":before,"after":after,"screenshot":filename,
            "sha256":sha((OUT/filename).read_bytes())}

def inspect_assets(responses, expected):
    result={}
    for name, pin in expected.items():
        path=urlsplit(BASE).path + ("" if name=="index.html" else name)
        matches=[r for r in responses if urlsplit(r.url).netloc==urlsplit(BASE).netloc
                 and urlsplit(r.url).path==path]
        vals=[]
        for r in matches:
            try:
                digest=sha(r.body()) if r.status==200 else None
            except Exception:
                digest=None
            vals.append({"status":r.status,"sha256":digest,"exact":digest==pin})
        result[name]=vals
    return result

def main():
    OUT.mkdir(parents=True, exist_ok=True)
    specs,nursing=fixtures()
    expected={p:sha((ROOT/p).read_bytes()) for p in ASSETS}
    report={"scope":"read-only diagnostic, no deployment or release acceptance",
            "baseline_source_commit":"22df22c2d2be62ec14e380dee13993042e5f6d56",
            "candidate":os.environ.get("GITHUB_SHA"),"expected_assets":expected,"cases":[]}
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=["--no-sandbox"])
        for width in (1024,1440):
            for query,label in (("","ordinary"),("?utm_source=chatgpt.com","utm")):
                for name,route,selector,state_selector,attr,terminal in specs:
                    ctx=browser.new_context(viewport={"width":width,"height":900})
                    page=ctx.new_page()
                    responses=[]; errors=[]; failed=[]
                    page.on("response",lambda r:responses.append(r))
                    page.on("pageerror",lambda e:errors.append(type(e).__name__))
                    page.on("requestfailed",lambda r:failed.append({"path":urlsplit(r.url).path,"failure":r.failure}))
                    try:
                        if name=="saved-portfolio-populated":
                            page.goto(BASE+query+"#"+detail("nursing",nursing),wait_until="load",timeout=30000)
                            page.get_by_role("button",name="Save to research portfolio",exact=True).click(timeout=30000)
                        for visit in ("fresh","warm"):
                            responses.clear();errors.clear();failed.clear()
                            case={"width":width,"entry":label,"route":name,"visit":visit}
                            start=time.monotonic()
                            try:
                                if visit=="fresh":
                                    page.goto(BASE+query+"#"+route,wait_until="load",timeout=30000)
                                else:
                                    page.reload(wait_until="load",timeout=30000)
                                page.locator(selector).wait_for(timeout=30000)
                                stem=f"{width}-{label}-{name}-{visit}"
                                case["initial_ms"]=round((time.monotonic()-start)*1000)
                                case["initial"]=snapshot(page,selector,state_selector,attr,stem+"-initial.png")
                                try:
                                    if attr:
                                        page.wait_for_function(
                                            "([s,a,v])=>v.includes(document.querySelector(s)?.getAttribute(a))",
                                            arg=[state_selector,attr,list(terminal)],timeout=6500)
                                    else:
                                        page.locator(".portfolio-results tbody tr").first.wait_for(timeout=6500)
                                    case["terminal_reached"]=True
                                except BrowserTimeout:
                                    case["terminal_reached"]=False
                                case["terminal_ms"]=round((time.monotonic()-start)*1000)
                                case["terminal"]=snapshot(page,selector,state_selector,attr,stem+"-terminal.png")
                                case["assets"]=inspect_assets(responses,expected)
                                case["status"]="OBSERVED"
                            except Exception as e:
                                case["status"]="INCOMPLETE"
                                case["error_type"]=type(e).__name__
                            case["page_error_types"]=list(errors)
                            case["failed_requests"]=list(failed)
                            case["responses"]=[{"path":urlsplit(r.url).path,"status":r.status} for r in responses
                                if urlsplit(r.url).netloc==urlsplit(BASE).netloc]
                            report["cases"].append(case)
                            (OUT/"report.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
                    finally:
                        ctx.close()
        browser.close()
    assert len(report["cases"])==24
    print("LEGACY_CAPTURE_DIAGNOSTIC",json.dumps({"cases":len(report["cases"]),
          "observed":sum(c["status"]=="OBSERVED" for c in report["cases"]),
          "terminal_reached":sum(c.get("terminal_reached",False) for c in report["cases"])}))

if __name__=="__main__":
    main()
