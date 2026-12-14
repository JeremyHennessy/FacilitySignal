"""Prepared and public nursing cost reports, with an isolated synthetic PR exercise."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import re
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright, expect
from build_combined import require
from scripts import check_nursing_review as prior
from scripts import check_snf_public_runtime as finance
from scripts import snf_expense_admission as gate

cost=gate.source
IDS=("buildings","equipment","plant","laundry","housekeeping","salaries","other","trial_balance","total_costs","charges")


def synthetic(root):
    require(os.environ.get("GITHUB_EVENT_NAME")=="pull_request" and not os.environ.get("AZURE_STORAGE_KEY"),
            "PR test boundary")
    states=gate.policy()["states"]
    columns=[]
    for i,k in enumerate(cost.LABELS):
        s=states[k]
        columns.append([8 if i==7 else 4]*s.get("positive",0)+[-2]*s.get("negative",0)+
                       [None]*s.get("absent",0)+["held"]*s.get("subscripts",0))
    rows=[]
    for r,vals in zip(cost.s.authority(),zip(*columns,strict=True),strict=True):
        mask=sum(1<<i for i,v in enumerate(vals) if v=="held")
        rows.append([[r[k] for k in cost.s.KEYS],[None if v=="held" else v for v in vals],mask])
    raw=cost.s.encode(dict(cost.header(),records=rows))
    pin=sha256(raw).hexdigest()
    require(pin!=gate.DIGEST and len(raw)<gate.FILE["bytes"],"temporary data")
    target=root/gate.PATH
    target.parent.mkdir(parents=True)
    target.write_bytes(raw)
    for f in (gate.ROOT/"web").iterdir():
        (root/"web"/f.name).symlink_to(f,target_is_directory=f.is_dir())
    shutil.copytree(gate.ROOT/"product",root/"product")
    js=root/"product/product.js"
    body=js.read_text()
    require(body.count(gate.DIGEST)==1,"single statement pin")
    js.write_text(body.replace(gate.DIGEST,pin))
    return rows,pin


def verify_csv(rows,expected,pin):
    require(len(rows)==len(expected) and {x["report_key"] for x in rows}==set(expected),"report mismatch")
    for row in rows:
        identity,values,mask=expected[row["report_key"]]
        require([row[k] for k in cost.s.KEYS]==identity and row["statement_sha256"]==pin,"statement keys")
        for i,(key,v) in enumerate(zip(IDS,values,strict=True)):
            state=("split" if mask&(1<<i) else "missing" if v is None else
                   "zero" if v==0 else "negative" if v<0 else "positive")
            require(row[key]==("" if v is None else str(v)) and row[key+"_state"]==state and
                    row[key+"_coordinate"]=="/".join(cost.header()["coordinates"][i]),"statement data")


def examine(browser,base,width,utm,data,pin,out):
    ctx=browser.new_context(viewport={"width":width,"height":960},service_workers="block",accept_downloads=True)
    page=ctx.new_page()
    page.set_default_timeout(45000)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def get(role,name):
        return page.get_by_role(role,name=name,exact=True)
    def ready(view):
        page.locator("main[data-ready="+view+"]").wait_for()
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"nursing statement overflow")
    def visit(view,**kw):
        page.goto("about:blank")
        page.goto(base+"product/"+utm+"#"+view+"?"+urlencode(dict(source="nursing",**kw)),
                  wait_until="domcontentloaded")
        ready(view)
    def shot(name,loc):
        if out and not utm:
            loc.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
            page.screenshot(path=out/f"{width}-costs-{name}.png",animations="disabled")
    try:
        matches=get("region","Nursing expense matches")
        details=get("region","Nursing report amounts")
        visit("historical-reports",snf_cost="plant",cost_state="split")
        expected={k:r for k,r in data.items() if r[2]&4}
        expect(matches.locator("tbody tr")).to_have_count(17)
        expect(matches.get_by_text("Withheld · split category",exact=True)).to_have_count(17)
        shot("split",matches)
        verify_csv(finance.download(page,"Export matching nursing statements CSV"),expected,pin)
        first=matches.locator("tbody tr").first.locator("td").nth(2).locator("a")
        key=first.inner_text()
        before=page.url
        first.click()
        ready("historical-report")
        expect(details.locator("tbody tr")).to_have_count(10)
        page.reload(wait_until="domcontentloaded")
        ready("historical-report")
        expect(details).to_contain_text("Withheld · split category")
        verify_csv(finance.download(page,"Export nursing cost statements CSV"),{key:data[key]},pin)
        shot("statement",details)
        if utm:
            return
        get("link","Back to historical research").click()
        ready("historical-reports")
        require(page.url==before,"filtered return")
        if width not in (390,1440):
            return
        visit("historical-reports",snf_cost="plant",cost_state="missing")
        expect(matches.locator("tbody tr")).to_have_count(8)
        visit("historical-reports",snf_cost="buildings",cost_state="negative",order="lowest")
        neg={k:r for k,r in data.items() if r[1][0] is not None and r[1][0]<0}
        expect(matches.locator("tbody tr")).to_have_count(7)
        verify_csv(finance.download(page,"Export matching nursing statements CSV"),neg,pin)
        visit("historical-reports",snf_cost="total_costs",cost_state="missing")
        expect(get("heading","0 matching nursing cost reports")).to_be_visible()
        require(not get("button","Export matching nursing statements CSV").count(),"empty export")
        visit("historical-reports",snf_cost="plant",period="2024-01-01/2024-12-31")
        rows=matches.locator("tbody tr")
        selected=[rows.nth(i).locator("td").nth(2).inner_text() for i in (0,1)]
        for i in (0,1):
            rows.nth(i).get_by_role("checkbox").check()
        get("button","Save and compare nursing reports").click()
        ready("compare")
        verify_csv(finance.download(page,"Export nursing cost statements CSV"),{k:data[k] for k in selected},pin)
        shot("comparison",details)
        # Reproduce the first exact two-provider period from the release browser.
        visit("historical-reports",snf_cost="plant",period="2023-10-16/2023-12-31")
        reports=["1388972","1389951"]
        for rid in reports:
            row=rows.filter(has=page.get_by_role("link",name=rid,exact=True))
            row.get_by_role("checkbox").check()
        get("button","Save and compare nursing reports").click()
        ready("compare")
        panel=page.locator(".panel").filter(has=page.get_by_role("heading",name="Same fiscal period",exact=False))
        table=panel.get_by_role("region",name="Nursing report amounts",exact=True)
        expect(table.locator("tbody tr")).to_have_count(10)
        cols=table.locator("thead th").all_text_contents()
        print("SNF_HEADER_REVIEW",width,"header_cells",len(cols),
              "computed_column_roles",table.get_by_role("columnheader").count(),
              "regex_matches",[table.get_by_role("columnheader").filter(has_text=re.compile(r" · "+re.escape(rid)+r" · ")).count() for rid in reports],
              "keys_and_dates",[c.rsplit(" · ",2)[-2:] for c in cols[2:]],flush=True)
        expected_columns=[[rid,"2023-10-16 to 2023-12-31"] for rid in reports]
        require(cols[:2]==["Reported measure","CMS coordinate"] and
                sorted([c.rsplit(" · ",2)[-2:] for c in cols[2:]])==expected_columns,"exact date and report columns")
        verify_csv(finance.download(page,"Export nursing cost statements CSV"),{k:data[k] for k in reports},pin)
        shot("comparison-period",details)
        identity=data[key][0]
        visit("facility",state=identity[2],ccn=identity[1])
        get("button","Show nursing costs and property expenses").click()
        expect(details).to_be_visible()
        verify_csv(finance.download(page,"Export nursing cost statements CSV"),
                   {k:r for k,r in data.items() if r[0][1:3]==identity[1:3]},pin)
        shot("dossier",details)
    finally:
        ctx.close()
        require(not errors,"nursing browser error")


def main():
    p=ArgumentParser()
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture",action="store_true")
    mode.add_argument("--runtime",type=Path)
    mode.add_argument("--live",action="store_true")
    p.add_argument("--out",type=Path)
    args=p.parse_args()
    with TemporaryDirectory() as d:
        if args.fixture:
            args.runtime=Path(d)
            rows,pin=synthetic(args.runtime)
        else:
            require(args.out and (not args.runtime or not args.out.resolve().is_relative_to(args.runtime.resolve())),
                    "separate browser evidence")
            args.out.mkdir(parents=True,exist_ok=False)
        with finance.site(args.runtime) as base:
            if not args.fixture:
                pin=gate.DIGEST
                raw=prior.read(base,gate.PATH,pin,gate.FILE["bytes"])
                gate.validate(raw)
                rows=json.loads(raw)["records"]
            by={row[0][0]:row for row in rows}
            with sync_playwright() as engine,engine.chromium.launch(headless=True) as browser:
                for width in (390,1440) if args.fixture else finance.WIDTHS:
                    for utm in ("","?utm_source=chatgpt.com"):
                        examine(browser,base,width,utm,by,pin,args.out)
                if not args.live:
                    page=browser.new_page()
                    page.route("**/cms-snf-expenses/statement.json*",lambda r:r.fulfill(status=200,body="{}"))
                    page.goto(base+"product/#historical-reports?source=nursing&snf_cost=plant")
                    expect(page.get_by_text("Nursing expenses are unavailable.",exact=False)).to_be_visible(timeout=30000)
                    require(not page.locator("#nursing-cost-results").count(),"unverified expense results")
                    page.close()
            if not args.fixture:
                report=dict(status="PASS",mode="live" if args.live else "prepared",widths=finance.WIDTHS,
                            ordinary_utm_warm=True,statement_sha256=pin,reported=128160,split=55,missing=5865,
                            corruption_tested=not args.live)
                (args.out/"statement-review.json").write_text(json.dumps(report,sort_keys=True))


if __name__=="__main__":
    main()
