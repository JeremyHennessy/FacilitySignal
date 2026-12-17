"""Exact historical report matching and institutional role coverage on the approved host."""
from argparse import ArgumentParser
from hashlib import sha256
import json
import re
from pathlib import Path
from urllib.request import urlopen

from playwright.sync_api import sync_playwright,expect
from build_combined import require
from scripts import check_snf_public_runtime as finance
from scripts import nursing_role_admission as roles


def read(base,path,pin,size):
    with urlopen(base+path,timeout=40) as response:
        require(response.status == 200 and response.geturl() == base+path, "public response")
        raw = response.read(size+1)
    require(len(raw)==size and sha256(raw).hexdigest()==pin,"exact response bytes")
    return raw


def csv_check(data,record_by_key,kind="all"):
    subset = {"all":(20,22,14),"missing":(6,7,0),"reported":(14,15,14)}
    require(len(data)==len({r["report_key"] for r in data})==subset[kind][0],"one row per report")
    require(sum(int(r["matching_citation_rows"]) for r in data)==subset[kind][1],"all citation references")
    require(sum(bool(r["contract_labor_usd"]) for r in data)==subset[kind][2],"amount coverage")
    for r in data:
        x=record_by_key[r["report_key"]]
        require(all(r[k]==x[k] for k in ("state","ccn","period_begin","period_end")) and
                r["state"]=="AZ" and r["topic"]=="Automatic sprinklers" and
                r["financial_projection_sha256"]==finance.snf.delivery.SHA,"exact provider and financial source")
        v=x["contract_labor_usd"]
        require((r["contract_labor_usd"],r["amount_status"]) ==
                (("","not_reported") if v is None else (str(v),"reported_positive")),"exact amount or absent")
        days=r["survey_dates"].split(" | ")
        refs=r["citation_references"].split(" | ")
        require(len(set(refs))==len(refs)==int(r["matching_citation_rows"]) and
                all(x["period_begin"]<=day<=x["period_end"] for day in days) and
                all(ref.split()[2] in days and ref.split()[3] in ("K0351","K0352","K0353","K0354") for ref in refs),
                "in-period citations")


def inspect(browser,width,base,out,financial,org,query,restore):
    ctx=browser.new_context(viewport={"width":width,"height":950},accept_downloads=True,service_workers="block")
    page=ctx.new_page()
    page.set_default_timeout(45000)
    bad=[]
    page.on("pageerror",lambda _: bad.append("script"))
    page.on("request",lambda req:bad.append("private") if "/hcris-financial/" in req.url else None)
    def get(role,name):
        return page.get_by_role(role,name=name,exact=True)
    def ready(view):
        page.locator('main[data-ready="'+view+'"]').wait_for()
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"document width")
    def visit(view,params):
        page.goto(base+"product/"+query+"#"+view+"?"+params,wait_until="domcontentloaded")
        ready(view)
    def shot(label,loc):
        if query:
            return
        loc.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        page.screenshot(path=out/f"{width}-review-{label}.png",animations="disabled")
    try:
        visit("commercial","context=nursing-systems&state=AZ&topic=heating_and_ventilation&q=035070")
        get("link","Review cost reports for these findings").click()
        table=get("region","Reports with matching findings")
        expect(table).to_contain_text("876,112")
        ready("commercial")
        link=get("link","1421179")
        shot("period",table)
        page.reload()
        ready("commercial")
        expect(table).to_contain_text("876,112")
        if not query:
            prior=page.url
            link.click()
            ready("historical-report")
            scope=get("region","Infrastructure findings in this report period")
            expect(scope).to_contain_text("K0521")
            shot("topics",scope)
            get("link","Back to historical research").click()
            expect(table).to_contain_text("876,112")
            require(page.url==prior,"preserve report review")
            if width in (390,1440):
                visit("commercial","context=nursing-systems&state=AZ&topic=sprinkler&review=periods")
                for kind,n in [("all",20),("missing",6),("reported",14)]:
                    if kind!="all":
                        get("combobox","Contract personnel amount").select_option(kind)
                    expect(get("heading",str(n)+" selected reports")).to_be_visible()
                    csv_check(finance.download(page,"Export one row per report (CSV)"),financial,kind)
        if not restore:
            visit("commercial","context=nursing-roles&state=AZ&role=management")
            region=get("region","Providers by reported role")
            expect(get("heading","73 matching source records")).to_be_visible()
            region.locator("summary").first.click()
            expect(region).to_contain_text("Operational or managerial control")
            shot("roles",region.locator("tbody tr").first)
            page.reload()
            ready("commercial")
            expect(get("heading","73 matching source records")).to_be_visible()
            if not query:
                if width in (390,1440):
                    data=finance.download(page,"Export matching evidence")
                    require({(r["state"],r["ccn"]) for r in data}=={k for k,v in org.items() if k[0]=="AZ" and v[9]>0}
                            and len(data)==73,"complete role export")
                    for r in data:
                        require([int(r[label]) for label in roles.delivery.metadata()["roles"]]==org[r["state"],r["ccn"]]
                                and r["projection_sha256"]==roles.delivery.DIGEST,"role counts")
                    get("combobox","Reported role").select_option("unknown")
                    get("combobox","Reported jurisdiction").select_option("")
                    get("button","Find providers").click()
                    expect(get("heading","2,634 matching source records")).to_be_visible()
                    missing=finance.download(page,"Export matching evidence")
                    keys={(r["state"],r["ccn"]) for r in missing}
                    require(len(keys)==len(missing)==2634 and not keys.intersection(org) and
                            all(all(r[k]=="" for k in roles.delivery.metadata()["roles"]) for r in missing),
                            "unknown coverage cannot become zero")
                visit("facility","source=nursing&state=AZ&ccn=035070")
                get("button","Show reported organization roles").click()
                summary=get("region","Reported roles for this provider")
                expect(summary.locator("tbody tr")).to_have_count(sum(n>0 for n in org["AZ","035070"]))
                shot("provider",summary)
                require(len(finance.download(page,"Export organization role counts (CSV)"))==1,"provider export")
        visit("historical-report","source=nursing&state=TX&ccn=455952&report=1400533")
        citations=get("region","Nursing citations in this report period")
        expect(citations.locator("tbody tr")).to_have_count(5)
        shot("citations",citations)
        page.reload()
        ready("historical-report")
        expect(citations.locator("tbody tr")).to_have_count(5)
        posted=finance.download(page,"Export citations for this period CSV")
        require(len(posted)==5 and {(a["tag"],a["scope_severity"]) for a in posted}==
                {("K0372","E"),("K0521","C"),("F0645","D"),("F0658","D"),("F0755","D")}
                and all(a["ccn"]=="455952" and a["state"]=="TX" and a["survey_date"]=="2024-03-13"
                        and a["report_key"]=="1400533" and a["period_begin"]=="2024-01-01"
                        and a["period_end"]=="2024-05-31" and a["dataset_id"]==
                        ("ifjz-ge4w" if a["tag"].startswith("K") else "r5ix-sfxw") for a in posted),
                "nursing period CSV scope")
        if not query:
            for prefix in ("K0521","F0645"):
                position=next(a["retained_pack_position"] for a in posted if a["tag"]==prefix)
                get("link","Open "+prefix+" · "+position).click()
                ready("nursing-finding")
                expect(get("heading","Deficiency tag "+prefix)).to_be_visible()
                get("link","Back to cost report 1400533").click()
                ready("historical-report")
                expect(citations.locator("tbody tr")).to_have_count(5)
        require(not bad,"browser error or private path")
    finally:
        ctx.close()


def unavailable(browser,base,financial,restore):
    for path,params,message in [
        (finance.snf.PATH,"context=nursing-systems&state=AZ&topic=sprinkler&review=periods","Report dates or amounts could not be verified."),
        (roles.PATH,"context=nursing-roles&role=management","The organization file could not be verified.")]:
        if restore and path==roles.PATH:
            continue
        ctx=browser.new_context(service_workers="block")
        try:
            page=ctx.new_page()
            page.route("**/"+path+"*",lambda route:route.fulfill(status=200,body="{}",content_type="application/json"))
            page.goto(base+"product/#commercial?"+params)
            expect(page.get_by_text(message,exact=False)).to_be_visible(timeout=45000)
            require(page.get_by_role("button",name="Export one row per report (CSV)",exact=True).count()==0 and
                    page.get_by_role("button",name="Export matching evidence",exact=True).count()==0,
                    "no partial review export")
        finally:
            ctx.close()


def survey_request_key(url, base, sid):
    """Return only the pinned public family asset, never a query string."""
    public_path = url.split("?", 1)[0]
    prefix = base + "web/cms-qcor-extension/"
    if not public_path.startswith(prefix):
        return None
    path = public_path[len(prefix):]
    if path == "manifest.json":
        return path
    if re.fullmatch(r"shards/" + re.escape(sid) + r"-(0[0-9]|[12][0-9]|3[01])\.json", path):
        return path
    return None


def survey_failure(page, out, *, phase, sid, width, fixture, requests):
    """Attach bounded public diagnostics to the existing failure, never pass it."""
    messages = {
        "unverified_family": "The complete survey family could not be verified. No partial results or exports are available.",
        "unverified_group": "This survey group could not be verified. No substitute shown.",
        "loading": "Verifying this survey family…",
        "no_matching_group": "No survey groups match these filters. This does not establish compliance.",
    }
    state = "other"
    try:
        for label, message in messages.items():
            if page.get_by_text(message, exact=True).count():
                state = label
                break
    except Exception:
        state = "page_unavailable"
    evidence = dict(phase=phase, sid=sid, width=width, fixture=fixture,
                    render_state=state, requests=requests[-80:])
    (out/f"{width}-survey-{fixture}-{phase}-failure.json").write_text(
        json.dumps(evidence, sort_keys=True)+"\n", encoding="utf-8")


def surveys(browser,width,base,out):
    contexts = [
        ("FS-027","191856","34245B-H1","2026-08-26",279,3),
        ("FS-024","019801","BHEW11","2013-05-01",2,6),
        ("FS-026","013401","GS0K11","2023-03-01",2,5),
        ("FS-028","05X0010073","341FC4-H1","2026-02-03",100,4),
        ("FS-029","16L008","31CC84-H1","2026-08-13",791,3),
        ("FS-030","234509","4EQS-H2","2026-03-23",352,2)]
    ctx=browser.new_context(viewport={"width":width,"height":950},accept_downloads=True,service_workers="block")
    page=ctx.new_page()
    page.set_default_timeout(45000)
    bad=[]
    page.on("pageerror",lambda _:bad.append("script"))
    def shot(name,table):
        require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"survey document width")
        table.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        page.screenshot(path=out/f"{width}-review-survey-{name}.png",animations="disabled")
    requests=[]
    def received(response):
        if key := survey_request_key(response.url,base,sid):
            requests.append(dict(path=key,status=response.status))
    def failed(request):
        if key := survey_request_key(request.url,base,sid):
            requests.append(dict(path=key,status=None))
    i, sid, phase = -1, "", "setup"
    page.on("response",received)
    page.on("requestfailed",failed)
    try:
        for i,(sid,ccn,event,day,start,count) in enumerate(contexts if width==1440 else contexts[:1]):
            params=f"sid={sid}&browse=surveys&contains={ccn}&from={day}&to={day}"
            requests.clear()
            phase="initial-search"
            page.goto(base+"product/#additional-regulatory?"+params,wait_until="domcontentloaded")
            table=page.locator("#survey-groups")
            expect(table.locator("tbody tr")).to_have_count(1,timeout=45000)
            if i==0:
                shot("search",table)
            phase="search-export"
            group=finance.download(page,"Export all matching survey rows (CSV)")
            phase="exact-group"
            table.get_by_role("link",name=event,exact=True).click()
            rows=page.locator("#survey-row-list")
            expect(rows.locator("tbody tr")).to_have_count(count,timeout=45000)
            if i==0:
                shot("exact",rows)
            expected=set(range(start,start+count))
            require(group==finance.download(page,"Export this survey group (CSV)") and len(group)==count and
                    {int(row["source_ordinal"]) for row in group}==expected and all(
                    (row["source_id"],row["source_ccn"],row["survey_event_id"],row["survey_date"],row["source_state"])==
                    (sid,ccn,event,day,"") for row in group),"exact original source rows")
            phase="return-search"
            page.get_by_role("link",name="Back to survey results").click()
            expect(table.locator("tbody tr")).to_have_count(1,timeout=45000)
            expect(page.get_by_role("searchbox",name="Identifier or event contains")).to_have_value(ccn)
        if width==390:
            phase="wrong-pin"
            page.goto(base+"product/#additional-regulatory?"+params+"&survey_pin=wrong")
            expect(page.get_by_role("heading",name="Survey link unavailable")).to_be_visible()
            require(page.locator("#survey-groups,#survey-row-list").count()==0,"no substitute results")
        require(not bad,"survey script error")
    except Exception:
        try:
            survey_failure(page, out, phase=phase, sid=sid, width=width, fixture=i, requests=requests)
        except Exception as diagnostic_error:
            print("Survey failure evidence could not be written:", type(diagnostic_error).__name__)
        raise
    finally:
        ctx.close()



def address_view(browser,width,base,out,query):
    ctx=browser.new_context(viewport={"width":width,"height":950},accept_downloads=True,service_workers="block")
    try:
        page=ctx.new_page()
        page.set_default_timeout(45000)
        errors=[]
        page.on("pageerror",lambda _: errors.append("script"))
        def get(role,label):
            return page.get_by_role(role,name=label,exact=True)
        def ready(view):
            page.locator('main[data-ready="'+view+'"]').wait_for()
            require(page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"),"address overflow")
        def shot(label,loc):
            if query or out is None:
                return
            loc.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
            page.screenshot(path=out/f"{width}-review-{label}.png",animations="disabled")
        page.goto(base+"product/"+query+"#commercial?context=reported-addresses&state=AK&q=021311",
                  wait_until="domcontentloaded")
        ready("commercial")
        region=page.locator("#reported-address-0")
        expect(region.locator("tbody tr")).to_have_count(2)
        page.reload()
        ready("commercial")
        expect(region).to_contain_text("025010")
        shot("addresses",region)
        export="Export matching addresses CSV"
        rows=finance.download(page,export)
        require(len(rows)==2 and {r["ccn"] for r in rows}=={"021311","025010"} and
                all(r["state"]=="AK" and r["zip"]=="99901" and r["matching_records"]=="2" for r in rows),
                "AK source identity")
        if query:
            return
        before=page.url
        region.get_by_role("link",name="PEACEHEALTH KETCHIKAN MEDICAL CENTER",exact=True).click()
        ready("facility")
        action=get("link","Check for other records at this address")
        expect(action).to_be_visible()
        shot("address-provider",action)
        get("link","Back to research").click()
        ready("commercial")
        require(page.url==before,"lost address filters")
        get("link","Open address").click()
        ready("commercial")
        expect(get("link","Open source record")).to_be_visible()
        get("button","Save these providers").click()
        expect(page.get_by_text("2 new provider records saved.",exact=True)).to_be_visible()
        if width==1440:
            page.goto(base+"product/#commercial?context=reported-addresses",wait_until="domcontentloaded")
            expect(get("button","Find addresses")).to_be_visible()
            all_rows=finance.download(page,export)
            require(len(all_rows)==len({(r["category"],r["ccn"],r["state"]) for r in all_rows})==1045 and
                    len({r["group_reference"] for r in all_rows})==501, "complete address download")
            page.locator("select[name=category]").select_option("hospital")
            page.locator("select[name=other]").select_option("nursing")
            get("button","Find addresses").click()
            expect(page.get_by_text("181",exact=True).first).to_be_visible()
            selected=finance.download(page,export)
            groups={}
            for r in selected:
                groups.setdefault(r["group_reference"],set()).add(r["category"])
            require(len(groups)==181 and all({"hospital","nursing"}<=g for g in groups.values()),
                    "all requested categories present per group")
            page.locator("input[name=q]").fill("zz-no-shared-address-fixture")
            get("button","Find addresses").click()
            expect(page.get_by_text("No shared address matched these filters.",exact=True)).to_be_visible()
            require(not get("button",export).count(), "empty address export")
        require(not errors,"address script")
    finally:
        ctx.close()

def main():
    p=ArgumentParser()
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--runtime",type=Path)
    mode.add_argument("--live",action="store_true")
    p.add_argument("--restored",action="store_true")
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    require(not args.restored or (args.runtime and not (args.runtime/roles.PATH).exists()),"restored base only")
    require(not args.runtime or not args.out.resolve().is_relative_to(args.runtime.resolve()),"separate evidence")
    args.out.mkdir(parents=True,exist_ok=False)
    with finance.site(args.runtime) as base:
        raw=read(base,finance.snf.PATH,finance.snf.delivery.SHA,finance.snf.FILE["bytes"])
        finance.snf.validate_public_bytes(raw)
        financial={row["report_key"]:row for row in json.loads(raw)["records"]}
        org={}
        if not args.restored:
            raw=read(base,roles.PATH,roles.delivery.DIGEST,roles.delivery.SIZE)
            roles.delivery.validate(raw)
            org={(s,c):v for s,c,v in json.loads(raw)["records"]}
        with sync_playwright() as engine, engine.chromium.launch(headless=True) as browser:
            for width in finance.WIDTHS:
                for query in ("","?utm_source=chatgpt.com"):
                    inspect(browser,width,base,args.out,financial,org,query,args.restored)
                    address_view(browser,width,base,args.out,query)
                surveys(browser,width,base,args.out)
            if not args.live:
                unavailable(browser,base,financial,args.restored)
    result=dict(status="PASS",mode="restored" if args.restored else "live" if args.live else "prepared",
                widths=finance.WIDTHS,ordinary_utm_warm=True,az_sprinkler_reports=20,az_citations=22,
                survey_families=6,tx_health_and_fire_rows=5,shared_addresses=501,az_missing_amounts=6,organization_provider_rows=len(org),unknown_tested=not args.restored,
                corruption_tested=not args.live)
    (args.out/"review.json").write_text(json.dumps(result,sort_keys=True))

if __name__ == "__main__":
    main()
