"""Inspect literal October evidence in a real browser, including original-field downloads."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urlencode
import json
import os
import shutil

from playwright.sync_api import sync_playwright,expect
from build_combined import require
from scripts import check_snf_public_runtime as finance
from scripts import nursing_citation_admission as gate
from scripts import check_nursing_review as prior

p=gate.projection
HEALTH,FIRE=p.FAMILIES
SAMPLES=(("AL","015112",HEALTH,7),("AR","045317",HEALTH,3),("NJ","315263",FIRE,13))
PERIOD=("TX","455952","1400533")


def base_rows(state,ccn):
    bucket=state+"-"+str(sum(map(ord,ccn))%8)
    path=p.fields.BASE
    info=json.loads((path/"manifest.json").read_bytes())["shards"][bucket]
    return p.fields.pinned_json(path/"shards"/(bucket+".json"),info)["records"][ccn]


def synthetic(root):
    require(os.environ.get("GITHUB_EVENT_NAME")=="pull_request" and not os.environ.get("AZURE_STORAGE_KEY"),
            "isolated pull request")
    target=root/gate.PATH
    target.parent.mkdir(parents=True)
    for item in (gate.ROOT/"web").iterdir():
        (root/"web"/item.name).symlink_to(item,target_is_directory=item.is_dir())
    shutil.copytree(gate.ROOT/"product",root/"product")
    records={}
    for state,ccn,family,position in SAMPLES:
        src=base_rows(state,ccn)
        pair=[[(i+1)*256+5 for i in range(len(src[s]))] for s in p.FAMILIES]
        pair[p.FAMILIES.index(family)][position-1]=256*position+{"AL":45,"AR":134,"NJ":74}[state]
        records[ccn]=pair
    data=p.body(records)
    target.write_bytes(data)
    js=root/"product/product.js"
    text=js.read_text()
    require(text.count(gate.DIGEST)==1 and sha256(data).hexdigest()!=gate.DIGEST,"isolated fixture")
    js.write_text(text.replace(gate.DIGEST,sha256(data).hexdigest()))
    return records


def oracle(providers,records,state,ccn,family,position):
    code=records[ccn][p.FAMILIES.index(family)][position-1]
    values,note=p.expand(code,family)
    extra=p.fields.omitted_fields(providers[ccn],{values[0]} if note else set(),family,values)
    cells=p.source.literal_fields(family,providers[ccn],base_rows(state,ccn)[family][position-1],extra)
    return values[0],dict(zip(p.source.COLUMNS[family],cells,strict=True))


def view(browser,width,base,out,providers,records,utm,fixture):
    ctx=browser.new_context(viewport={"width":width,"height":980},accept_downloads=True,service_workers="block")
    page=ctx.new_page()
    page.set_default_timeout(45000)
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    url=base+"product/"+("?utm_source=chatgpt.com" if utm else "")
    box=page.locator("#original-citation-review")
    def ready(view):
        page.locator("main[data-ready="+view+"]").wait_for()
        if not box.evaluate("el=>el.open"):
            box.locator("summary").click()
        box.locator('[data-ready="true"]').wait_for()
        if fixture:
            proof=Path(os.environ["RUNNER_TEMP"])/"citation-fixture"
            proof.mkdir(exist_ok=True)
            box.evaluate("el=>el.scrollIntoView({block:'start',behavior:'instant'})")
            page.screenshot(path=proof/f"{width}-{view}.png",animations="disabled")
            if not page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"):
                print("Synthetic width evidence",page.evaluate("""()=>[innerWidth,document.documentElement.scrollWidth,
                  ...[...document.querySelectorAll('main,main>*,#original-citation-review *')]
                    .filter(x=>x.getBoundingClientRect().right>innerWidth||x.scrollWidth>x.clientWidth+1)
                    .slice(0,20).map(x=>[x.tagName,x.id,x.className,x.clientWidth,x.scrollWidth,Math.round(x.getBoundingClientRect().right)])]"""))
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"citation review overflow")

    def capture(name):
        if not utm and not fixture:
            box.evaluate("el=>el.scrollIntoView({block:'start',behavior:'instant'})")
            page.screenshot(path=out/f"{width}-original-{name}.png",animations="disabled")

    def finding(state,ccn,family,position):
        return url+"#nursing-finding?"+urlencode(dict(state=state,ccn=ccn,family=family,position=position,
                                                     edition="2026-10-28",pack=p.fields.BASE_PIN))

    try:
        for state,ccn,family,position in SAMPLES[:1] if utm else SAMPLES:
            page.goto("about:blank")
            target=finding(state,ccn,family,position)
            page.goto(target,wait_until="domcontentloaded")
            ready("nursing-finding")
            if state=="AL":
                page.reload(wait_until="domcontentloaded")
                ready("nursing-finding")
            ordinal,expected=oracle(providers,records,state,ccn,family,position)
            actual=box.locator("tbody tr").evaluate_all("rows=>rows.map(r=>Array.from(r.cells,c=>c.textContent))")
            require(actual==[[k,v or "Not reported"] for k,v in expected.items()],"24 displayed fields")
            label="health" if family==HEALTH else "fire and emergency"
            rows=finance.download(page,"Export original "+label+" fields CSV")
            require(len(rows)==1 and len(rows[0])==33 and all(rows[0][k]==v for k,v in expected.items())
                    and rows[0]["CMS data row"]==str(ordinal) and rows[0]["Retained position"]==str(position)
                    and rows[0]["Source SHA-256"]==p.fields.MEMBERS[family][1],"literal export")
            capture(state)
        if utm:
            require(not errors,"warm original citation errors")
            return
        page.goto(url+"#facility?source=nursing&state=AL&ccn=015112",wait_until="domcontentloaded")
        ready("facility")
        def apply(kind,cycle):
            box.locator("[name=inspection_flag]").select_option(kind)
            box.locator("[name=inspection_cycle]").select_option(cycle)
            box.get_by_role("button",name="Apply inspection filters",exact=True).click()
        apply("both","1")
        expected={str(i+1) for i,v in enumerate(records["015112"][0]) if v&15==13}
        data=finance.download(page,"Export original health fields CSV")
        require({r["Retained position"] for r in data}==expected and len(data)==len(expected) and "7" in expected,
                "overlapping indicators counted once")
        capture("overlap")
        apply("review","1")
        selected=box.locator("#nursing-original-results a").all()
        require(any("position=7&" in a.get_attribute("href") for a in selected),"exact reviewed row")
        empty=next((i,c) for i in (4,3,2) for c in (3,2,1) if not any(
            code&3==c and code&(4<<i) for family in records["015112"] for code in family))
        apply(str(empty[0]),str(empty[1]))
        expect(box.get_by_text("No matching citation rows",exact=False)).to_be_visible()
        require(not box.locator("table, button.secondary").count(),"empty export")
        if not fixture:
            page.goto(url+"#historical-report?source=nursing&state=TX&ccn=455952&report=1400533",
                      wait_until="domcontentloaded")
            ready("historical-report")
            require(box.locator("tbody tr").count()==5,"period scope")
            capture("period")
            rows=[]
            for label in ("health","fire and emergency"):
                rows.extend(finance.download(page,"Export original "+label+" fields CSV"))
            require(len(rows)==5 and all(r["Fiscal report"]==PERIOD[2] and r["CMS Certification Number (CCN)"]==PERIOD[1]
                    and r["Period start"]<=r["Survey Date"]<=r["Period end"] for r in rows),"period CSV")
            box.locator("tbody a").first.click()
            ready("nursing-finding")
            expect(page.get_by_role("link",name="Back to cost report 1400533",exact=True)).to_be_visible()
        require(not errors,"script errors")
    finally:
        ctx.close()


def corruption(browser,base):
    page=browser.new_page()
    try:
        page.route("**/cms-nursing-original/citations.json*",lambda route:route.fulfill(status=200,body="{}"))
        page.goto(base+"product/#nursing-finding?state=AL&ccn=015112&family=health_citations&position=7&edition=2026-10-28&pack="+p.fields.BASE_PIN)
        box=page.locator("#original-citation-review")
        box.locator("summary").click()
        expect(box.get_by_text("could not be verified",exact=False)).to_be_visible(timeout=20000)
        require(not box.locator("table,button").count(),"corrupt data must not export")
        expect(page.locator("#nursing-finding-record")).to_be_visible()
    finally:
        page.close()


def main():
    parser=ArgumentParser()
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--runtime",type=Path)
    group.add_argument("--live",action="store_true")
    group.add_argument("--fixture",action="store_true")
    parser.add_argument("--out",type=Path)
    args=parser.parse_args()
    with TemporaryDirectory() as folder:
        if args.fixture:
            args.runtime=Path(folder)
            records=synthetic(args.runtime)
        else:
            require(args.out and (not args.runtime or not args.out.resolve().is_relative_to(args.runtime.resolve())),
                    "separate evidence")
            args.out.mkdir(parents=True,exist_ok=False)
        providers={r["ccn"]:r for r in json.loads((gate.ROOT/"web/public-directory/nursing.json").read_bytes())["records"]}
        with finance.site(args.runtime) as base:
            if not args.fixture:
                data=prior.read(base,gate.PATH,gate.DIGEST,gate.FILE["bytes"])
                gate.validate(data)
                records=json.loads(data)["records"]
            with sync_playwright() as engine, engine.chromium.launch(headless=True) as browser:
                for width in (390,1440) if args.fixture else finance.WIDTHS:
                    for utm in (False,True):
                        view(browser,width,base,args.out,providers,records,utm,args.fixture)
                if not args.live:
                    corruption(browser,base)
        if not args.fixture:
            result=dict(status="PASS",mode="live" if args.live else "prepared",widths=finance.WIDTHS,
                        ordinary_utm_warm=True,rows=619069,displayed_fields=24,corruption_tested=not args.live,
                        file_sha256=gate.DIGEST,period_rows=5)
            (args.out/"original-review.json").write_text(json.dumps(result,sort_keys=True))


if __name__=="__main__":
    main()
