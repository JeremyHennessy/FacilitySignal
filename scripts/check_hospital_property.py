"""Verify only the admitted hospital component on the standard public routes."""
from argparse import ArgumentParser
from collections import Counter
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright, expect
from build_combined import require
from scripts import hospital_property_admission as release
from scripts import check_snf_public_runtime as runtime
from scripts.check_nursing_review import read

METRICS="maintenance plant laundry housekeeping dietary salaries other land improvements buildings leasehold fixed movable minor fixed_assets assets".split()


def fixtures(payload):
    rows=release.validate(payload)
    keyed={x[0][0]:x for x in rows}
    counts=Counter((x[0][2],x[0][1]) for x in rows)
    pair=[]
    for r in rows:
        ident,amounts,_=r
        if (counts[ident[2],ident[1]]==1 and ident[-2:]==["2024-01-01","2024-12-31"] and
                amounts[0] is not None and Decimal(amounts[0])>0 and amounts[11] is not None):
            pair.append(r)
            if len(pair)==2:
                break
    require(len(pair)==2 and len(keyed)==3561,"exact fiscal comparison")
    return keyed,pair


def value(n):
    return "" if n is None else str(int(Decimal(n)))


def compare(rows,population,metrics):
    want={(k,m) for k in population for m in metrics}
    require(len(rows)==len(want),"financial CSV length")
    for row in rows:
        k,m=row["report_key"],row["metric"]
        require((k,m) in want,"duplicate or unexpected measure")
        want.remove((k,m))
        ident,values,_=population[k]
        i=METRICS.index(m)
        v=value(values[i])
        status="not_reported" if not v else "reported_negative" if int(v)<0 else "reported_positive" if int(v)>0 else "reported_zero"
        require([row[key] for key in release.hp.KEYS]==ident and row["value_usd"]==v and row["status"]==status
                and row["projection_sha256"]==release.FILE["sha256"] and
                row["source_sha256"]==(release.hp.h.SOURCE if i<5 else release.hp.PUF),
                "financial identity, amount, missingness or provenance")
    require(not want,"omitted measures")


def check(browser,base,width,out,keyed,pair,query):
    root=base+"product/"+query
    ctx=browser.new_context(viewport={"width":width,"height":960},accept_downloads=True,service_workers="block")
    page=ctx.new_page()
    page.set_default_timeout(60000)
    errors=[]
    page.on("pageerror",lambda e:errors.append("script error"))
    page.on("request",lambda r:errors.append("held path") if any(k in r.url for k in
            ("/hcris-financial/","private-accounting","blob.core.windows.net")) else None)

    def get(role,name):
        return page.get_by_role(role,name=name,exact=True)

    def ready(view):
        page.locator("#content[data-ready="+view+"]").wait_for()
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"horizontal overflow")

    def visit(view,**params):
        page.goto(root+"#"+view+"?"+urlencode(params),wait_until="domcontentloaded")
        ready(view)

    def shot(label,loc):
        loc.first.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        page.screenshot(path=out/f"{width}-hospital-fiscal-{label}.png",animations="disabled")

    try:
        (k,c,s,start,end),amounts,_=pair[0]
        identity=dict(source="hospital",ccn=c,state=s)
        visit("historical-reports",**identity,finance="maintenance")
        matches=get("region","Hospital expense matches")
        expect(matches).to_contain_text("$"+format(int(Decimal(amounts[0])),","))
        require(page.evaluate("""async ([path,pin])=>{
          const r=await fetch(new URL("../"+path+"?v="+pin.slice(0,16),location.href));
          const a=await crypto.subtle.digest("SHA-256",await r.arrayBuffer());
          return r.ok&&Array.from(new Uint8Array(a),v=>v.toString(16).padStart(2,"0")).join("")===pin
        }""",[release.PATH,release.FILE["sha256"]]),"actual hospital asset")
        page.reload()
        ready("historical-reports")
        expect(matches).to_contain_text(k)
        compare(runtime.download(page,"Export all matching costs CSV"),{k:keyed[k]},["maintenance"])
        if query:
            return
        shot("filters",page.locator("select[name=finance]"))
        shot("result",matches)
        back=page.url
        matches.get_by_role("link",name=k,exact=True).click()
        ready("historical-report")
        detail=get("region","Hospital costs and property balances")
        expect(detail.locator("tbody tr")).to_have_count(16)
        compare(runtime.download(page,"Export hospital costs and balances CSV"),{k:keyed[k]},METRICS)
        shot("exact",detail.locator("tbody tr").first)
        exact_report=page.url
        for duplicate in (f"report={k}",f"r%65port={k}",f"state={s}","return=x&return=y"):
            page.goto(exact_report+"&"+duplicate,wait_until="domcontentloaded")
            ready("error")
            expect(page.get_by_text("Invalid or ambiguous exact historical report link. No different report was substituted.",exact=True)).to_be_visible()
            require(get("button","Export exact report").count()==0 and
                    get("button","Export hospital costs and balances CSV").count()==0,"ambiguous report exposed an export")
            if duplicate==f"report={k}":
                shot("ambiguous",page.locator("#content"))
            page.go_back()
            ready("historical-report")
            require(page.url==exact_report,"lost exact report after refusal")
            expect(get("heading",f"Historical cost report {k}")).to_be_visible()
        get("link","Back to historical research").click()
        ready("historical-reports")
        require(page.url==back,"lost exact search context")
        visit("facility",**identity)
        get("button","Show hospital costs and property balances").click()
        expect(detail.locator("tbody tr")).to_have_count(16)
        compare(runtime.download(page,"Export hospital costs and balances CSV"),{k:keyed[k]},METRICS)
        shot("dossier",detail.locator("tbody tr").nth(11))
        for ident,_,_ in pair:
            if ident[0]!=k:
                visit("facility",source="hospital",state=ident[2],ccn=ident[1])
            get("button","Save to portfolio").click()
            expect(page.get_by_text("Record saved.",exact=True)).to_be_visible()
        records="|".join("hospital:"+x[0][2]+":"+x[0][1] for x in pair)
        visit("compare",records=records,hospital_period=start+"/"+end)
        compare(runtime.download(page,"Export hospital costs and balances CSV"),{x[0][0]:x for x in pair},METRICS)
        shot("compare",detail.locator("tbody tr").first)
        if width in (390,1440):
            visit("hospital-brief",**identity)
            rows=runtime.download(page,"Download hospital evidence brief CSV")
            brief=[x for x in rows if x["evidence_section"]=="Historical hospital costs and balances (USD)"]
            require(len(brief)==16 and [x["value"] for x in brief]==list(map(value,amounts)) and
                    all(x["unit"]=="USD" and x["source_reference"]==k for x in brief),"individual brief")
            shot("brief",get("heading","Historical hospital costs and balances (USD)"))
        if width==1440:
            visit("historical-reports",source="hospital",finance="maintenance")
            compare(runtime.download(page,"Export all matching costs CSV"),keyed,["maintenance"])
            for mode in ("negative","missing"):
                page.locator("select[name=amount_state]").select_option(mode)
                target={key:x for key,x in keyed.items() if
                        (x[1][0] is None if mode=="missing" else x[1][0] is not None and Decimal(x[1][0])<0)}
                get("button","Find reports").click()
                expect(get("heading",f"{len(target):,} matching cost reports")).to_be_visible()
                compare(runtime.download(page,"Export all matching costs CSV"),target,["maintenance"])
            page.locator("select[name=amount_state]").select_option("reported")
            page.locator("select[name=finance]").select_option("fixed")
            page.locator("input[name=at_least]").fill("1")
            target={key:x for key,x in keyed.items() if x[1][11] is not None and Decimal(x[1][11])>=1}
            get("button","Find reports").click()
            expect(get("heading",f"{len(target):,} matching cost reports")).to_be_visible()
            compare(runtime.download(page,"Export all matching costs CSV"),target,["fixed"])
    finally:
        ctx.close()
        require(not errors,"browser error or private request")


def main():
    parser=ArgumentParser()
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--runtime",type=Path)
    mode.add_argument("--live",action="store_true")
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    require(not args.runtime or not args.out.resolve().is_relative_to(args.runtime.resolve()),"separate evidence")
    args.out.mkdir(parents=True,exist_ok=False)
    with runtime.site(args.runtime) as base:
        raw=read(base,release.PATH,release.FILE["sha256"],release.FILE["bytes"])
        keyed,pair=fixtures(raw)
        with sync_playwright() as engine,engine.chromium.launch(headless=True) as browser:
            for width in runtime.WIDTHS:
                for query in ("","?utm_source=chatgpt.com"):
                    check(browser,base,width,args.out,keyed,pair,query)
            if not args.live:
                page=browser.new_page()
                page.route("**/cms-hospital-fy2024/property-periods.json*",lambda r:r.fulfill(status=200,body="{}"))
                page.goto(base+"product/#historical-reports?source=hospital&finance=maintenance")
                expect(page.get_by_role("heading",name="Hospital accounting unavailable")).to_be_visible(timeout=30000)
                require(not page.locator("#hospital-expense-results").count(),"failed delivery produced results")
                page.close()
    doc=dict(status="PASS",mode="live" if args.live else "prepared",widths=runtime.WIDTHS,
             ordinary_utm_warm=True,corruption_tested=not args.live,source=release.LINEAGE,
             exact_comparison=True,all_maintenance_reports=3561,negative=8,missing=2200,
             asset_threshold=True,individual_brief=True)
    (args.out/"accounting.json").write_text(json.dumps(doc,sort_keys=True))

if __name__=="__main__":
    main()
