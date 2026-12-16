"""Release checks for financial detail projections and exact in-period QCOR evidence."""
from argparse import ArgumentParser
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
from random import Random
import shutil
from tempfile import TemporaryDirectory
from urllib.parse import urlencode

from playwright.sync_api import sync_playwright, expect
from scripts.fiscal_verification_read import read_fiscal
from scripts import check_hospital_property as original
from scripts import check_hospital_property_fixture as prior_fixture
from scripts import hospital_detail_admission as release
from scripts.check_nursing_review import read, address_view

runtime = original.runtime
hp = release.hp
require = release.require
METRICS = ["depreciation","total_costs","gross_revenue","net_revenue","operating_expense","net_income","contract_direct"]
METRICS += [f"{group}_{column}" for group in original.METRICS[:5] for column in ("salary","nonsalary","total")]
SURVEY_SOURCE = "0827c681005f3fe61b5e46f6448c3128456b5a7b25b0318738ab764d418c4eec"


def synthetic(root):
    """Only in a throwaway PR checkout. No provider amounts are read or emitted."""
    records, _ = release.detail.scope()
    states = release.base.policy()["proofs"][1]["counts"]["states"]
    rng = Random(937)
    (root/"web").mkdir()
    for file in (release.ROOT/"web").iterdir():
        (root/"web"/file.name).symlink_to(file, target_is_directory=file.is_dir())
    shutil.copytree(release.ROOT/"product", root/"product")
    js = root/"product/product.js"
    src = js.read_text()
    rows = []
    pins = []
    for entry in [release.base.FILE, *release.FILES]:
        if entry == release.base.FILE:
            raw = prior_fixture.fixture()
        else:
            fields = release.statement.NAMES
            columns = []
            for field in fields:
                c = states[field]
                values = [None]*c.get("absent",0)+[0]*c.get("zero",0)+[-31]*c.get("negative",0)
                values += [i+20 for i in range(c.get("positive",0))]
                rng.shuffle(values)
                columns.append(values)
            data = [[[r[k] for k in hp.KEYS], list(v)] for r, v in zip(records, zip(*columns,strict=True),strict=True)]
            raw = hp.encode(dict(release.statement.header(), records=data))

        digest = sha256(raw).hexdigest()
        target = root/entry["path"]
        require(not target.parent.is_symlink() and not target.exists() and src.count(entry["sha256"]) == 1
                and digest != entry["sha256"], "temporary fixture isolation")
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(raw)
        src = src.replace(entry["sha256"], digest).replace('"bytes":'+str(entry["bytes"])+',"checks":',
                                                        '"bytes":'+str(len(raw))+',"checks":')
        rows.append(hp.decode(raw)["records"])
        pins.append(digest)
    js.write_text(src)
    return rows, pins


def oracle(base):
    files = [release.base.FILE, *release.FILES]
    raw = [read_fiscal(read, base, x) for x in files]
    return ([release.base.validate(raw[0]), release.validate(raw[1],0)],
            [x["sha256"] for x in files])


def compare(rows, data, pins, measures):
    remaining = {(key, metric) for key in data for metric in measures}
    require(len(rows) == len(remaining), "fiscal export length")
    for row in rows:
        key, metric = row["report_key"], row["metric"]
        require((key,metric) in remaining, "duplicate or unexpected record")
        remaining.remove((key,metric))
        identity, amounts = data[key]
        i = METRICS.index(metric)
        v = amounts[i]
        status = "not_reported" if v is None else ("reported_negative" if Decimal(v)<0 else
                 "reported_positive" if Decimal(v)>0 else "reported_zero")
        require([row[k] for k in hp.KEYS] == identity and row["value_usd"] == original.value(v)
                and row["status"] == status and row["source_sha256"] == (hp.PUF if i < 7 else hp.h.SOURCE)
                and row["projection_sha256"] == pins[1], "financial detail parity")
    require(not remaining, "missing report")


def inspect(browser, base, width, out, data, pins, original_rows, query):
    ctx = browser.new_context(viewport={"width":width,"height":950},accept_downloads=True,service_workers="block")
    page = ctx.new_page()
    page.set_default_timeout(45000)
    errors = []
    page.on("pageerror", lambda e: errors.append("page error"))
    page.on("request", lambda r: errors.append("private path") if any(p in r.url for p in
            ("/hcris-financial/", "private-accounting", "blob.core.windows.net")) else None)
    def ready(view):
        page.locator("#content[data-ready="+view+"]").wait_for()
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), "horizontal overflow")
    def visit(view, **params):
        page.goto(base+"product/"+query+"#"+view+"?"+urlencode(params), wait_until="domcontentloaded")
        ready(view)
    def get(role,label):
        return page.get_by_role(role,name=label,exact=True)
    def shot(label,loc):
        if out:
            loc.first.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
            page.screenshot(path=out/f"{width}-hospital-{label}.png",animations="disabled")
    def download(label):
        return runtime.download(page,label)
    key = "792103"
    identity = dict(source="hospital",state="NC",ccn="340042")
    try:
        visit("historical-reports", **identity, finance="net_income")
        expect(get("region","Hospital expense matches")).to_contain_text(key)
        page.reload()
        ready("historical-reports")
        expected = {k:v for k,v in data.items() if v[0][1:3] == ["340042","NC"]}
        compare(download("Export matching financial measure CSV"),expected,pins,["net_income"])
        require(page.evaluate("""async ([path,pin])=>{
          const r=await fetch(new URL("../"+path+"?v="+pin.slice(0,16),location.href));
          const a=await crypto.subtle.digest("SHA-256",await r.arrayBuffer());
          return r.ok&&Array.from(new Uint8Array(a),v=>v.toString(16).padStart(2,"0")).join("")===pin
        }""",[release.FILES[0]["path"],pins[1]]), "browser financial projection digest")
        if query:
            return
        before = page.url
        get("link",key).click()
        ready("historical-report")
        for i, title in enumerate(["Hospital income and costs (USD)","Service costs before adjustments (USD)"]):
            table = get("region",title)
            expect(table.locator("tbody tr")).to_have_count([7,15][i])
            shot(["income","costs"][i],table.locator("tbody tr"))
        all_rows = download("Export all 38 financial measures CSV")
        original.compare(all_rows[:16],{key:original_rows[key]},original.METRICS)
        compare(all_rows[16:],{key:data[key]},pins,METRICS)
        survey = get("region","Survey observations in this report period")
        try:
            expect(page.locator("#hospital-fiscal-survey-evidence[data-ready]:not([data-ready=loading])")).to_be_visible(timeout=45000)
            expect(survey.locator("tbody tr")).to_have_count(5)
        except AssertionError:
            section=page.locator("#hospital-fiscal-survey-evidence")
            print("FISCAL_SURVEY_READINESS_FAILURE",json.dumps(dict(width=width,report=key,
                  state=section.get_attribute("data-ready",timeout=1000) if section.count() else "missing")),flush=True)
            if out:
                try:
                    page.screenshot(path=out/f"{width}-hospital-fiscal-survey-readiness-failure.png",animations="disabled",timeout=5000)
                except Exception:
                    print("FISCAL_SURVEY_SCREENSHOT_UNAVAILABLE",flush=True)
            raise
        shot("period-qcor",survey)
        rows = download("Export survey rows for this period CSV")
        require([r["Source row"] for r in rows] == list(map(str,range(180295,180300))) and
                all(r["report_key"] == key and r["survey_source_sha256"] == SURVEY_SOURCE and
                    r["period_begin"] <= r["Survey date"] <= r["period_end"] and
                    r["ccn"] == identity["ccn"] and r["state"] == identity["state"] for r in rows),
                "survey period linkage")
        get("link","Back to historical research").click()
        ready("historical-reports")
        require(page.url == before, "financial search return")
        get("link",key).click()
        ready("historical-report")
        get("link","Open row 180295").click()
        ready("hospital-finding")
        get("link","Back to cost report "+key).click()
        ready("historical-report")
        expect(survey.locator("tbody tr")).to_have_count(5)
        get("link","Back to historical research").click()
        ready("historical-reports")
        require(page.url == before, "lost originating financial search after QCOR review")
        if width in (390,1440):
            visit("facility",**identity)
            get("button","Show hospital costs and property balances").click()
            compare(download("Export service costs CSV"),expected,pins,METRICS[7:])
            visit("hospital-brief",**identity)
            rows = download("Download hospital evidence brief CSV")
            for k, (_,values) in expected.items():
                part = [r for r in rows if r["source_reference"] == k and r["evidence_section"] in
                        ("Hospital income and costs (USD)","Service costs before adjustments (USD)")]
                require(len(part) == 22 and [r["value"] for r in part] == list(map(original.value,values)),
                        "brief amounts and periods")
        if width in (390,1440):
            dates="2024-01-01/2024-12-31"
            visit("historical-reports",source="hospital",finance="net_income",period=dates)
            matches=get("region","Hospital expense matches")
            boxes=matches.get_by_role("checkbox")
            keys=matches.get_by_role("link").all_text_contents()
            selected=[k for k in keys if k in data][:2]
            require(len(selected)==2 and all("/".join(data[k][0][3:]) == dates for k in selected), "matched fiscal dates")
            go=get("button","Save and compare reports")
            boxes.nth(0).check()
            expect(go).to_be_disabled()
            boxes.nth(1).check()
            expect(go).to_be_enabled()
            scope={k:data[k] for k in selected}
            rows=download("Export selected reports CSV")
            compare([r for r in rows if r["metric"] in METRICS],scope,pins,METRICS)
            original.compare([r for r in rows if r["metric"] in original.METRICS],
                             {k:original_rows[k] for k in selected},original.METRICS)
            go.click()
            ready("compare")
            rows = download("Export all 38 financial measures CSV")
            compare([r for r in rows if r["metric"] in METRICS],scope,pins,METRICS)
            shot("compare-income",get("region","Hospital income and costs (USD)").locator("tbody tr"))
        if width == 1440:
            for metric, mode in [("net_income","all"),("net_income","negative"),("net_income","missing"),
                                 ("contract_direct","all"),("plant_total","all"),("depreciation","all")]:
                visit("historical-reports",source="hospital",finance=metric,amount_state=mode,order="lowest")
                i = METRICS.index(metric)
                hits = {k:v for k,v in data.items() if mode == "all" or
                        (v[1][i] is None if mode == "missing" else v[1][i] is not None and Decimal(v[1][i])<0)}
                rows = download("Export matching financial measure CSV")
                compare(rows,hits,pins,[metric])
                numbers = [int(r["value_usd"]) if r["value_usd"] else None for r in rows]
                require(numbers == sorted(numbers,key=lambda x:(x is None,x)), "signed export order")
    finally:
        ctx.close()
        require(not errors, "browser error or private request")


def verify_qcor_retry(browser, base, width):
    report=base+"product/#historical-report?source=hospital&state=NC&ccn=340042&report=792103"
    exact_shard="**/cms-qcor-hospital/shards/NC-5.json?v=*"
    for mode in ("recover","503","404","changed"):
        ctx=browser.new_context(viewport={"width":width,"height":950})
        page=ctx.new_page()
        requests=[]
        def source(route):
            requests.append(route.request.url)
            if mode=="recover" and len(requests)==2:
                route.continue_()
            elif mode=="changed":
                route.fulfill(status=200,content_type="application/json",body="{}")
            else:
                route.fulfill(status=404 if mode=="404" else 503,body="Unavailable")
        page.route(exact_shard,source)
        try:
            page.goto(report)
            section=page.locator("#hospital-fiscal-survey-evidence")
            export=section.get_by_role("button",name="Export survey rows for this period CSV",exact=True)
            retry=section.get_by_role("button",name="Retry fiscal-period survey evidence",exact=True)
            expect(section).to_have_attribute("data-ready","unavailable",timeout=45000)
            expect(export).to_have_count(0)
            require(len(requests)==1,"no background retry")
            if mode in ("recover","503"):
                retry.press("Enter")
                expect(section).to_have_attribute("data-ready","true" if mode=="recover" else "unavailable",timeout=45000)
                expect(retry).to_have_count(0)
                require(len(requests)==2 and requests[0]==requests[1], "one pinned retry only")
                expect(section.get_by_role("heading")).to_be_focused()
                if mode=="recover":
                    expect(section.locator("tbody tr")).to_have_count(5)
                    rows=runtime.download(page,"Export survey rows for this period CSV")
                    require([r["Source row"] for r in rows]==list(map(str,range(180295,180300))) and
                            all(r["report_key"]=="792103" and r["survey_source_sha256"]==SURVEY_SOURCE
                                and r["ccn"]=="340042" and r["state"]=="NC" for r in rows), "exact retry export")
                else:
                    expect(export).to_have_count(0)
            else:
                expect(retry).to_have_count(0)
                require(len(requests)==1,"no retry on 404 or digest mismatch")
            require(page.url==report,"retry changed the report route")
        finally:
            ctx.close()


def run(root, out, fixture):
    with runtime.site(root) as base:
        (originals, statements), pins = fixture or oracle(base)
        data = {}
        for a,b in zip(originals,statements,strict=True):
            require(a[0] == b[0], "fiscal identity")
            data[a[0][0]] = (a[0], b[1][15:]+b[1][:15])
        require(len(data) == 3561, "all fiscal reports")
        with sync_playwright() as engine, engine.chromium.launch(headless=True) as browser:
            for w in (390,1440) if fixture else runtime.WIDTHS:
                for query in ("","?utm_source=chatgpt.com"):
                    inspect(browser,base,w,out,data,pins,{r[0][0]:r for r in originals},query)
                    if fixture and not query:
                        address_view(browser,w,base,None,query)
                        verify_qcor_retry(browser,base,w)
            if root:
                page = browser.new_page()
                page.route("**/cms-hospital-fiscal-detail/statement.json*",lambda r:r.fulfill(status=200,body="{}"))
                page.goto(base+"product/#historical-reports?source=hospital&finance=net_income")
                expect(page.get_by_role("heading",name="Hospital accounting unavailable")).to_be_visible(timeout=30000)
                require(not page.locator("#hospital-expense-results").count(), "corrupt data entered search")
                page.goto(base+"product/#historical-report?source=hospital&state=NC&ccn=340042&report=792103")
                expect(page.get_by_role("button",name="Export hospital costs and balances CSV",exact=True)).to_be_visible(timeout=30000)
                require(not page.get_by_role("button",name="Export all 38 financial measures CSV").count(),
                        "partial data offered as complete")
                page.close()
    if out:
        (out/"detail.json").write_text(json.dumps(dict(status="PASS",widths=runtime.WIDTHS,
            mode="prepared" if root else "live", ordinary_utm_warm=True, source=release.LINEAGE,
            survey_rows=5, signed_export=True, brief=True, corruption_checked=bool(root)),sort_keys=True))


if __name__ == "__main__":
    parser = ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--fixture",action="store_true")
    mode.add_argument("--runtime",type=Path)
    mode.add_argument("--live",action="store_true")
    parser.add_argument("--out",type=Path)
    args = parser.parse_args()
    if args.fixture:
        require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request" and not os.environ.get("AZURE_STORAGE_KEY")
                and not args.out, "PR-only offline check")
        with TemporaryDirectory() as folder:
            root = Path(folder)
            from unittest.mock import patch
            isolated = synthetic(root)
            # The existing 16-field validator also checks the exact CSV projection digest.
            with patch.dict(original.release.FILE,sha256=isolated[1][0]):
                run(root, None, isolated)
    else:
        require(args.out and (not args.runtime or not args.out.resolve().is_relative_to(args.runtime.resolve())),
                "separate evidence directory")
        args.out.mkdir(parents=True, exist_ok=False)
        run(args.runtime,args.out,None)
