"""Greenfield candidate acceptance: real pinned public data and independent UI."""
import argparse,csv,hashlib,json,os,subprocess,time
import re
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.error import HTTPError
from urllib.request import urlopen
from hha_browser_fixture import national_qcor_request_failures, read_hha_browser_fixture
from playwright.sync_api import sync_playwright, expect
ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser();parser.add_argument("--live",action="store_true");args=parser.parse_args()
OUT=Path(os.environ.get("RUNNER_TEMP","/tmp"))/("greenfield-product-live" if args.live else "greenfield-product-evidence");OUT.mkdir(exist_ok=True)
BASE="https://jeremyhennessy.github.io/FacilitySignal/product/" if args.live else "http://127.0.0.1:8120/product/"
HASHES={f:hashlib.sha256((ROOT/"product"/f).read_bytes()).hexdigest() for f in ("index.html","product.css","client.css","product.js")}
QD_WATER_CASES=(
    ("NY","330204",174322,"2026-05-14","B67311","A0750","Short Term",["hospital"],"on or after"),
    ("NY","330019",169831,"2022-02-22","9YYV11","A0750","Short Term",["hospital"],"predates"),
    ("NY","330011",169631,"2026-08-11","26HT11","A0395","Short Term",["hospital"],None),
    ("TX","453048",246328,"2025-11-05","4X5Z11","A0750","Rehab",["rehabilitation"],None),
)
WATER_APPENDIX_URL="https://www.cms.gov/regulations-and-guidance/guidance/manuals/downloads/som107ap_a_hospitals.pdf#page=402"
WATER_MEMO_URL="https://www.cms.gov/medicare/provider-enrollment-and-certification/surveycertificationgeninfo/policy-and-memos-to-states-and-regions-items/survey-and-cert-letter-17-30-"


def organization_regulatory_failed_requests(failures, base):
    """Only emit pinned public asset paths and non-sensitive transport outcomes."""
    root=urlsplit(urljoin(base, "../web/"))
    result=[]
    for row in failures:
        url=urlsplit(row["path"])
        if (url.scheme,url.netloc)!=(root.scheme,root.netloc) or not url.path.startswith(root.path):
            continue
        path=url.path[len(root.path):]
        if not re.fullmatch(r"(?:cms-nursing-regulatory/(?:manifest\.json|shards/[A-Z]{2}-[0-7]\.json)|public-directory/nursing\.json)",path):
            continue
        status=row.get("status")
        failure=row.get("failure")
        if type(status) is int and 400<=status<=599:
            result.append({"path":path,"status":status})
        elif failure is not None:
            result.append({"path":path,"failure":failure if isinstance(failure,str) and re.fullmatch(r"net::ERR_[A-Z0-9_]+",failure) else "request_failed"})
    return result[-20:]


def verify_woodhull_procurement(page,width,base,out):
    """Exercise the ordinary dossier route with public directory identity only."""
    def open_dossier(ccn):
        page.goto(base+"#facility?"+urlencode({"source":"hospital","state":"NY","ccn":ccn}),
                  wait_until="domcontentloaded")
        page.locator("main[data-ready=facility]").wait_for()

    card=page.locator("#woodhull-historical-procurement")
    open_dossier("330396")
    expect(card).to_contain_text("August 27, 2026")
    expect(card).to_contain_text("October 15, 2026")
    expect(card).to_contain_text("No award or installation verified")
    official="https://a856-cityrecord.nyc.gov/RequestDetail/"
    expect(card.get_by_role("link",name="Official early-work notice",exact=True)).to_have_attribute(
        "href",official+"20260618001")
    expect(card.get_by_role("link",name="Separate main construction notice",exact=True)).to_have_attribute(
        "href",official+"20260624027")
    card.screenshot(path=str(out/f"{width}-woodhull-historical-procurement.png"),animations="disabled")
    open_dossier("330204")
    expect(card).to_have_count(0)
    page.go_back(wait_until="domcontentloaded")
    expect(card).to_contain_text("Historical solicitation, not an open opportunity")
    return {"width":width,"facility":"hospital/NY/330396",
            "historical_notices":["20260618001","20260624027"],
            "other_dossier_unmodified":True,"browser_back":True}


def hospital_water_oracle(root,manifest):
    """Authenticate original rows separately from the guidance renderer."""
    output=[]
    for state,ccn,ordinal,date,event,tag,subtype,sources,phrase in QD_WATER_CASES:
        bucket=f"{state}-{sum(ccn.encode('ascii'))%8}"
        pin=manifest["shards"][bucket]
        raw=(root/"shards"/(bucket+".json")).read_bytes()
        assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
        shard=json.loads(raw)
        assert shard["bucket"]==bucket and shard["source_sha256"]==manifest["source"]["source_sha256"]
        record=shard["records"][ccn]
        assert record["directory_sources"]==sources
        rows=[x for x in record["rows"] if x[0]==ordinal]
        assert len(rows)==1 and isinstance(rows[0][0],int)
        row=rows[0]
        assert [row[1],row[2],row[4],row[6],row[7],row[8]]==[event,date,tag,"Standard","tag",subtype]
        group=[x for x in record["rows"] if x[1:3]==[event,date]]
        output.append((state,ccn,ordinal,row,group,phrase))
    return output


def verify_infection_dossier_return(page,width,base,out):
    """The visible return, unlike browser Back, must work on a shared deep link."""
    for source,state,ccn,tag,view in (
        ("hospital","NY","330204","A0750","hospital-finding"),
        ("nursing","AL","015456","F0880","nursing-finding"),
    ):
        dossier="#facility?"+urlencode(dict(source=source,state=state,ccn=ccn,section="water"))
        page.goto(base+dossier)
        pane=page.locator("#answer-water")
        first=pane.get_by_role("link",name=tag,exact=True).first
        expect(first).to_be_visible(timeout=45000)
        target=first.get_attribute("href")
        first.click()
        expect(page.locator(f'main[data-ready="{view}"]')).to_be_visible(timeout=30000)
        back=page.get_by_role("link",name="Back to water and infection control",exact=True)
        expect(back).to_have_attribute("href",dossier)
        if width in (390,1440):
            page.screenshot(path=str(out/f"{width}-{source}-infection-dossier-return.png"),animations="disabled")
        back.click()
        expect(pane).to_be_visible()
        expect(first).to_have_attribute("href",target)
        assert page.url.endswith(dossier)
    return {"exact_infection_dossier_return":True,"return_families":["hospital","nursing"]}


def verify_hospital_water_guidance(page,width,base,cases,fields,out):
    panel=page.locator("#hospital-water-guidance")
    detail=page.locator("#hospital-finding-record")
    ready=page.locator('main[data-ready="hospital-finding"]')
    def direct(case,utm=""):
        state,ccn,ordinal,_,_,_=case
        return base+utm+"#hospital-finding?"+urlencode(dict(state=state,ccn=ccn,ordinal=ordinal))
    def matching(case):
        _,ccn,ordinal,row,_,phrase=case
        expect(ready).to_be_visible(timeout=30000)
        expect(detail).to_contain_text(str(ordinal))
        expect(detail).to_contain_text(ccn)
        expect(detail).to_contain_text(row[1])
        if phrase is None:
            expect(panel).to_have_count(0)
            return
        expect(panel).to_be_visible()
        expect(panel).to_contain_text(phrase)
        expect(panel).to_contain_text("does not establish a water-system deficiency, a Legionella finding or an outbreak")
        expect(panel).to_contain_text("not a determination of what the surveyor cited")
        expect(panel).to_contain_text("Appendix A · A-0750 · pp. 401–402")
        expect(panel.locator("span[title]")).to_have_count(2)
        expect(panel.locator("span[title]").first).to_have_attribute("title","CMS Appendix A water guidance — "+WATER_APPENDIX_URL)
        expect(panel.locator("span[title]").last).to_have_attribute("title","Expired CMS water memo — "+WATER_MEMO_URL)
        expect(panel.locator("a")).to_have_count(0)
        assert panel.evaluate("""el => {
          const b = el.getBoundingClientRect();
          return b.left >= 0 && b.right <= innerWidth+1 && el.scrollWidth <= el.clientWidth+1;
        }""")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
    latest,earlier,other,rehab=cases
    page.goto(direct(latest));matching(latest)
    panel.scroll_into_view_if_needed()
    page.screenshot(path=str(out/f"{width}-hospital-water-guidance.png"),animations="disabled")
    if width in (390,1440):
        with page.expect_download() as dl:
            page.locator("#hospital-finding-event").get_by_role("button",name="Export exact survey-key records",exact=True).click()
        def cell(v):
            if v is None:return ""
            x=str(v)
            return "'"+x if x.lstrip().startswith(("=","+","@","-")) else x
        with open(dl.value.path(),newline="",encoding="utf-8") as f:
            reader=csv.DictReader(f)
            assert reader.fieldnames==["source_id","source_sha256","source_capture","reported_ccn","reported_state","directory_association",*fields]
            rows=list(reader)
        assert [[x[k] for k in fields] for x in rows]==[[cell(v) for v in x] for x in latest[4]]
        assert all(r["source_id"]=="FS-020" and r["reported_state"]=="NY" and r["reported_ccn"]=="330204" for r in rows)
        page.goto(direct(earlier));matching(earlier)
        page.goto(direct(other));matching(other)
        page.goto(direct(rehab));matching(rehab)
        page.go_back();matching(other)
        page.go_back();matching(earlier)
        page.reload();matching(earlier)
        page.go_forward();matching(other)
        page.goto(direct(latest,"?utm_source=chatgpt.com"));matching(latest)
        page.reload();matching(latest)
    dossier_return=verify_infection_dossier_return(page,width,base,out) if b"function infectionDossierReturn(" in (ROOT/"product/product.js").read_bytes() else {}
    return {**dossier_return,"width":width,"exact_source_guard":True,"official_source_provenance":True,"fit":True,
            "separate_historical_scope":width in (390,1440),"no_false_tag_or_rehab_inference":width in (390,1440),
            "exact_unmodified_csv_and_history":width in (390,1440)}

def verify_hospital_earlier_water(page,width,base,root,manifest,fields,out):
    """Check the new workflow against an independently authenticated retained record."""
    state,ccn,anchor="AR","040071",12826
    bucket=f"{state}-{sum(ccn.encode('ascii'))%8}"
    pin=manifest["shards"][bucket]
    payload=(root/"shards"/(bucket+".json")).read_bytes()
    assert len(payload)==pin["bytes"] and hashlib.sha256(payload).hexdigest()==pin["sha256"]
    record=json.loads(payload)["records"][ccn]
    assert record["directory_sources"]==["hospital"]
    focal,=[x for x in record["rows"] if x[0]==anchor]
    prior,=[x for x in record["rows"] if x[0]==12833]
    assert focal[1:3]==["K0VJ11","2024-09-13"] and prior[1:3]==["Z51L11","2024-09-12"]
    assert prior[4:9:2]==["A0750","Standard","Short Term"] and prior[7]=="tag"
    url=base+"#hospital-finding?"+urlencode(dict(state=state,ccn=ccn,ordinal=anchor))
    page.goto(url); h=page.locator("#hospital-earlier-water-history")
    expect(h).to_be_visible(timeout=30000)
    expect(h).to_contain_text("does not establish that an issue persisted or that water was involved")
    tab=h.locator("#hospital-earlier-water-rows tbody tr")
    expect(tab).to_have_count(1)
    observed=tab.locator("td").all_text_contents()
    assert [x.strip() for x in observed]==[prior[2],prior[1],"Open source row 12833"]
    dimensions=h.evaluate("""box => { const region=box.querySelector("#hospital-earlier-water-rows"); const pane=box.getBoundingClientRect(); return {width:innerWidth, viewport:document.documentElement.scrollWidth, left:pane.left, right:pane.right, table:region.scrollWidth, tableClient:region.clientWidth}; }""")
    assert dimensions["left"]>=0 and dimensions["right"]<=width+1 and dimensions["viewport"]<=width+1 and dimensions["table"]<=dimensions["tableClient"]+1, dimensions
    with page.expect_download() as dl:
        h.get_by_role("button",name="Export earlier A0750 rows (CSV)",exact=True).click()
    with open(dl.value.path(),newline="",encoding="utf-8") as stream:
        exported,=list(csv.DictReader(stream))
    def escaped(v):
        if v is None: return ""
        t=str(v)
        return "'"+t if t.lstrip().startswith(("=","+","@","-")) else t
    assert [exported[k] for k in fields]==[escaped(v) for v in prior]
    assert [exported[x] for x in ("reported_state","reported_ccn","anchor_source_ordinal","anchor_survey_date","source_sha256")]==[state,ccn,str(anchor),focal[2],manifest["source"]["source_sha256"]]
    if width in (390,1440):
        h.screenshot(path=str(out/f"{width}-hospital-earlier-water-history.png"),animations="disabled")
    h.get_by_role("link",name="Open source row 12833",exact=True).press("Enter")
    expect(page.locator("#hospital-finding-record")).to_contain_text(prior[1])
    expect(h).to_contain_text("No earlier dated matching row is retained")
    expect(h.get_by_role("button",name="Export earlier A0750 rows (CSV)",exact=True)).to_have_count(0)
    page.go_back(); expect(h.get_by_role("link",name="Open source row 12833",exact=True)).to_be_visible()
    page.reload(); expect(h.get_by_role("link",name="Open source row 12833",exact=True)).to_be_visible()
    return {"width":width,"source_ordinals":[focal[0],prior[0]],"export_exact":True,"history_and_empty_state":True}



def verify_hospital_earlier_tag(page,width,base,root,manifest,fields,out):
    """Trace an actual physical-plant observation across two exact earlier-dated keys."""
    from urllib.parse import parse_qsl
    state,ccn,anchor,older="AR","040071",12824,12831
    bucket=f"{state}-{sum(ccn.encode('ascii'))%8}"
    pin=manifest["shards"][bucket]
    payload=(root/"shards"/(bucket+".json")).read_bytes()
    assert len(payload)==pin["bytes"] and hashlib.sha256(payload).hexdigest()==pin["sha256"]
    rows=json.loads(payload)["records"][ccn]["rows"]
    focal,=[r for r in rows if r[0]==anchor]
    prior,=[r for r in rows if r[0]==older]
    assert focal[1:3]==["K0VJ11","2024-09-13"] and prior[1:3]==["Z51L11","2024-09-12"]
    assert [focal[k] for k in (4,6,7,8)]==[prior[k] for k in (4,6,7,8)]==["A0701","Standard","tag","Short Term"]
    url=base+"#hospital-finding?"+urlencode(dict(state=state,ccn=ccn,ordinal=anchor))
    page.goto(url)
    h=page.locator("#hospital-earlier-tag-history")
    expect(h).to_be_visible(timeout=30000)
    expect(h).to_contain_text("not inspection counts, evidence of a continuing problem, or current compliance")
    expect(page.locator("#hospital-earlier-water-history")).to_have_count(0)
    tab=h.locator("#hospital-earlier-tag-rows tbody tr")
    expect(tab).to_have_count(1)
    assert [x.strip() for x in tab.locator("td").all_text_contents()]==[prior[2],prior[1],f"Open source row {older}"]
    dimensions=h.evaluate("""box => { const region=box.querySelector("#hospital-earlier-tag-rows"); const pane=box.getBoundingClientRect(); return {viewport:document.documentElement.scrollWidth, left:pane.left, right:pane.right, table:region.scrollWidth, tableClient:region.clientWidth}; }""")
    assert dimensions["left"]>=-1 and dimensions["right"]<=width+1 and dimensions["viewport"]<=width+1 and dimensions["table"]<=dimensions["tableClient"]+1, dimensions
    link=h.get_by_role("link",name=f"Open source row {older}",exact=True)
    assert dict(parse_qsl(urlsplit(link.get_attribute("href").replace("#","/")).query))==dict(ccn=ccn,state=state,kind="all",page="1",ordinal=str(older))
    export=h.get_by_role("button",name="Export earlier matching tag rows (CSV)",exact=True)
    with page.expect_download() as dl:
        export.click()
    with open(dl.value.path(),newline="",encoding="utf-8") as stream:
        row,=list(csv.DictReader(stream))
    assert [row[k] for k in fields]==[str(v) if v is not None else "" for v in prior]
    assert [row[k] for k in ("reported_state","reported_ccn","anchor_source_ordinal","anchor_survey_date","source_sha256")]==[state,ccn,str(anchor),focal[2],manifest["source"]["source_sha256"]]
    if width in (390,1440):
        h.screenshot(path=str(out/f"{width}-hospital-earlier-tag-history.png"),animations="disabled")
    link.press("Enter")
    expect(page.locator("#hospital-finding-record")).to_contain_text(prior[1])
    expect(h).to_contain_text("No earlier dated matching row is retained")
    expect(export).to_have_count(0)
    page.go_back()
    expect(link).to_be_visible()
    page.reload()
    expect(link).to_be_visible()
    page.goto(url.replace(str(anchor),"12819"))
    expect(page.locator("#hospital-finding-record")).to_contain_text("Memo — not a deficiency citation")
    expect(h).to_have_count(0)
    return {"width":width,"tag":"A0701","source_ordinals":[anchor,older],"export_exact":True,"history_empty_state_and_memo":True}



def verify_nursing_penalty_row(page, width, base, sample, source_rows, manifest, output, target_kind=None):
    """Browse from an authenticated portfolio member through the filtered dossier to an exact penalty."""
    ccn,state=sample["ccn"],sample["reported_state"]
    packpin=hashlib.sha256((ROOT/"web"/"cms-nursing-regulatory"/"manifest.json").read_bytes()).hexdigest()
    source=manifest["sources"]["penalties"]
    raw=next(v for v in source_rows if v[2]==target_kind) if target_kind else source_rows[0]
    ordinal=str(raw[0])
    kind=raw[2].lower()
    history=page.locator("#nursing-regulatory-history")
    expect(history).to_be_visible(timeout=30000)
    history.get_by_label("Search selected regulatory records").fill(kind)
    history.get_by_role("button",name="Apply filters",exact=True).click()
    selected=history.get_by_role("link",name=f"Open penalty source row {ordinal}",exact=True)
    expect(selected).to_be_visible()
    original=page.url
    href=selected.get_attribute("href")
    q=parse_qs(urlsplit(href[1:]).query)
    assert q["ccn"]==[ccn] and q["state"]==[state] and q["edition"]==[manifest["release"]] and q["pack"]==[packpin] and q["ordinal"]==[ordinal]
    selected.press("Enter")
    panel=page.locator("#nursing-penalty-source")
    expect(panel).to_be_visible(timeout=30000)
    expect(panel.get_by_text(ordinal,exact=True)).to_be_visible()
    expect(panel).to_contain_text("not an outstanding balance")
    assert panel.evaluate("e=>document.documentElement.scrollWidth<=innerWidth+1&&e.getBoundingClientRect().right<=innerWidth+1")
    with page.expect_download() as dl:
        panel.get_by_role("button",name="Export exact nursing penalty row (CSV)",exact=True).click()
    with open(dl.value.path(),newline="",encoding="utf-8") as stream:
        record,=list(csv.DictReader(stream))
    assert [record[k] for k in source["fields"]]==[hha_csv(v) for v in raw]
    assert (record["ccn"],record["reported_state"],record["dataset_id"],record["source_sha256"],record["pack_manifest_sha256"],record["association"])==(ccn,state,source["dataset"],source["source_sha256"],packpin,"exact_ccn_state")
    if width in (390,1440):
        panel.screenshot(path=str(output/f"{width}-nursing-exact-penalty-{ordinal}.png"),animations="disabled")
    page.reload();expect(panel).to_be_visible()
    page.get_by_role("link",name="Back to provider penalties",exact=True).click()
    expect(selected).to_be_visible()
    expect(history.get_by_label("Search selected regulatory records")).to_have_value(kind)
    page.go_back();expect(panel).to_be_visible()
    if width==390:
        for bad in (href+"&ordinal="+ordinal,href.replace(packpin,"f"*64),href.replace("ordinal="+ordinal,"ordinal=99999999")):
            page.goto(base+bad)
            expect(page.locator("main[data-ready=error]")).to_be_visible(timeout=30000)
            expect(panel).to_have_count(0)
    page.goto(original);expect(selected).to_be_visible()
    return {"width":width,"ccn":ccn,"state":state,"ordinal":ordinal,"type":raw[2],"retained_csv_exact":True,"filtered_dossier_return":True}


def verify_nursing_penalty_date_context(page, width, base):
    cases=[("AZ","035092","99","penalty_date","2025-11-06"),
           ("IL","145024","2396","reported_payment_denial_start","2026-04-02"),
           ("AZ","035092","99","reported_payment_denial_start","undated")]
    for state,ccn,ordinal,field,reference in cases:
        params=dict(source="nursing",state=state,ccn=ccn,nursing_date_context="1",
                    nursing_context_date=reference,nursing_context_axis="penalties:"+field,
                    regulatory_focus="1")
        if field=="reported_payment_denial_start":
            params["nursing_context_denials"]="1"
        page.goto(base+"#facility?"+urlencode(params))
        sec=page.locator("#nursing-date-context")
        expect(sec).to_have_attribute("data-ready","true",timeout=30000)
        entry=sec.get_by_role("link",name="View penalty, exact CMS source row "+ordinal,exact=True)
        expect(entry).to_be_visible()
        href=entry.get_attribute("href")
        q=parse_qs(urlsplit(href[1:]).query)
        assert q["date_field"]==[field] and q["date_ref"]==[reference] and q["ordinal"]==[ordinal]
        entry.press("Enter")
        pane=page.locator("#nursing-penalty-source")
        expect(pane.get_by_text(ordinal,exact=True)).to_be_visible()
        page.reload()
        expect(pane).to_be_visible()
        page.get_by_role("link",name="Back to penalty date context",exact=True).click()
        expect(entry).to_be_visible()
        expect(sec.locator('[name=nursing_context_date]')).to_have_value(reference)
        expect(sec.locator('[name=nursing_context_axis]')).to_have_value("penalties:"+field)
        page.go_back()
        expect(pane).to_be_visible()
        if width==390:
            wrong=href.replace("date_ref="+reference,"date_ref=1999-01-01")
            page.goto(base+wrong)
            expect(page.locator("main[data-ready=error]")).to_contain_text("does not match the requested date reference")
            expect(pane).to_have_count(0)
    print("EXACT_NURSING_PENALTY_DATE_CONTEXT",json.dumps({"width":width,"cases":len(cases),"qualified":True}),flush=True)

def verify_nursing_penalty_chronology(page,width,base,output):
    cases=[("PR","405034","10851","penalty_date","2026-05-19"),
           ("IL","145024","2396","reported_payment_denial_start","2026-04-02"),
           ("AZ","035092","99","reported_payment_denial_start","undated")]
    for state,ccn,ordinal,field,ref in cases:
        axis="penalties:"+field
        scope=dict(nc_axis=axis,nc_mode="undated") if ref=="undated" else dict(nc_axis=axis,nc_from=ref,nc_to=ref)
        route=base+"#facility?"+urlencode(dict(source="nursing",state=state,ccn=ccn,nursing_chronology="1",regulatory_focus="1",**scope))
        page.goto(route)
        chrono=page.locator("#nursing-chronology")
        entry=chrono.get_by_role("link",name="View penalty, exact CMS source row "+ordinal,exact=True)
        expect(entry).to_be_visible(timeout=30000)
        href=entry.get_attribute("href")
        q=parse_qs(urlsplit(href[1:]).query)
        assert (q["chronology"],q["date_field"],q["date_ref"],q["ordinal"])==(["1"],[field],[ref],[ordinal])
        assert "nc_page" not in q
        for key,value in scope.items():
            assert q[key]==[value]
        if state=="IL":
            if b"const chronologyFilterLabels=" in (ROOT/"product/product.js").read_bytes():
                date_axis=chrono.get_by_role("combobox",name="Source date reference",exact=True)
                expect(date_axis).to_have_value("penalties:reported_payment_denial_start")
                expect(date_axis.locator("option:checked")).to_have_text("Payment denial start")
                expect(chrono.locator("tbody td").get_by_text("Reported payment denial start dates",exact=True)).to_be_visible()
                if width==390:
                    assert date_axis.evaluate("""el => {
                        const style=getComputedStyle(el),canvas=document.createElement('canvas');
                        const ctx=canvas.getContext('2d');
                        ctx.font=[style.fontWeight,style.fontSize,style.fontFamily].join(' ');
                        const width=ctx.measureText(el.selectedOptions[0].textContent).width;
                        return width+parseFloat(style.paddingLeft)+parseFloat(style.paddingRight)+24<=el.clientWidth;
                    }"""), "selected date type needs room for the full label and native arrow"
                    print("NURSING_CHRONOLOGY_MOBILE_LABEL_FITS",json.dumps({"width":width,"axis":axis}),flush=True)
            chrono.screenshot(path=str(output/f"{width}-nursing-chronology-exact-penalty.png"),animations="disabled")
        entry.press("Enter")
        pane=page.locator("#nursing-penalty-source")
        expect(pane.get_by_text(ordinal,exact=True)).to_be_visible()
        page.reload();expect(pane).to_be_visible()
        page.get_by_role("link",name="Back to regulatory chronology",exact=True).click()
        expect(entry).to_be_visible()
        for key,value in scope.items():
            expect(chrono.locator('[name="'+key+'"]')).to_have_value(value)
        page.go_back();expect(pane).to_be_visible()
        if width==390:
            wrong=href.replace("nc_axis="+urlencode({"x":axis}).split("=",1)[1],"nc_axis=fire_citations%3Asurvey_date")
            assert wrong!=href
            page.goto(base+wrong)
            expect(page.locator("main[data-ready=error]")).to_contain_text("Penalty row is outside the requested chronology scope")
            expect(pane).to_have_count(0)
    if b"function nursingPenaltyEvidenceAction" in (ROOT/"product/product.js").read_bytes() and width==390:
        page.goto(base+"#facility?source=nursing&state=CA&ccn=055293&nursing_chronology=1&regulatory_focus=1&nc_page=18")
        chrono=page.locator("#nursing-chronology")
        entry=chrono.get_by_role("link",name="View penalty, exact CMS source row 380",exact=True)
        expect(entry).to_have_text("View penalty",timeout=30000)
        expect(entry.locator("xpath=..")).to_contain_text("Position ")
        assert entry.evaluate("""a => {
            const r=a.getBoundingClientRect(),s=a.closest('.table-scroll').getBoundingClientRect();
            return r.width>0&&r.left>=s.left-1&&r.right<=s.right+1;
        }"""), "explicit source action must be visible without horizontal scrolling"
        entry.press("Enter")
        expect(page.locator("#nursing-penalty-source").get_by_text("380",exact=True)).to_be_visible()
        page.get_by_role("link",name="Back to regulatory chronology",exact=True).click()
        expect(chrono.get_by_text("Chronology page 18",exact=False)).to_be_visible()
        expect(entry).to_be_visible()
        back_query=parse_qs(urlsplit(page.url.split("#",1)[1]).query)
        assert back_query["nc_page"]==["18"]
        if b"function restoreNursingPenaltyChronologyFocus" in (ROOT/"product/product.js").read_bytes():
            assert back_query["nc_focus"]==["380:penalty_date"]
            expect(entry).to_be_focused()
            wrong_url=page.url.replace("nc_focus=380%3Apenalty_date","nc_focus=380%3Areported_payment_denial_start")
            assert wrong_url!=page.url
            page.goto(wrong_url)
            expect(page.locator("main[data-ready=facility]")).to_be_visible()
            expect(entry).to_be_visible()
            expect(entry).not_to_be_focused()
            chrono.get_by_role("button",name="Apply chronology filters",exact=True).click()
            expect(page.locator("main[data-ready=facility]")).to_be_visible()
            expect(page).not_to_have_url(re.compile(r"[?&]nc_focus="))
            print("NURSING_CHRONOLOGY_KEYBOARD_RETURN",json.dumps({"width":width,"ordinal":"380","wrong_axis_refused":True}),flush=True)
        print("NURSING_CHRONOLOGY_REAL_PAGE_18",json.dumps({"width":width,"ccn":"055293","ordinal":"380"}),flush=True)
    print("EXACT_NURSING_PENALTY_CHRONOLOGY",json.dumps({"width":width,"cases":len(cases)}),flush=True)



OPO_TIMELINE_HEADERS = [
    "source_id", "source_sha256", "source_capture", "reported_state", "reported_ccn",
    "reported_event_id", "reported_survey_date", "source_observation_count",
    "memo_row_count", "nonmemo_tag_row_count", "source_ordinals", "selected_exact_survey",
]


def verify_opo_timeline(browser, width, base, root, output):
    """Check a sealed exact group, complete local timeline, source export and refusals."""
    folder = Path(root) / "web" / "cms-qcor-opo"
    manifest_bytes = (folder / "manifest.json").read_bytes()
    assert hashlib.sha256(manifest_bytes).hexdigest() == "b72d9c8849219baeda87b2afeabc70f1ec2102e87d04e5398c75300844b6ec7a"
    manifest = json.loads(manifest_bytes)
    payload = (folder / "shards" / "observations.json").read_bytes()
    pin = manifest["shards"]["observations"]
    assert len(payload) == pin["bytes"] and hashlib.sha256(payload).hexdigest() == pin["sha256"]
    rows = json.loads(payload)["rows"]
    version = manifest["source"]["source_sha256"]
    capture = manifest["source"]["source_capture"]
    assert len(rows) == 917 and json.loads(payload)["source_sha256"] == version
    matches = {}
    for x in rows:
        if [x[6], x[1], x[7], x[8]] == ["HI", "12P001", "qualified_postal_code", 8505]:
            matches.setdefault((x[2], x[3]), []).append(x)
    order = sorted(matches, key=lambda k: (-int(k[1].replace("-", "")), k[0]))
    assert order == [("233731-H1", "2026-07-01"), ("7UXV11", "2018-05-25"), ("560I11", "2014-04-23"), ("YQV011", "2010-06-23")]

    def url(event, date, **override):
        fields = dict(state="HI", ccn="12P001", event=event, date=date, edition=version)
        return base + "#opo-regulatory?" + urlencode({**fields, **override})

    first, second = order[:2]
    ctx = browser.new_context(viewport={"width": width, "height": 900}, accept_downloads=True)
    try:
        page = ctx.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        normal = page.locator("#opo-history[data-ready=true]")
        timeline = normal.locator("#opo-exact-timeline")
        page.goto(url(*first), wait_until="domcontentloaded")
        expect(timeline).to_be_visible(timeout=30000)
        rows_dom = timeline.locator("tbody tr")
        assert rows_dom.count() == 4
        for i, (event, date) in enumerate(order):
            expected_rows = matches[(event, date)]
            label = event + " (current survey)" if i == 0 else "Open survey " + event
            row = rows_dom.nth(i)
            assert row.locator("td").all_text_contents()[:2] == [date, label]
            assert row.locator(".opo-timeline-count-value").all_text_contents() == [
                str(len(expected_rows)), str(sum(x[5] == "memo" for x in expected_rows)),
                str(sum(x[5] == "nonmemo_tag" for x in expected_rows)),
            ]
        assert timeline.get_by_role("region", name="Exact OPO survey timeline", exact=True).get_attribute("tabindex") == "0"
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), width
        narrow_fit = None
        if width <= 800:
            narrow_fit = timeline.get_by_role("region", name="Exact OPO survey timeline").evaluate("""el => {
              const b = el.getBoundingClientRect(), links = [...el.querySelectorAll("tbody a")];
              return el.scrollWidth <= el.clientWidth + 1 && links.length === 3 && links.every(a =>
                [...a.getClientRects()].every(r => r.width > 0 && r.left >= b.left - 1 && r.right <= b.right + 1));
            }""")
            assert narrow_fit, "Exact survey links or counts clipped at narrow width"
        phone_counts = None
        semantic = timeline.get_by_role("table")
        assert semantic.get_by_role("columnheader").count() == 5
        if width <= 540:
            for row in rows_dom.all():
                captions = row.locator(".opo-timeline-count-label")
                assert captions.all_text_contents() == ["Source rows", "Memo rows", "Non-memo tag rows"]
                assert all(caption.is_visible() for caption in captions.all())
            phone_counts = True
        else:
            assert timeline.locator(".opo-timeline-count-label:visible").count() == 0
        assert normal.locator("#opo-results tbody td:first-child").all_text_contents() == ["4", "5", "6"]
        timeline.scroll_into_view_if_needed()
        page.screenshot(path=str(Path(output)/f"{width}-opo-exact-timeline.png"), animations="disabled")
        with page.expect_download() as dl:
            timeline.get_by_role("button", name="Export this OPO survey timeline", exact=True).click()
        assert dl.value.suggested_filename == "facilitysignal-opo-survey-timeline.csv"
        with open(dl.value.path(), newline="", encoding="utf-8") as f:
            reader = csv.reader(f)
            assert next(reader) == OPO_TIMELINE_HEADERS
            expected = []
            for event, date in order:
                group = matches[(event, date)]
                expected.append(["FS-021", version, capture, "HI", "12P001", event, date, str(len(group)),
                    str(sum(x[5] == "memo" for x in group)), str(sum(x[5] == "nonmemo_tag" for x in group)),
                    ";".join(str(x[0]) for x in group), "yes" if (event, date) == first else "no"])
            assert list(reader) == expected
        timeline.get_by_role("link", name="Open survey " + second[0], exact=True).press("Enter")
        expect(timeline.get_by_text(second[0] + " (current survey)", exact=True)).to_be_visible()
        assert page.url == url(*second)
        assert normal.locator("#opo-results tbody td:first-child").all_text_contents() == [str(x[0]) for x in matches[second]]
        page.go_back()
        expect(timeline.get_by_text(first[0] + " (current survey)", exact=True)).to_be_visible()
        page.go_forward()
        expect(timeline.get_by_text(second[0] + " (current survey)", exact=True)).to_be_visible()
        page.reload()
        expect(timeline.get_by_text(second[0] + " (current survey)", exact=True)).to_be_visible()
        chosen = matches[second][0]
        observation = normal.locator("#opo-exact-observation")
        normal.get_by_role("link", name=f"Open OPO source observation {chosen[0]}", exact=True).press("Enter")
        expect(observation).to_be_visible()
        assert page.url == url(*second, row=chosen[0])
        observed_heading = observation.get_by_role("heading", name="Requested OPO source observation")
        expect(observed_heading).to_be_focused()
        assert observed_heading.evaluate("el => { const r=el.getBoundingClientRect(); return r.top>=0 && r.bottom<=innerHeight; }")
        page.screenshot(path=str(Path(output)/f"{width}-opo-exact-source-observation.png"), animations="disabled")
        assert str(chosen[0]) in observation.locator("dd").all_text_contents()
        assert (chosen[4] or "Not reported") in observation.locator("dd").all_text_contents()
        assert normal.locator("#opo-results tbody td:first-child").all_text_contents() == [str(x[0]) for x in matches[second]]
        with page.expect_download() as single_obs_dl:
            observation.get_by_role("button", name="Export this OPO source observation", exact=True).click()
        assert single_obs_dl.value.suggested_filename == "facilitysignal-opo-source-observation.csv"
        exact_header = ["source_id", "source_sha256", "source_capture", *manifest["source"]["fields"]]
        with open(single_obs_dl.value.path(), newline="", encoding="utf-8") as single_obs_file:
            reader = csv.reader(single_obs_file)
            assert next(reader) == exact_header
            assert list(reader) == [["FS-021",version,capture,*[str(v) if v is not None else "" for v in chosen]]]
        with page.expect_download() as exact_obs_dl:
            normal.get_by_role("button", name="Export matching OPO observations", exact=True).click()
        with open(exact_obs_dl.value.path(), newline="", encoding="utf-8") as obs_file:
            reader = csv.reader(obs_file)
            headers = next(reader)
            assert headers[:3] == ["source_id", "source_sha256", "source_capture"]
            assert list(reader) == [["FS-021",version,capture,*[str(v) if v is not None else "" for v in r]]
                                   for r in matches[second]]
        page.go_back()
        expect(timeline).to_be_visible()
        assert page.url == url(*second) and observation.count() == 0
        page.go_forward()
        expect(observation).to_be_visible()
        page.reload()
        expect(observation).to_be_visible()
        with_row = url(*second, row=chosen[0])
        normal.get_by_role("link", name="Open historical iQIES registry candidate", exact=True).click()
        return_to_row = page.get_by_role("link", name="Back to exact OPO survey", exact=True)
        expect(return_to_row).to_be_visible(timeout=30000)
        assert urlsplit(return_to_row.get_attribute("href")).fragment == urlsplit(with_row).fragment
        return_to_row.click()
        expect(observation).to_be_visible()
        assert page.url == with_row
        for refused in [url(*first, state="FL"), url(*first, edition="0"*64), url(*first)+"&event=OTHER",
                        url(*first,row=chosen[0]), url(*second,row=chosen[0])+"&row=4",
                        base+"#opo-regulatory?row=4"]:
            page.goto(refused)
            expect(page.locator("#opo-history[data-ready=invalid]")).to_be_visible()
            assert page.locator("#opo-exact-timeline").count() == 0 and observation.count() == 0
        assert not errors, errors
        return {"width": width, "rows": len(rows), "groups": len(order), "csv_parity": True,
                "exact_back_forward_reload": True, "exact_observation_verified": True,
                "single_observation_csv_parity": True, "exact_observation_registry_roundtrip": True,
                "closure_refusals": 6, "narrow_timeline_fits": narrow_fit,
                "phone_count_labels_visible": phone_counts}
    finally:
        ctx.close()


# Original source comparison is independent of renderer helpers and exact IDs in the UI.
HOSPITAL_NOTICE_MANIFEST="ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a"
HOSPITAL_NOTICE_REGISTRY="08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d"
HOSPITAL_NOTICE_EDITION="2b4e8264d90ce5c9cc3a13d32b37112b68cb1d64f0316661164d40dfa323f825"

def exact_hospital_notice_rows(state,ccn):
    base=ROOT/"web"
    def check(path,digest,size=None):
        p=(base/path).read_bytes()
        assert hashlib.sha256(p).hexdigest()==digest and (size is None or len(p)==size),path
        return json.loads(p)
    name="cms-public-certification-notices";cert="cms-certification"
    if not all((base/p/"manifest.json").is_file() for p in (name,cert)):return None
    n=check(name+"/manifest.json",HOSPITAL_NOTICE_MANIFEST)
    pin=n["shards"]["notices"];data=check(name+"/shards/notices.json",pin["sha256"],pin["bytes"])
    assert n["source"]["source_id"]=="FS-181" and n["source"]["source_sha256"]==HOSPITAL_NOTICE_EDITION
    assert n["source"]["certification_manifest_sha256"]==HOSPITAL_NOTICE_REGISTRY and len(data["rows"])==382
    assert data["source_sha256"]==HOSPITAL_NOTICE_EDITION
    cert_manifest=check(cert+"/manifest.json",HOSPITAL_NOTICE_REGISTRY)
    rows=[x for x in data["rows"] if x[6]=="registry_and_directory_candidate" and x[8]==["hospital",state,ccn]]
    if rows:
        bucket="qies-"+str(sum(ccn.encode("ascii"))%128).zfill(3)
        p=cert_manifest["shards"][bucket]
        shard=check(cert+"/shards/"+bucket+".json",p["sha256"],p["bytes"])
        assert len(shard["records"])==p["records"] and shard["registry"]=="qies" and shard["bucket"]==bucket
        assert shard["source_sha256"]==cert_manifest["sources"]["qies"]["source_sha256"]
        item=shard["records"][ccn]
        assert len(item["directory_candidates"])==1 and item["directory_candidates"][0][:3]==["hospital",state,"same_state"]
        assert item["record"][1]==state and int(item["record"][2])==1
        assert all(x[3]==state and x[7]==["qies",item["record"][0],ccn,state] for x in rows)
    return sorted(rows,key=lambda x:(-int(x[1].replace("-","")),x[0]))

def verify_organization_notice_journey(browser,width):
    """Use the retained notice, current affiliation edition and exact iQIES row."""
    web=ROOT/"web"
    def read_pinned(path,expected,size=None):
        payload=(web/path).read_bytes()
        assert (size is None or len(payload)==size) and hashlib.sha256(payload).hexdigest()==expected,path
        return json.loads(payload)
    paths=["nursing-chain-evidence.json","public-directory/nursing.json","cms-public-certification-notices/manifest.json","cms-certification/manifest.json"]
    if not all((web/x).is_file() for x in paths):return
    chain=read_pinned(paths[0],"93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322")
    directory=read_pinned(paths[1],chain["directory_sha256"])
    manifest=read_pinned(paths[2],HOSPITAL_NOTICE_MANIFEST)
    cert=read_pinned(paths[3],HOSPITAL_NOTICE_REGISTRY)
    shard=manifest["shards"]["notices"]
    notices=read_pinned("cms-public-certification-notices/shards/notices.json",shard["sha256"],shard["bytes"])
    edition=manifest["source"]["source_sha256"]
    assert manifest["source"]["source_id"]=="FS-181" and edition==notices["source_sha256"]
    assert manifest["source"]["certification_manifest_sha256"]==HOSPITAL_NOTICE_REGISTRY
    labels={g[0]:g for g in chain["groups"]}
    cohort={ccn for ccn,st,grp in chain["members"] if st=="NY" and grp=="275"}
    assert len(cohort)==13==labels["275"][2]
    records={r["ccn"]:r for r in directory["records"] if r["state"]=="NY" and r["ccn"] in cohort}
    assert set(records)==cohort
    hits={x[8][2]:x for x in notices["rows"] if x[6]=="registry_and_directory_candidate" and x[8][:2]==["nursing","NY"] and x[8][2] in cohort}
    assert [(k,x[0]) for k,x in hits.items()]==[("335082",97)]
    notice=hits["335082"]
    bucket="iqies-"+str(sum(b"335082")%128).zfill(3)
    pin=cert["shards"][bucket]
    reg=read_pinned("cms-certification/shards/"+bucket+".json",pin["sha256"],pin["bytes"])
    item=reg["records"]["335082"]
    assert reg["registry"]=="iqies" and reg["bucket"]==bucket and reg["source_sha256"]==cert["sources"]["iqies"]["source_sha256"]
    assert len(item["directory_candidates"])==1 and item["directory_candidates"][0][:3]==["nursing","NY","same_state"]
    assert item["record"][1]=="NY" and int(item["record"][2])==20 and notice[7]==["iqies",item["record"][0],"335082","NY"]
    cols=["cms_group_id","cms_reported_group_label","scope_reported_state","affiliation_directory_release","provider_ccn","provider_reported_state","provider_reported_name","notice_source_id","notice_source_sha256","member_evidence_status","retained_notice_count","notice_source_ordinal","reported_notice_date","reported_notice_action","registry_source_ordinal","exact_notice_path"]
    exact_hash="#public-notices?"+urlencode({"row":97,"state":"NY","edition":edition})
    scope=BASE+"#organizations?id=275&state=NY"
    ctx=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True,service_workers="block")
    try:
        page=ctx.new_page();errors=[]
        page.on("pageerror",lambda err:errors.append(str(err)))
        page.goto(scope,wait_until="domcontentloaded")
        page.locator("main[data-ready=organizations]").wait_for(timeout=30000)
        assert page.locator("#organization-legal-notices").count()==0
        page.get_by_role("link",name="Review member legal notices",exact=True).click()
        pnl=page.locator("#organization-legal-notices[data-ready=true]")
        pnl.wait_for(timeout=30000)
        assert pnl.get_by_text("does not prove ownership",exact=False).count()==1
        assert pnl.locator("#organization-notice-members tbody tr").count()==13
        phone=pnl.get_by_role("list",name="Reported members and retained notice results")
        assert phone.is_visible() is (width<=800)
        assert pnl.locator("#organization-notice-members").is_visible() is (width>800)
        if width<=800:
            assert phone.get_by_role("listitem").count()==13
            verified_member=phone.get_by_role("listitem").filter(has_text=records["335082"]["name"])
            assert verified_member.get_by_text("Verified retained notice",exact=True).is_visible()
            member_link=verified_member.get_by_role("link",name=records["335082"]["name"],exact=True)
            member_metadata=verified_member.locator(":scope > div > small")
            assert member_metadata.inner_text().startswith("335082 · ")
            metadata_position=member_metadata.evaluate("(el)=>({display:getComputedStyle(el).display,top:el.getBoundingClientRect().top})")
            assert metadata_position["display"]=="block"
            assert metadata_position["top"]>=member_link.evaluate("(el)=>el.getBoundingClientRect().bottom")
            assert phone.get_by_text("No matching notice in this edition",exact=True).count()==12
            assert phone.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
            phone.get_by_role("listitem").first.scroll_into_view_if_needed()
            page.screenshot(path=str(OUT/f"{width}-organization-notice-readable-member.png"),animations="disabled")
        with page.expect_download() as dl:
            pnl.get_by_role("button",name="Export member legal notices (CSV)",exact=True).click()
        assert dl.value.suggested_filename=="facilitysignal-organization-legal-notices-275.csv"
        with open(dl.value.path(),newline="",encoding="utf-8") as file:
            reader=csv.reader(file);assert next(reader)==cols
            csv_rows=list(reader)
            exported={row[4]:row for row in csv_rows}
        assert set(exported)==cohort and len(exported)==len(csv_rows)==13
        for ccn,row in exported.items():
            assert row[:9]==["275",labels["275"][1],"NY",chain["release"],ccn,"NY",records[ccn]["name"],"FS-181",edition]
            if ccn=="335082":
                assert row[9:]==["verified","1","97",notice[1],notice[4],str(item["record"][0]),exact_hash]
            else:assert row[9:]==["no_match","0","","","","",""]
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
        sources=pnl.locator("#organization-notice-source-links")
        assert sources.locator("li").count()==1 and records["335082"]["name"] in sources.inner_text()
        notice_link=sources.get_by_role("link",name=notice[1]+" · "+notice[4]+" · row 97",exact=True)
        assert notice_link.get_attribute("href")==exact_hash
        assert notice_link.evaluate("(a)=>Array.from(a.getClientRects()).every(r=>r.left>=0 && r.right<=innerWidth+1)")
        sources.scroll_into_view_if_needed()
        page.screenshot(path=str(OUT/f"{width}-organization-legal-notice-cohort.png"),animations="disabled")
        notice_link.click()
        page.get_by_text("Exact retained CMS notice row 97.",exact=False).wait_for(timeout=30000)
        result=page.locator("#public-notice-results tbody tr")
        assert result.count()==1 and result.first.locator("td").nth(0).inner_text().strip()=="97"
        page.go_back(wait_until="domcontentloaded")
        pnl.wait_for(timeout=30000)
        assert "#organizations?id=275&state=NY&org_notices=1" in page.url
        page.reload(wait_until="domcontentloaded");pnl.wait_for(timeout=30000)
        if width in (390,1440):
            def concurrent_panels(*fields):
                query = parse_qs(urlsplit(page.url).fragment.partition("?")[2])
                assert query == {"id":["275"],"state":["NY"],"org_notices":["1"],**{f:["1"] for f in fields}}
                pnl.wait_for(timeout=30000)
                assert pnl.locator("#organization-notice-source-links li").count()==1
            for name,fields in (
                ("Investigate regulatory evidence",("regulatory",)),
                ("Investigate historical capacity",("regulatory","historical")),
                ("Hide regulatory report",("historical",)),
                ("Hide historical capacity",()),
            ):
                page.get_by_role("link",name=name,exact=True).click()
                page.locator("main[data-ready=organizations]").wait_for(timeout=30000)
                concurrent_panels(*fields)
                for key,panel_id in (("regulatory","organization-regulatory-report"),("historical","organization-historical-report")):
                    assert page.locator("#"+panel_id).count()==int(key in fields)
                if name=="Hide regulatory report":
                    pnl.locator("#organization-notice-source-links").scroll_into_view_if_needed()
                    page.screenshot(path=str(OUT/f"{width}-organization-independent-report-toggles.png"),animations="disabled")
        page.get_by_role("link",name="Hide member legal notices",exact=True).click()
        page.locator("main[data-ready=organizations]").wait_for(timeout=30000)
        assert page.locator("#organization-legal-notices").count()==0
        if width in (390,1440):
            # Distinct termination/rescission observations on one reported member
            # must not collapse to one action or inflate the member count.
            multi=[("620","OH","366094",(263,271),2,17),("710","FL","105765",(359,368),11,14)]
            for gid,st,target,ordinals,state_count,national_count in multi:
                bucket="iqies-"+str(sum(target.encode("ascii"))%128).zfill(3)
                pin=cert["shards"][bucket]
                reg=read_pinned("cms-certification/shards/"+bucket+".json",pin["sha256"],pin["bytes"])
                item=reg["records"][target]
                assert reg["registry"]=="iqies" and reg["bucket"]==bucket and reg["source_sha256"]==cert["sources"]["iqies"]["source_sha256"]
                assert len(item["directory_candidates"])==1 and item["directory_candidates"][0][:3]==["nursing",st,"same_state"]
                assert item["record"][1]==st and int(item["record"][2])==20
                evidence=sorted((x for x in notices["rows"] if x[6]=="registry_and_directory_candidate" and x[8]==["nursing",st,target]),key=lambda x:(-int(x[1].replace("-","")),x[0]))
                assert [x[0] for x in evidence]==list(ordinals)
                assert all(x[3]==st and x[7]==["iqies",item["record"][0],target,st] for x in evidence)
                for jurisdiction,size in ((st,state_count),("",national_count)):
                    expected_keys={(s,k) for k,s,g in chain["members"] if g==gid and (not jurisdiction or s==jurisdiction)}
                    lookup={(r["state"],r["ccn"]):r["name"] for r in directory["records"] if (r["state"],r["ccn"]) in expected_keys}
                    assert len(expected_keys)==size and set(lookup)==expected_keys
                    params={"id":gid,"org_notices":"1"}
                    if jurisdiction: params["state"]=jurisdiction
                    page.goto(BASE+"#organizations?"+urlencode(params),wait_until="domcontentloaded")
                    pnl.wait_for(timeout=30000)
                    assert pnl.get_by_text("not current status",exact=False).count()==1
                    table=pnl.locator("#organization-notice-members")
                    assert table.locator("tbody tr").count()==size
                    assert table.locator("tbody tr").filter(has_text=target).count()==1
                    assert table.is_visible() is (width>800)
                    if width<=800:
                        assert phone.get_by_role("listitem").count()==size
                        assert phone.get_by_text("Verified retained notice",exact=True).count()==1
                        assert phone.get_by_role("listitem").filter(has_text=lookup[(st,target)]).get_by_text("Verified retained notice",exact=True).is_visible()
                        assert phone.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
                    links=pnl.locator("#organization-notice-source-links")
                    assert links.locator("li").count()==2
                    notice_paths=["#public-notices?"+urlencode({"row":x[0],"state":st,"edition":edition}) for x in evidence]
                    for shown,x,href in zip(links.get_by_role("link").all(),evidence,notice_paths,strict=True):
                        assert shown.inner_text()==x[1]+" · "+x[4]+" · row "+str(x[0])
                        assert shown.get_attribute("href")==href
                    with page.expect_download() as dl:
                        pnl.get_by_role("button",name="Export member legal notices (CSV)",exact=True).click()
                    assert dl.value.suggested_filename=="facilitysignal-organization-legal-notices-"+gid+".csv"
                    with open(dl.value.path(),newline="",encoding="utf-8") as file:
                        reader=csv.reader(file);assert next(reader)==cols
                        rows=list(reader)
                    assert len(rows)==size+1 and {(r[5],r[4]) for r in rows}==expected_keys
                    selected=[]
                    for row in rows:
                        key=(row[5],row[4])
                        assert len(row)==16 and row[:9]==[gid,labels[gid][1],jurisdiction,chain["release"],key[1],key[0],lookup[key],"FS-181",edition]
                        if key==(st,target):selected.append(row[9:])
                        else:assert row[9:]==["no_match","0","","","","",""]
                    assert selected==[["verified","2",str(x[0]),x[1],x[4],str(item["record"][0]),href] for x,href in zip(evidence,notice_paths,strict=True)]
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    if jurisdiction:
                        links.scroll_into_view_if_needed()
                        page.screenshot(path=str(OUT/f"{width}-organization-legal-notice-multi-{st}.png"),animations="disabled")
                        for x in evidence:
                            links.get_by_role("link",name=x[1]+" · "+x[4]+" · row "+str(x[0]),exact=True).click()
                            page.get_by_text(f"Exact retained CMS notice row {x[0]}.",exact=False).wait_for(timeout=30000)
                            actual=page.locator("#public-notice-results tbody tr")
                            assert actual.count()==1 and actual.locator("td").nth(0).inner_text().strip()==str(x[0])
                            page.go_back(wait_until="domcontentloaded")
                            pnl.wait_for(timeout=30000)
            page.goto(BASE+"#organizations?id=275&state=AZ&org_notices=1",wait_until="domcontentloaded")
            page.locator("#organization-legal-notices[data-ready=empty]").wait_for(timeout=30000)
            assert page.get_by_role("button",name="Export member legal notices (CSV)",exact=True).count()==0
            page.goto(scope+"&org_notices=1&org_notices=1",wait_until="domcontentloaded")
            page.get_by_text("Invalid organization notice scope",exact=False).wait_for(timeout=30000)
            assert page.get_by_role("button",name="Export member legal notices (CSV)",exact=True).count()==0
        assert not errors,errors
    finally:
        ctx.close()

def verify_hospital_notice_journey(browser,width):
    expected=exact_hospital_notice_rows("CA","051331")
    if expected is None:return None
    assert sorted(x[0] for x in expected)==[204,210,244]
    assert exact_hospital_notice_rows("AZ","030094")==[]
    key={"source":"hospital","state":"CA","ccn":"051331"}
    ctx=browser.new_context(viewport={"width":width,"height":900},accept_downloads=True,service_workers="block")
    try:
        pg=ctx.new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        def ready(view):pg.locator("#content[data-ready="+view+"]").wait_for(timeout=30000)
        def route(view,params):return BASE+"#"+view+"?"+urlencode(params)
        def row_link(x):return route("public-notices",{"row":x[0],"state":"CA","edition":HOSPITAL_NOTICE_EDITION})
        def downloaded(button):
            with pg.expect_download() as dl:button.click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:return list(csv.DictReader(f))
        pg.goto(route("facility",key),wait_until="domcontentloaded");ready("facility")
        timeline=pg.locator("#hospital-observation-timeline[data-ready=true]")
        timeline.locator('select[name="timeline_source"]').select_option("cms-legal-notice")
        timeline.locator('select[name="timeline_kind"]').select_option("Historical legal notice")
        timeline.get_by_role("button",name="Apply timeline filters").click()
        expected_filter=pg.url
        assert "timeline_source=cms-legal-notice" in expected_filter and "timeline_kind=Historical+legal+notice" in expected_filter
        assert pg.locator("#hospital-timeline-results tbody tr").count()==3
        exports=downloaded(timeline.get_by_role("button",name="Export matching timeline observations"))
        assert [(int(x["source_ordinal"]),x["raw_date"],x["qualified_date"],x["source_detail"]) for x in exports]==[(x[0],x[1],x[1],x[4]) for x in expected]
        assert all(x["source_key"]=="cms-legal-notice" and x["source_sha256"]==HOSPITAL_NOTICE_EDITION and x["provider_ccn"]=="051331" and x["reported_state"]=="CA" for x in exports)
        first=next(x for x in expected if x[0]==204)
        ln=timeline.locator("#hospital-timeline-results").get_by_role("link",name=str(first[0]),exact=True)
        assert ln.get_attribute("href")==row_link(first).removeprefix(BASE)
        if width in (390,1440):
            timeline.locator("#hospital-timeline-results").scroll_into_view_if_needed()
            pg.screenshot(path=str(OUT/f"{width}-hospital-legal-notice-timeline.png"),animations="disabled")
        if width==390:
            ln.scroll_into_view_if_needed()
            expect(ln).to_be_in_viewport(ratio=0.7)
            assert ln.evaluate("a=>a.closest('.table-scroll').scrollLeft")>0
            pg.screenshot(path=str(OUT/"390-hospital-legal-notice-timeline-source-visible.png"),animations="disabled")
            ln.click()
        else:
            ln.press("Enter")
        ready("public-notices")
        assert pg.url==row_link(first) and pg.locator("#public-notice-results tbody tr").count()==1
        pg.go_back();ready("facility");assert pg.url==expected_filter
        pg.go_forward();ready("public-notices");assert pg.url==row_link(first)
        pg.go_back();ready("facility")
        timeline.locator('input[name="timeline_from"]').fill(first[1])
        timeline.locator('input[name="timeline_to"]').fill(first[1])
        timeline.get_by_role("button",name="Apply timeline filters").click()
        assert [int(x["source_ordinal"]) for x in downloaded(timeline.get_by_role("button",name="Export matching timeline observations"))]==[x[0] for x in expected if x[1]==first[1]]
        pg.get_by_role("link",name="Open hospital evidence brief",exact=True).press("Enter");ready("hospital-brief")
        back=pg.url
        region=pg.get_by_role("region",name="Historical CMS legal notices",exact=True)
        region.wait_for()
        brief=downloaded(pg.get_by_role("button",name="Download hospital evidence brief CSV",exact=True))
        notice=[x for x in brief if x["evidence_section"]=="Historical CMS legal notices"]
        assert [(x["metric"],x["value"],x["source_reference"],x["facilitysignal_url"]) for x in notice]==[(x[4],x[1],"source row "+str(x[0]),row_link(x)) for x in expected]
        assert all(x["evidence_state"]=="reported" and x["directory_ccn"]=="051331" and x["source_or_qualified_pack_sha256"]==HOSPITAL_NOTICE_EDITION for x in notice)
        if width in (390,1440):
            region.scroll_into_view_if_needed()
            pg.screenshot(path=str(OUT/f"{width}-hospital-legal-notice-brief.png"),animations="disabled")
        source_action=region.get_by_role("link",name="Open source row 204",exact=True)
        if width==390:
            source_action.scroll_into_view_if_needed()
            expect(source_action).to_be_in_viewport(ratio=0.7)
            assert region.evaluate("el=>el.scrollLeft")>0
            pg.screenshot(path=str(OUT/"390-hospital-legal-notice-brief-source-visible.png"),animations="disabled")
            source_action.click()
        else:
            source_action.press("Enter")
        ready("public-notices")
        assert pg.url==row_link(first)
        pg.go_back();ready("hospital-brief");assert pg.url==back
        pg.goto(route("hospital-brief",{"source":"hospital","state":"AZ","ccn":"030094"}));ready("hospital-brief")
        empty=[x for x in downloaded(pg.get_by_role("button",name="Download hospital evidence brief CSV",exact=True)) if x["evidence_section"]=="Historical CMS legal notices"]
        assert len(empty)==1 and empty[0]["evidence_state"]=="no_retained_rows" and not empty[0]["value"]
        mixed_exact=False
        if width in (390,1440):
            samples=(("hospital","CA","051331"),("hospital","AZ","030094"),("nursing","AZ","035070"))
            for source,state,ccn in samples:
                pg.goto(route("facility",{"source":source,"state":state,"ccn":ccn}));ready("facility")
                pg.get_by_role("button",name="Save to portfolio",exact=True).click()
                expect(pg.get_by_text("Record saved.",exact=True)).to_be_visible()
            pg.goto(route("compare",{"records":"|".join(":".join(item) for item in samples)}));ready("compare")
            pg.get_by_role("link",name="Open combined facility evidence report",exact=True).click();ready("compare")
            report_url=pg.url
            rows=downloaded(pg.get_by_role("button",name="Download combined evidence CSV",exact=True))
            ident=lambda item:tuple(item["directory_"+field] for field in ("source","state","ccn"))
            assert {ident(item) for item in rows}==set(samples)
            exact_section=lambda item:item["evidence_section"]=="Historical CMS legal notices"
            projection=lambda item:{k:v for k,v in item.items() if k not in ("saved_name","saved_edition","provider_resolution")}
            for i,standalone in enumerate((notice,empty)):
                compared=[item for item in rows if ident(item)==samples[i] and exact_section(item)]
                assert [projection(item) for item in compared]==standalone
                assert all(item["provider_resolution"]=="Exact source record" and item["saved_edition"] for item in compared)
            nurse=[item for item in rows if ident(item)==samples[2]]
            assert nurse and not any(exact_section(item) for item in nurse)
            candidate_table=pg.locator("#portfolio-brief-hospital-CA-051331")
            evidence=candidate_table.get_by_role("link",name="Open source row 204",exact=True)
            evidence.scroll_into_view_if_needed()
            expect(evidence).to_be_in_viewport(ratio=0.7)
            pg.screenshot(path=str(OUT/f"{width}-hospital-legal-notice-mixed-source-visible.png"),animations="disabled")
            evidence.click();ready("public-notices");assert pg.url==row_link(first)
            pg.go_back();ready("compare");assert pg.url==report_url
            mixed_exact=True
        assert not errs,errs
    finally:ctx.close()
    return {"width":width,"source_rows":[x[0] for x in expected],"exact_brief_csv":True,
            "exact_timeline_csv":True,"exact_date_filter":True,"browser_history":True,"explicit_no_match":"AZ:030094",
            "narrow_pointer_source_visible":width==390,"mixed_provider_export_checked":mixed_exact}


def exact_hpt_action_href(state,row,edition):
    return "#hpt-enforcement?"+urlencode({"state":state,"case":row[2],"ordinal":row[0],"edition":edition})


def check_hospital_hpt_brief(rows,state,ccn):
    """Parse exact published action rows independently of the browser brief."""
    folder=ROOT/"web/cms-hpt-enforcement"
    manifest_path=folder/"manifest.json"
    records=None
    if manifest_path.is_file():
        manifest_bytes=manifest_path.read_bytes()
        assert hashlib.sha256(manifest_bytes).hexdigest()=="75ca8a0f0a14998a4561424f10b9eb0c4cd24f2926bff39decf450ed9d545c2d"
        manifest=json.loads(manifest_bytes)
        pin=manifest["shards"].get(state)
        if pin is None:
            records=[]
        else:
            shard=folder/"shards"/(state+".json")
            if shard.is_file():
                data=shard.read_bytes()
                assert len(data)==pin["bytes"] and hashlib.sha256(data).hexdigest()==pin["sha256"]
                records=json.loads(data)["rows"]
                assert len(records)==pin["rows"]
    action="Exact candidate historical action rows"
    penalty="Civil monetary penalty notice rows"
    undated="Assigned action rows without a normalized date"
    unresolved_label="Unresolved source rows (not attributed)"
    latest_label="Most recent qualified historical action date"
    if records is None:
        expected=dict.fromkeys([action,penalty,undated,unresolved_label,latest_label],("source_unavailable",""))
    else:
        wanted=["hospital",state,ccn]
        exact=[x for x in records if x[12]=="single_exact_candidate" and x[13]==[wanted]]
        unresolved=[x for x in records if x[12]=="multiple_exact_candidates" and wanted in x[13]]
        valid_dates=sorted((x for x in exact if x[10] is not None),key=lambda x:(-int(x[10].replace("-","")),x[0]))
        s="retained" if exact else "association_unresolved" if unresolved else "no_retained_rows"
        def count(n):
            return str(n) if exact or not unresolved else ""
        expected={
            action:(s,count(len(exact))),
            penalty:(s,count(sum(x[9]=="CMP Notice" for x in exact))),
            undated:(s,count(sum(x[10] is None for x in exact))),
            unresolved_label:("retained" if unresolved else "no_retained_rows",str(len(unresolved))),
            latest_label:("reported" if valid_dates else "date_not_reported" if exact else s,valid_dates[0][10] if valid_dates else ""),
        }
        assert len(exact)+len(unresolved)==sum(wanted in x[13] for x in records)
    actual=[x for x in rows if x["evidence_section"]=="Historical price transparency enforcement"]
    assert len(actual)==5
    assert {x["metric"]:(x["evidence_state"],x["value"]) for x in actual}==expected,(state,ccn,actual,expected)
    assert all(x["directory_ccn"]==ccn and x["directory_state"]==state and x["source_or_qualified_pack_sha256"]=="3f221b9685ce5181bda5a61d28c79ba982c3071004f82787543a74272510cee9" and x["source_edition_or_fiscal_period"]=="2026-07-01/2026-07-31" for x in actual)
    if records is not None and valid_dates:
        latest=next(x for x in actual if x["metric"]==latest_label)
        assert latest["source_reference"]==f"source_ordinal:{valid_dates[0][0]};case_id:{valid_dates[0][2]}"
        expected_href=exact_hpt_action_href(state,valid_dates[0],manifest["source"]["source_sha256"])
        assert latest["facilitysignal_url"].endswith(expected_href),(state,ccn,latest["facilitysignal_url"],expected_href)
    return expected

def verified_revalidated_asset(response,url,expected,*,warm,cold_verified,cdp,events,extras):
    """Verify the actual cached response bytes for an observed local warm HTTP 304.

    Never substitute a new network fetch, on-disk bytes, or an earlier cold digest
    for the warm response. The cold proof and wire status are additional gates.
    """
    import base64
    assert warm and cold_verified and cdp is not None,"304 without verified cold asset"
    assert response.status==304 and response.url==url,"unexpected revalidation response"
    request=response.request
    assert request.redirected_from is None and request.redirected_to is None,"redirected revalidation"
    assert request.headers.get("if-modified-since") or request.headers.get("if-none-match"),"missing cache validator"
    matches=[e for e in events if e["response"]["url"]==url]
    assert len(matches)==1,"ambiguous or missing browser response"
    event=matches[0];network=event["response"];rid=event["requestId"]
    assert network["status"] in (200,304) and not network.get("fromServiceWorker",False),"unexpected browser response source"
    wire=[status for request_id,status in extras if request_id==rid]
    assert wire==[304],"wire status does not establish one 304"
    raw=cdp.send("Network.getResponseBody",{"requestId":rid})
    body=base64.b64decode(raw["body"],validate=True) if raw["base64Encoded"] else raw["body"].encode("utf-8")
    actual=hashlib.sha256(body).hexdigest()
    assert actual==expected,"Stale revalidated browser asset "+url
    return {"url":url,"wire_status":304,"browser_status":network["status"],"sha256":actual}
def check_system_research(browser,width,regroot,regmanifest):
    """Match visible systems research to literal rows across all AZ shards in an empty browser context."""
    ctx=browser.new_context(viewport={"width":width,"height":950},accept_downloads=True)
    try:
        pg=ctx.new_page()
        errors=[]
        pg.on("pageerror",lambda e:errors.append(str(e)))
        main=pg.locator("main")
        def click(role,name):main.get_by_role(role,name=name,exact=True).click()
        def ready(route):
            pg.locator(f'main[data-ready="{route}"]').wait_for(timeout=45000)
            assert pg.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
        def capture(key):
            pg.screenshot(path=OUT/f"{width}-systems-{key}.png",animations="disabled")
        def download(label):
            with pg.expect_download() as pending:click("button",label)
            with open(pending.value.path(),newline="",encoding="utf-8") as f:return list(csv.DictReader(f))
        pg.goto(BASE+"#commercial")
        ready("commercial")
        click("link","Research nursing home infrastructure findings")
        form=main.locator("form").filter(has=pg.locator("select[name=topic]"))
        def select(k,v):form.locator(f"select[name={k}]").select_option(v)
        def fill(k,v):form.locator(f"input[name={k}]").fill(v)
        select("state","AZ")
        if form.locator('select[name=topic] option[value=infection_control]').count():
            select("topic","infection_control")
            assert form.locator("select[name=tag] option").evaluate_all("items=>items.map(x=>x.value)") == ["","F0880"]
        select("topic","heating_and_ventilation")
        assert not form.locator('select[name=tag] option[value=F0880]').count()
        select("tag","K0521")
        fill("q","035070")
        fill("city","Tucson")
        fill("min","230")
        for k in ["from","to"]:fill(k,"2024-03-28")
        select("severity","E")
        select("correction","source_reports_date_of_correction")
        click("button","Find findings")
        result=main.get_by_role("button",name="Download all matching findings (CSV)",exact=True)
        expect(result).to_be_visible(timeout=45000)
        ready("commercial")
        exact=pg.url
        pg.evaluate("window.scrollTo(0,0)")
        capture("filters")
        data=download("Download all matching findings (CSV)")
        assert len(data)==1
        row=data[0]
        assert [row[k] for k in ("ccn","state","certified_beds","survey_date","tag","scope_severity","cms_dataset","position_in_provider_family")]==["035070","AZ","230","2024-03-28","K0521","E","ifjz-ge4w","3"]
        assert "mechanical equipment" in row["suggested_follow_up"]
        expect(main.get_by_role("region",name="Facilities with matching infrastructure findings")).to_have_attribute("tabindex","0")
        assert row["family"]=="fire_citations" and "saved_tag=K0521" in row["finding_url"]
        assert main.locator("tbody tr").count()==1
        main.locator("tbody summary").click()
        click("link","2024-03-28 · K0521")
        ready("nursing-finding")
        expect(main.locator("#nursing-finding-record")).to_contain_text(row["tag_description"])
        pg.evaluate("window.scrollTo(0,0)")
        capture("finding")
        click("link","Back to facility regulatory history")
        ready("facility")
        assert "regulatory_q=K0521" in pg.url and "regulatory_severity=E" in pg.url
        click("link","Back to research")
        expect(result).to_be_visible(timeout=45000)
        ready("commercial")
        assert pg.url==exact and form.locator("select[name=tag]").input_value()=="K0521"
        fill("min","231")
        click("button","Find findings")
        expect(main.get_by_text("No matching source records.",exact=True)).to_be_visible(timeout=45000)
        expect(result).to_have_count(0)
        expect(main.get_by_role("button",name="Export matching evidence",exact=True)).to_be_disabled()
        receipt=dict(width=width,exact_finding_and_return=True,zero_results=True)
        if width in (390,1440):
            expected={}
            for i in range(8):
                bucket="AZ-"+str(i)
                raw=(regroot/"shards"/(bucket+".json")).read_bytes()
                assert hashlib.sha256(raw).hexdigest()==regmanifest["shards"][bucket]["sha256"]
                for ccn,r in json.loads(raw)["records"].items():
                    for pos,x in enumerate(r["fire_citations"],1):
                        if x[2] in ("K0351","K0352","K0353","K0354"):expected[(ccn,str(pos))]=x
            pg.goto(BASE+"#commercial?context=nursing-systems&state=AZ&topic=sprinkler")
            expect(result).to_be_visible(timeout=45000)
            ready("commercial")
            hits=download("Download all matching findings (CSV)")
            facilities=download("Export matching evidence")
            fields=regmanifest["sources"]["fire_citations"]["fields"]
            assert len(hits)==len(expected)==90 and len(facilities)==len({k[0] for k in expected})==65
            # JSON null becomes an empty CSV field. Check the two missing source
            # correction dates explicitly and preserve every other literal.
            assert [i for x in expected.values() for i,v in enumerate(x) if v is None]==[8,8]
            assert fields[8]=="reported_correction_date"
            expected_csv={k:["" if v is None else v for v in row] for k,row in expected.items()}
            assert {(r["ccn"],r["position_in_provider_family"]):[r[k] for k in fields] for r in hits}==expected_csv
            assert sum(r["reported_correction_date"]=="" for r in hits)==2
            assert {r["CCN"]:int(r["Matched rows"]) for r in facilities}=={k:sum(a==k for a,_ in expected) for k,_ in expected}
            assert main.locator("tbody tr").count()==25
            result.scroll_into_view_if_needed()
            capture("results")
            click("link","Next")
            expect(main.get_by_text("Page 2 of 3",exact=True)).to_be_visible(timeout=45000)
            check=main.locator("tbody input[type=checkbox]")
            for i in range(2):check.nth(i).check()
            click("button","Save selected")
            expect(main.get_by_text("2 new records saved.",exact=True)).to_be_visible()
            click("link","Open portfolio")
            ready("portfolio")
            expect(check).to_have_count(2)
            for i in range(2):check.nth(i).check()
            click("button","Compare selected")
            ready("compare")
            assert all(("nursing:AZ:"+r["CCN"]) in parse_qs(pg.url.split("?",1)[1])["records"][0] for r in facilities[25:27])
            pg.route("**/web/cms-nursing-regulatory/shards/AZ-0.json?*",lambda r:r.fulfill(status=200,body="{}"))
            pg.goto(BASE+"#commercial?context=nursing-systems&state=AZ&topic=sprinkler")
            pg.reload()
            expect(main.get_by_text("The complete citation records could not be verified.",exact=False)).to_be_visible(timeout=45000)
            expect(main.locator("tbody tr")).to_have_count(0)
            expect(main.get_by_role("button",name="Export matching evidence",exact=True)).to_have_count(0)
            expect(result).to_have_count(0)
            receipt.update(complete_rows=len(hits),facilities=len(facilities),saved_comparison=True,damaged_shard_withheld=True)
        assert not errors,errors
        return receipt
    finally:
        ctx.close()


def entry(browser,query):
    for attempt in range(30 if args.live else 1):
        ctx=browser.new_context(viewport={"width":1440,"height":900});page=ctx.new_page()
        responses=[];page.on("response",lambda r:responses.append(r))
        try:
            cdp=None;network_events=[];wire_statuses=[];cold_verified=set();revalidated=[]
            if not args.live:
                asset_urls={BASE+p+"?v="+HASHES[p][:16] for p in ("product.css","client.css","product.js")}
                cdp=ctx.new_cdp_session(page);cdp.send("Network.enable")
                cdp.on("Network.responseReceived",lambda e:network_events.append(e) if e["response"]["url"] in asset_urls else None)
                cdp.on("Network.responseReceivedExtraInfo",lambda e:wire_statuses.append((e["requestId"],e["statusCode"])))
            for warm in (False,True):
                responses.clear()
                network_events.clear();wire_statuses.clear()
                response=page.reload(wait_until="load") if warm else page.goto(BASE+query+"#landscape",wait_until="load",timeout=30000)
                assert response and response.status==200 and hashlib.sha256(response.body()).hexdigest()==HASHES["index.html"],"Stale independent frontend HTML"
                page.locator('main[data-ready="landscape"]').wait_for(timeout=30000)
                for path in ("product.css","client.css","product.js"):
                    url=BASE+path+"?v="+HASHES[path][:16]
                    found=[r for r in responses if r.url==url]
                    assert found,"Missing browser asset "+path
                    if not args.live and found[-1].status==304:
                        revalidated.append(verified_revalidated_asset(found[-1],url,HASHES[path],warm=warm,
                            cold_verified=path in cold_verified,cdp=cdp,events=network_events,extras=wire_statuses))
                    else:
                        assert hashlib.sha256(found[-1].body()).hexdigest()==HASHES[path],"Stale browser asset "+path
                        if not warm:cold_verified.add(path)
                assert page.get_by_text("Facility intelligence workspace",exact=True).count()==1
                assert page.locator('a[href="../#overview"]').count()==0
            result={"url":BASE+query,"warm_reload":True,"browser_asset_sha256":HASHES}
            if revalidated:result["cache_revalidated_assets"]=revalidated
            return result
        except Exception:
            if not args.live or attempt==29:raise
            time.sleep(5)
        finally:ctx.close()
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
    if not (result["ended"] and result["stable"] >= 6 and result["x"] > 0):
        raise ValueError("native scroll settlement not established: "+json.dumps(result))
    return result

def clinical_original_field_keyboard(page,region,width):
    """Verify actual native focus/scroll without replacing source field or CSV checks."""
    expect(region).to_have_count(1)
    expect(region).to_have_attribute("role","region")
    expect(region).to_have_attribute("aria-label","Clinical original source fields")
    expect(region).to_have_attribute("tabindex","0")
    region.scroll_into_view_if_needed()
    region.evaluate("el=>el.scrollLeft=0")
    region.focus()
    assert region.evaluate("el=>document.activeElement===el"),(width,"clinical field focus")
    overflow=region.evaluate("el=>el.scrollWidth>el.clientWidth+1")
    if width==390:assert overflow,"narrow clinical original fields must remain horizontally accessible"
    if overflow:
        arm_native_scrollend(region)
        page.keyboard.press("ArrowRight")
        expect(region).not_to_have_js_property("scrollLeft",0,timeout=30000)
        assert region.evaluate("el=>el.scrollLeft>0"),(width,"clinical field keyboard scroll")
        await_native_scrollend(region)
        region.evaluate("el=>el.scrollLeft=el.scrollWidth")
        assert region.evaluate("el=>{const r=el.getBoundingClientRect(),last=el.querySelector('thead th:last-child').getBoundingClientRect();return Math.abs(el.scrollWidth-el.clientWidth-el.scrollLeft)<=2&&last.right<=r.right+1}")
    return overflow

def clinical_original_field_restore(region):
    region.evaluate("el=>{el.blur();el.scrollLeft=0}")
    expect(region).to_have_js_property("scrollLeft",0)
WOODHULL_CARD_PRESENT=b'out.id="woodhull-historical-procurement"' in (ROOT/"product"/"product.js").read_bytes()
server=None
mount=None
try:
    if not args.live:
        served=ROOT
        if WOODHULL_CARD_PRESENT or (ROOT/"web/cms-snf-fy2024/contract-personnel.json").is_file():
            # The native history card is a canonical Pages-path feature. Its public directory
            # fixture needs no nursing financial file, but must use the same browser path.
            import tempfile
            mount=tempfile.TemporaryDirectory()
            served=Path(mount.name)
            (served/"FacilitySignal").symlink_to(ROOT,target_is_directory=True)
            BASE="http://127.0.0.1:8120/FacilitySignal/product/"
        server=subprocess.Popen(["python","-m","http.server","8120","--bind","127.0.0.1"],cwd=served,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        for _ in range(100):
            try:
                with urlopen(BASE,timeout=2):break
            except OSError:time.sleep(.1)
        else:raise RuntimeError("HTTP unavailable")
    with sync_playwright() as p:
        b=p.chromium.launch(headless=True,args=["--no-sandbox"])
        entries=[entry(b,q) for q in ("","?utm_source=chatgpt.com")]
        widths=(390,768,1024,1440,1920,2560,3440)
        layout_checks=[]
        system_checks=[]
        commercial_criterion_checks=[]
        dossier_skip_checks=[]

        # Pick a real provider with observations in all five grains and >25 health
        # citations. Use staged file bytes, never the renderer's counts, as oracle.
        regroot=ROOT/"web/cms-nursing-regulatory"
        regraw=(regroot/"manifest.json").read_bytes()
        assert hashlib.sha256(regraw).hexdigest()=="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
        regmanifest=json.loads(regraw)
        regdirectory={r["ccn"]:r["state"] for r in json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"]}
        regfixture=None
        regsources=("survey_dates","health_citations","fire_citations","survey_summary","penalties")
        for shard,pin in sorted(regmanifest["shards"].items(),key=lambda x:x[1]["bytes"]):
            shardraw=(regroot/"shards"/(shard+".json")).read_bytes()
            assert hashlib.sha256(shardraw).hexdigest()==pin["sha256"]
            for ccn,obs in json.loads(shardraw)["records"].items():
                if all(obs[s] for s in regsources) and len(obs["health_citations"])>25:
                    regfixture=(ccn,regdirectory[ccn],shard,obs);break
            if regfixture:break
        assert regfixture is not None
        denial_fixture=None
        denial_field="reported_payment_denial_start"
        denial_index=regmanifest["sources"]["penalties"]["fields"].index(denial_field)
        for denial_shard,denial_pin in sorted(regmanifest["shards"].items(),key=lambda x:x[1]["bytes"]):
            denial_raw=(regroot/"shards"/(denial_shard+".json")).read_bytes()
            assert hashlib.sha256(denial_raw).hexdigest()==denial_pin["sha256"]
            for denial_ccn,denial_obs in json.loads(denial_raw)["records"].items():
                if any(r[denial_index] is None for r in denial_obs["penalties"]) and any(isinstance(r[denial_index],str) and r[denial_index] for r in denial_obs["penalties"]):
                    denial_fixture=(denial_ccn,regdirectory[denial_ccn],denial_obs);break
            if denial_fixture:break
        assert denial_fixture is not None
        regulatory_checks=[]
        hospital_notice_timeline_checks=[]
        qcorroot=ROOT/"web/cms-qcor-hospital"
        qcorraw=(qcorroot/"manifest.json").read_bytes()
        assert hashlib.sha256(qcorraw).hexdigest()=="abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d"
        qcormanifest=json.loads(qcorraw)
        qcorfields=qcormanifest["source"]["fields"]
        qcorfixture=None;unmatched_qcor=None;ambiguous_qcor=None
        for shard,pin in sorted(qcormanifest["shards"].items(),key=lambda x:x[1]["bytes"]):
            raw=(qcorroot/"shards"/(shard+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==pin["sha256"]
            state=shard.split("-")[0]
            for ccn,record in json.loads(raw)["records"].items():
                if qcorfixture is None and len(record["directory_sources"])==1 and len(record["rows"])>25 and {x[7] for x in record["rows"]}=={"memo","tag"}:
                    qcorfixture=(state,ccn,shard,record)
                if unmatched_qcor is None and not record["directory_sources"]:unmatched_qcor=(state,ccn,shard,record)
                if ambiguous_qcor is None and len(record["directory_sources"])>1:ambiguous_qcor=(state,ccn,shard,record)
            if qcorfixture and unmatched_qcor and ambiguous_qcor:break
        assert qcorfixture and unmatched_qcor and ambiguous_qcor
        hospital_qcor_checks=[]
        water_guidance_checks=[]
        woodhull_procurement_checks=[]
        water_guidance_cases=(hospital_water_oracle(qcorroot,qcormanifest)
            if b"function hospitalWaterGuidance(" in (ROOT/"product"/"product.js").read_bytes() else None)
        # Independent full population oracle for the 37-field general information pack.
        hgroot=ROOT/"web/cms-hospital-general"
        hgraw=(hgroot/"manifest.json").read_bytes()
        assert hashlib.sha256(hgraw).hexdigest()=="f6f2d93bd0e8d22a595f2b0acd032df26050e8da897918a8c1af63c910bf0801"
        hgmanifest=json.loads(hgraw);hgrows=[];hgfields=[x["field"] for x in hgmanifest["source"]["fields"]]
        for state,pin in hgmanifest["shards"].items():
            raw=(hgroot/"shards"/(state+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==pin["sha256"] and len(raw)==pin["bytes"]
            shard=json.loads(raw);assert shard["state"]==state and len(shard["rows"])==pin["rows"]
            hgrows.extend(shard["rows"])
        assert len(hgrows)==5435 and len(hgfields)==37 and "Telephone Number" not in hgfields
        assert len({(x[1],x[2]) for x in hgrows})==5435
        hgfixtures=[next(x for x in hgrows if x[3][11]==v) for v in ("5","Not Available")]
        hgchecks=[]
        # Full population source oracle and deterministic representative source fixtures.
        hcroot=ROOT/"web/cms-hospital-reference-hcahps"
        hcraw=(hcroot/"manifest.json").read_bytes()
        assert hashlib.sha256(hcraw).hexdigest()=="aafe3f9e3808966de4915b0b5969538f699e85bd4a3b2a7230c07c8d5ed08dc8"
        hcm=json.loads(hcraw);hcfields={k:[x["field"] for x in v["fields"]] for k,v in hcm["sources"].items()}
        def hcdecode(name):
            p=hcm["shards"][name];raw=(hcroot/"shards"/(name+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==p["sha256"] and len(raw)==p["bytes"]
            d=json.loads(raw);assert len(d["rows"])==p["rows"]
            return [(x[0],[d["dictionary"][i] for i in x[1:]]) for x in d["rows"]]
        hctotals={k:0 for k in hcfields};hckeys=set()
        for name,pin in hcm["shards"].items():
            rows=hcdecode(name);hctotals[pin["dataset"]]+=len(rows)
            if pin["dataset"]=="hospital":
                hckeys.update((v[4].strip().upper(),v[0].strip().upper()) for _,v in rows)
        assert hctotals=={"hospital":512209,"state":4704,"national":84,"dates":178,"footnote":32}
        assert len(hckeys)==4787 and len(hcfields["hospital"])==21 and "Telephone Number" not in hcfields["hospital"]
        hcstate="AK";hcstate_rows=hcdecode("hospital-AK")
        hcfixture=next(x for x in hcstate_rows if x[1][7]=="H_STAR_RATING" and x[1][10] in ("1","2","3","4","5"))
        hcccn=hcfixture[1][0].strip().upper()
        hcdossier=[x for x in hcstate_rows if x[1][0].strip().upper()==hcccn]
        hcabsent=next(x for x in hgrows if (x[2],x[1]) not in hckeys)
        hcrefs={k:hcdecode(k+"-all") for k in ("state","national","dates","footnote")}
        hcchecks=[]
        # Independent source-pack oracle: all 15 populations, all shard hashes, exact literal row fields.
        clroot=ROOT/"web/cms-hospital-clinical";clraw=(clroot/"manifest.json").read_bytes()
        assert hashlib.sha256(clraw).hexdigest()=="d391abe9c2b7a98e6d9b6f1cc0feb711885ec1437e13db40ace36ba9bc035c97"
        clm=json.loads(clraw);clfields={k:[f["field"] for f in s["fields"]] for k,s in clm["sources"].items()}
        def cldecode(name):
            p=clm["shards"][name];raw=(clroot/"shards"/(name+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==p["sha256"] and len(raw)==p["bytes"]
            d=json.loads(raw);assert len(d["rows"])==p["rows"] and d["dataset"]==p["dataset"]
            return [(x[0],[d["dictionary"][i] for i in x[1:]]) for x in d["rows"]]
        cltotals={k:0 for k in clfields};clkeys={k:set() for k in clfields if k.endswith("-hospital")}
        for name,pin in clm["shards"].items():
            rows=cldecode(name);k=pin["dataset"];cltotals[k]+=len(rows)
            if k in clkeys:clkeys[k].update((v[4].strip().upper(),v[0].strip().upper()) for _,v in rows)
        assert len(clfields)==15 and sum(cltotals.values())==511180 and len(clm["shards"])==290
        assert all(cltotals[k]==clm["summary"][k]["rows"] and "Telephone Number" not in clfields[k] for k in clfields)
        assert all(len(v)==clm["summary"][k]["distinct_exact_directory_candidates"] for k,v in clkeys.items())
        clstate="AK";clccn=next(c for s,c in sorted(set.intersection(*clkeys.values())) if s==clstate)
        clhospital={k:cldecode(k+"-"+clstate) for k in clkeys}
        clbench={k:cldecode(k+"-all") for k in clfields if k not in clkeys}
        clabsent=next(x for x in hgrows if (x[2],x[1]) not in clkeys["complications-hospital"])
        clchecks=[]
        # Exact OAS source oracle, separate hospital and ASC identifier grains.
        oasroot=ROOT/"web/cms-hospital-oas"
        oasraw=(oasroot/"manifest.json").read_bytes()
        assert hashlib.sha256(oasraw).hexdigest()=="d507e43671276c2bd0c29ae813bccfc20c30ffaaace516a196e09c122fd18945"
        oasm=json.loads(oasraw);oasfields={k:[v["field"] for v in s["fields"]] for k,s in oasm["sources"].items()}
        assert len(oasfields)==6 and all("Telephone Number" not in v for v in oasfields.values())
        def oasdecode(kind,group):
            p=oasm["shards"][kind+"-"+group];raw=(oasroot/"shards"/(kind+"-"+group+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==p["sha256"] and len(raw)==p["bytes"]
            d=json.loads(raw);assert len(d["rows"])==p["rows"]
            return [(x[0],[d["dictionary"][i] for i in x[1:]]) for x in d["rows"]]
        oasstate="AL";oash=oasdecode("oas-hopd-hospital",oasstate);oasa=oasdecode("oas-asc-facility",oasstate)
        oasccn=oash[0][1][0].strip().upper()
        oasabsent=next(x for x in hgrows if x[2]==oasstate and x[1] not in {v[0].strip().upper() for _,v in oash})
        oaschecks=[]

        # Independent exact payment source oracle.
        payroot=ROOT/"web/cms-hospital-payment";payraw=(payroot/"manifest.json").read_bytes()
        assert hashlib.sha256(payraw).hexdigest()=="a3f2fb6f552f007a154b8e60dfeefa8541aec87db1b33a7c6279d4b2bd5344bc"
        paym=json.loads(payraw);payfields={k:[x["field"] for x in v["fields"]] for k,v in paym["sources"].items()}
        assert len(payfields)==15 and len(paym["shards"])==504 and all("Telephone Number" not in fs for fs in payfields.values())
        paylabels={"payment-mspb-hospital":"Medicare spending per beneficiary — Hospital","payment-mspb-state":"Medicare spending per beneficiary — State","payment-mspb-national":"Medicare spending per beneficiary — National","payment-mspb-precision":"Medicare spending per beneficiary — Additional decimal places","payment-hrrp":"Hospital Readmissions Reduction Program","payment-hac":"Hospital-Acquired Condition Reduction Program","payment-vbp-total":"Hospital VBP — Total performance score","payment-vbp-clinical":"Hospital VBP — Clinical outcomes","payment-vbp-safety":"Hospital VBP — Safety","payment-vbp-engagement":"Hospital VBP — Person and community engagement","payment-vbp-efficiency":"Hospital VBP — Efficiency","payment-vbp-table1":"FY2024 VBP — Net DRG payment change ranges","payment-vbp-table2":"FY2024 VBP — Net DRG payment change percentiles","payment-vbp-table3":"FY2024 VBP — Percentage payment change","payment-vbp-table4":"FY2024 VBP — Incentive payment ranges"}
        payprovider=lambda k:"Facility ID" in payfields[k] and "State" in payfields[k]
        def paydecode(k,g):
            p=paym["shards"].get(k+"-"+g)
            if p is None:
                assert payprovider(k)
                return []
            raw=(payroot/"shards"/(k+"-"+g+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==p["sha256"] and len(raw)==p["bytes"]
            d=json.loads(raw);assert d["group"]==g and len(d["rows"])==p["rows"]
            return [(x[0],[d["dictionary"][i] for i in x[1:]],g) for x in d["rows"]]
        paystate="AL";paykind="payment-mspb-hospital";payhospital=paydecode(paykind,"matched-"+paystate)
        payccn=payhospital[0][1][payfields[paykind].index("Facility ID")].strip().upper()
        payabsent=next(x for x in hgrows if x[2]==paystate and x[1] not in {v[payfields[paykind].index("Facility ID")].strip().upper() for _,v,_ in payhospital})
        payunmatched=next(p for p in paym["shards"].values() if p["group"].startswith("unmatched-"))
        paychecks=[]

        # Independently reconstruct all four new catalog populations from exact staged bytes.
        catalogroot=ROOT/"web/cms-hospital-catalog"
        craw=(catalogroot/"manifest.json").read_bytes()
        assert hashlib.sha256(craw).hexdigest()=="82edece9f03c1d5164ca1a9788799059cd4c7a16c94b196ec5303f8e521812f3"
        cm=json.loads(craw);cfields={k:[f["field"] for f in v["fields"]] for k,v in cm["sources"].items()}
        clabels={"catalog-ipf-facility":"Inpatient psychiatric facility quality — Facility","catalog-ipf-state":"Inpatient psychiatric facility quality — State benchmarks","catalog-asc-quality-state":"Ambulatory surgical center quality — State benchmarks","catalog-asc-quality-national":"Ambulatory surgical center quality — National benchmarks"}
        crows={k:[] for k in cfields}
        for name,pin in cm["shards"].items():
            raw=(catalogroot/"shards"/(name+".json")).read_bytes()
            assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
            x=json.loads(raw);d=x["dictionary"];k=pin["dataset"]
            assert x["dataset"]==k and x["group"]==pin["group"] and len(x["rows"])==pin["rows"]
            crows[k].extend((row[0],[d[i] for i in row[1:]],x["group"]) for row in x["rows"])
        for rows in crows.values():rows.sort(key=lambda x:x[0])
        assert {k:(len(v),len(cfields[k])) for k,v in crows.items()}=={"catalog-ipf-facility":(1411,78),"catalog-ipf-state":(52,44),"catalog-asc-quality-state":(54,34),"catalog-asc-quality-national":(1,37)}
        assert all([o for o,_,_ in rows]==list(range(1,len(rows)+1)) for rows in crows.values())
        ck="catalog-ipf-facility"
        cfixture=next(x for x in crows[ck] if x[2].startswith("matched-"))
        cstate=cfixture[1][cfields[ck].index("State")].strip().upper()
        cccn=cfixture[1][cfields[ck].index("Facility ID")].strip().upper()
        cunmatched=[x for x in crows[ck] if x[2].startswith("unmatched-")]
        assert len(cunmatched)==1
        # The nineteenth pack is independent; reconstruct its exact 46-field public projection.
        asck="catalog-asc-quality-facility"
        ascroot=ROOT/"web/cms-held-factual-asc"
        araw=(ascroot/"manifest.json").read_bytes()
        assert hashlib.sha256(araw).hexdigest()=="7b38e0a261edb626708270843e3caf36e1ff0cacf7215d08f1d62ce7c75c0dba"
        am=json.loads(araw);assert set(am["sources"])==set(am["summary"])=={asck} and len(am["shards"])==54
        asrc=am["sources"][asck];cfields[asck]=[f["field"] for f in asrc["fields"]]
        assert asrc["dataset_id"]=="4jcv-atw7" and asrc["withheld_fields"]==["NPI"] and len(cfields[asck])==46 and "NPI" not in cfields[asck]
        assert [f["ordinal"] for f in asrc["fields"]]==[1,2,*range(4,48)]
        crows[asck]=[]
        for name,pin in am["shards"].items():
            raw=(ascroot/"shards"/(name+".json")).read_bytes()
            assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
            x=json.loads(raw);d=x["dictionary"]
            assert x["dataset"]==asck and x["group"]==pin["group"] and x["group"].startswith("unmatched-") and len(x["rows"])==pin["rows"]
            crows[asck].extend((row[0],[d[i] for i in row[1:]],x["group"]) for row in x["rows"])
        crows[asck].sort(key=lambda x:x[0])
        assert [o for o,_,_ in crows[asck]]==list(range(1,5787))
        adigest=hashlib.sha256()
        for o,v,g in crows[asck]:
            adigest.update((json.dumps([o,v],ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode("ascii"))
            assert g=="unmatched-"+v[cfields[asck].index("State")].strip().upper()
        assert adigest.hexdigest()==am["summary"][asck]["public_projection_sha256"]=="78e815f88e123e7fc9a6cc980ae392f5c1b21cbd6502ed40b31dd1d6ecb23cd0"
        assert sum(not v[cfields[asck].index("Facility ID")].strip() for _,v,_ in crows[asck])==2
        assert am["summary"][asck]["association_states"]=={"asc_directory_not_qualified":5784,"unqualified_reported_key":2}
        cm["sources"][asck]=asrc
        clabels[asck]="Ambulatory surgical center quality — Facility"
        ascstate=crows[asck][0][1][cfields[asck].index("State")].strip().upper()
        ascstate_rows=[r for r in crows[asck] if r[2]=="unmatched-"+ascstate]
        cchecks=[]
        # Final three independently qualified packs: staged bytes are the source oracle.
        final_labels={"remaining-birthing-map":"Birthing-friendly hospital map — reported locations","remaining-cjr-provider":"Comprehensive Care for Joint Replacement — provider records","remaining-ipf-national":"Inpatient psychiatric facility quality — national benchmarks","remaining-maternal-national":"Maternal health — national benchmarks","remaining-maternal-state":"Maternal health — state benchmarks","remaining-psi-precision":"Patient safety indicators — precision","remaining-reh-imaging-national":"Rural emergency hospital imaging — national benchmarks","remaining-spending-claim":"Medicare spending per episode — claim type","remaining-vha-behavioral":"Veterans Health Administration — behavioral health","remaining-vha-provider":"Veterans Health Administration — provider records","remaining-vha-timely":"Veterans Health Administration — timely and effective care","catalog-data-updates":"CMS dataset update register"}
        final_counts={"remaining-birthing-map":(2242,7),"remaining-cjr-provider":(320,18),"remaining-ipf-national":(1,56),"remaining-maternal-national":(10,6),"remaining-maternal-state":(504,7),"remaining-psi-precision":(52305,13),"remaining-reh-imaging-national":(1,6),"remaining-spending-claim":(63646,13),"remaining-vha-behavioral":(660,15),"remaining-vha-provider":(132,12),"remaining-vha-timely":(2112,16),"catalog-data-updates":(1305,3)}
        final_rows={};final_fields={};final_sources={};final_roots={}
        for pack,pin,nshards in (("cms-hospital-remaining-structured","29cc4cce39e7a4f1a10c07d00b58473cf9e208f2ba6b787f927134b3fff93c0c",128),("cms-hospital-remaining-vha","000c5443bbf2af551f2eb8b44b09d804b65a89bb46e20827f5287643ef1c85f3",147),("cms-update-cells","fffb459ebdd90f0846f2f787e47cf1701dc797b3a8399461cc92fdf2d573ee0d",1)):
            root=ROOT/"web"/pack;raw=(root/"manifest.json").read_bytes();assert hashlib.sha256(raw).hexdigest()==pin
            m=json.loads(raw);assert len(m["shards"])==nshards
            for k,s in m["sources"].items():
                assert k not in final_rows
                final_rows[k]=[];final_fields[k]=[f["field"] for f in s["fields"]];final_sources[k]=s;final_roots[k]=pack
                assert len(final_fields[k])==len(set(final_fields[k]))
                assert "Telephone Number" not in final_fields[k]
                assert s["withheld_fields"]==(["Telephone Number"] if k.startswith("remaining-vha-") else ["Data Last Updated Details"] if k=="catalog-data-updates" else [])
            for name,s in m["shards"].items():
                raw=(root/"shards"/(name+".json")).read_bytes();assert len(raw)==s["bytes"] and hashlib.sha256(raw).hexdigest()==s["sha256"]
                x=json.loads(raw);k=x["dataset"];assert k==s["dataset"] and x["group"]==s["group"] and len(x["rows"])==s["rows"]
                assert x["source_sha256"]==final_sources[k]["source_sha256"]
                for row in x["rows"]:
                    vals=row[1:] if k=="catalog-data-updates" else [x["dictionary"][i] for i in row[1:]]
                    assert len(vals)==len(final_fields[k])
                    final_rows[k].append((row[0],vals,x["group"]))
        for rows in final_rows.values():
            rows.sort(key=lambda x:x[0]);assert [r[0] for r in rows]==list(range(1,len(rows)+1))
        assert {k:(len(rows),len(final_fields[k])) for k,rows in final_rows.items()}==final_counts
        assert sum(len(rows) for rows in final_rows.values())==123238
        update_key="catalog-data-updates"
        assert [sum(r[1][i] is None for r in final_rows[update_key]) for i in range(3)]==[18,72,0]
        assert sum(r[1][0]=="" for r in final_rows[update_key])==1
        digest=hashlib.sha256()
        for o,v,g in final_rows[update_key]:
            digest.update((json.dumps([o,*v],ensure_ascii=True,separators=(",",":"))+"\n").encode("ascii"))
        assert digest.hexdigest()=="270d38d978fda19056cd8f121be88fca35f9aa33ff4b23ed3bcdcbb390a9d8e1"
        final_hospital=("remaining-psi-precision","remaining-spending-claim")
        def final_provider_key(k,row):
            return (row[1][final_fields[k].index("State")].strip().upper(),row[1][final_fields[k].index("Facility ID")].strip().upper())
        final_matched={k:{final_provider_key(k,r) for r in final_rows[k] if r[2].startswith("matched-")} for k in final_hospital}
        final_state,final_ccn=sorted(set.intersection(*(final_matched[k] for k in final_hospital)))[0]
        assert len(final_matched[final_hospital[0]])==4755 and len(final_matched[final_hospital[1]])==2861
        assert sum(r[2].startswith("unmatched-") for r in final_rows[final_hospital[1]])==704
        assert all(r[2].startswith("vha-unlinked-") for k in final_rows if k.startswith("remaining-vha-") for r in final_rows[k])
        final_checks=[]
        # Exact independent PCHQR and supplemental source oracle.
        aqpacks={};aqfields={};aqsources={};aqcounts={};aqroots={}
        for family,pin,count,shards in (("pch","91195ba4c1c52f94a75304cb0cfe6ee85814b357a6d0ef0cff29e351946df330",10,45),("supplemental","80d1869940431c4ec4b08e2c0bddb5cca5b156abc57a6a693aceb305eb457973",8,233)):
            root=ROOT/("web/cms-hospital-"+family);raw=(root/"manifest.json").read_bytes()
            assert hashlib.sha256(raw).hexdigest()==pin
            m=json.loads(raw);assert len(m["sources"])==count and len(m["shards"])==shards
            aqpacks[family]=m;aqroots[family]=root
            for k,s in m["sources"].items():
                aqfields[k]=[f["field"] for f in s["fields"]];aqsources[k]=s;aqcounts[k]=m["summary"][k]["rows"]
                assert "Telephone Number" not in aqfields[k]
        assert len(aqfields)==18 and sum(aqcounts.values())==33886
        aqlabels={"pch-hcahps-hospital":"PPS-exempt cancer hospital patient experience — Hospital","pch-hcahps-state":"PPS-exempt cancer hospital patient experience — State","pch-hcahps-national":"PPS-exempt cancer hospital patient experience — National","pch-engagement-hospital":"PPS-exempt cancer hospital patient engagement — Hospital","pch-engagement-national":"PPS-exempt cancer hospital patient engagement — National","pch-complications-hospital":"PPS-exempt cancer hospital complications — Hospital","pch-complications-national":"PPS-exempt cancer hospital complications — National","pch-safety-hospital":"PPS-exempt cancer hospital healthcare-associated infections","pch-palliative-hospital":"PPS-exempt cancer hospital palliative care — Hospital","pch-palliative-national":"PPS-exempt cancer hospital palliative care — National","supplemental-maternal-hospital":"Maternal health — Hospital measures","supplemental-patient-reported-hospital":"Patient-reported outcomes — Hospital measures","supplemental-interoperability-hospital":"Reported EHR interoperability — Hospital","supplemental-reh-timely-hospital":"Rural emergency hospital timely care — Hospital","supplemental-reh-timely-national":"Rural emergency hospital timely care — National","supplemental-reh-unplanned-hospital":"Rural emergency hospital unplanned visits — Hospital","supplemental-reh-unplanned-national":"Rural emergency hospital unplanned visits — National","supplemental-reh-imaging-hospital":"Rural emergency hospital outpatient imaging"}
        aqhospital=lambda k:"Facility ID" in aqfields[k]
        def aqdecode(k,state=""):
            family=k.split("-")[0];g="matched-"+state if aqhospital(k) else "all";name=k+"-"+g
            p=aqpacks[family]["shards"].get(name)
            if p is None:
                assert aqhospital(k)
                return []
            raw=(aqroots[family]/"shards"/(name+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==p["sha256"] and len(raw)==p["bytes"]
            d=json.loads(raw);assert d["group"]==g and d["dataset"]==k and len(d["rows"])==p["rows"]
            return [(x[0],[d["dictionary"][i] for i in x[1:]]) for x in d["rows"]]
        aqfixtures={};aqstates={}
        for k in aqfields:
            if not aqhospital(k):continue
            family=k.split("-")[0];state=next(p["group"][8:] for p in aqpacks[family]["shards"].values() if p["dataset"]==k)
            rows=aqdecode(k,state);assert rows
            ccn=rows[0][1][aqfields[k].index("Facility ID")].strip().upper()
            aqfixtures.setdefault((state,ccn),[]).append(k);aqstates[k]=state
        assert sum(map(len,aqfixtures.values()))==11
        aqmaternal="supplemental-maternal-hospital";aqstate=aqstates[aqmaternal]
        aqccn=aqdecode(aqmaternal,aqstate)[0][1][aqfields[aqmaternal].index("Facility ID")].strip().upper()
        aqchecks=[]
        emroot=ROOT/"web/cms-qcor-emtala"
        emraw=(emroot/"manifest.json").read_bytes()
        assert hashlib.sha256(emraw).hexdigest()=="3f031da1b74a89b68b8c234f8833fe80f9010e4ed21cc60d96f2288778757713"
        emmanifest=json.loads(emraw);emfixtures={};emkeys=set();emcount=0
        for shard,pin in sorted(emmanifest["shards"].items()):
            raw=(emroot/"shards"/(shard+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==pin["sha256"]
            state=shard[:2]
            for ccn,record in json.loads(raw)["records"].items():
                rows=record["rows"];links=record["directory_sources"];f=(state,ccn,shard,record)
                emcount+=len(rows);emkeys.add((state,ccn))
                if len(links)==1 and len(rows)>25:emfixtures.setdefault("pagination",f)
                if not links:emfixtures.setdefault("unmatched",f)
                if len(links)>1:emfixtures.setdefault("ambiguous",f)
                if any(row[3]=="" for row in rows):emfixtures.setdefault("missing",f)
        assert set(emfixtures)=={"pagination","unmatched","ambiguous","missing"}
        assert emcount==11772 and len(emkeys)==2665 and all((st,"ZZZZZZ") not in emkeys for st in {k[0] for k in emkeys})
        emtala_checks=[]
        hptroot=ROOT/"web/cms-hpt-enforcement"
        hptraw=(hptroot/"manifest.json").read_bytes()
        assert hashlib.sha256(hptraw).hexdigest()=="75ca8a0f0a14998a4561424f10b9eb0c4cd24f2926bff39decf450ed9d545c2d"
        hptmanifest=json.loads(hptraw);hptstates={};hptfixtures={};hptcount=0
        for st,pin in sorted(hptmanifest["shards"].items()):
            raw=(hptroot/"shards"/(st+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==pin["sha256"]
            rows=json.loads(raw)["rows"];hptstates[st]=rows;hptcount+=len(rows)
            for row in rows:
                if len(row[13])==1:hptfixtures.setdefault("single",(st,row))
                if len(row[13])>1:hptfixtures.setdefault("multiple",(st,row))
                if not row[13]:hptfixtures.setdefault("none",(st,row))
                if row[11]=="ambiguous":hptfixtures.setdefault("date",(st,row))
                if any(c in row[3] for c in "\t\r\n"):hptfixtures.setdefault("whitespace",(st,row))
        assert hptcount==13355 and len(hptstates)==53 and set(hptfixtures)=={"single","multiple","none","date","whitespace"}
        hpt_checks=[]
        cmp_checks=[]
        cmp_root=ROOT/'web/cms-cmp-notice-index'
        assert hashlib.sha256((cmp_root/'manifest.json').read_bytes()).hexdigest()=='a974759ad71c5e64ea3a448a63a6ea8eda6ad37b40d66acfcbb8e608704ca302'
        cmp_raw=(cmp_root/'shards/notices.json').read_bytes()
        assert hashlib.sha256(cmp_raw).hexdigest()=='0d156629d19eda52b62117a0a89cf813bb8e7dd976a4e2eaeb7387d9ef55fa4d'
        cmp_rows=json.loads(cmp_raw)['rows']
        cmp_refs=[(row,j+1,ref) for row in cmp_rows for j,ref in enumerate(row[4])]
        assert len(cmp_rows)==28 and len(cmp_refs)==29 and sum(bool(x[2][2]) for x in cmp_refs)==17 and sum(x[2][3] is not None for x in cmp_refs)==1
        cmp_candidate=next(x[2][3] for x in cmp_refs if x[2][3] is not None)
        # Independently derive all exact HPT pointers from already hash-checked source shards.
        hpt_exact_edition=hptmanifest["source"]["source_sha256"]
        hpt_by_ordinal={r[0]:(st,r) for st,rows0 in hptstates.items() for r in rows0}
        assert len(hpt_by_ordinal)==13355
        def exact_hpt(st,r):
            return exact_hpt_action_href(st,r,hpt_exact_edition)
        cmp_exact={}
        for raw,j,ref in cmp_refs:
            if not ref[2]:continue
            assert len(ref[2])==1
            o=ref[2][0];st,row0=hpt_by_ordinal[o]
            assert row0[9]=="CMP Notice" and row0[10]==ref[0] and row0[11] in {"both_same","mdy_only"}
            assert " ".join(row0[3].split()).casefold()==" ".join(raw[1].split()).casefold()
            cmp_exact[o]=exact_hpt(st,row0)
        assert len(cmp_exact)==17 and hpt_by_ordinal[5753][0]=="TX" and hpt_by_ordinal[5753][1][2]=="25"
        hpt_brief_action=next(r for r in hptstates["AL"] if r[0]==9158)
        hpt_brief_case=[r for r in hptstates["AL"] if r[2]==hpt_brief_action[2]]
        assert [r[0] for r in hpt_brief_case]==[2806,5498,9158]
        assert hpt_brief_action[2]=="6938" and hpt_brief_action[10]=="2026-06-23"
        assert hpt_brief_action[13]==[["hospital","AL","014014"]]
        hpt_brief_exact=exact_hpt("AL",hpt_brief_action)
        hpt_exact_checks=[]

        extroot=ROOT/"web/cms-qcor-extension"
        extraw=(extroot/"manifest.json").read_bytes()
        assert hashlib.sha256(extraw).hexdigest()=="4f056c74aee5d710400dda02cff06c3350f48fa571c883431c9249439d09afe5"
        extmanifest=json.loads(extraw);extfixtures={}
        for sid,spec in extmanifest["sources"].items():
            for shard,pin in sorted(extmanifest["shards"].items(),key=lambda x:x[1]["bytes"]):
                if not shard.startswith(sid+"-"):continue
                raw=(extroot/"shards"/(shard+".json")).read_bytes()
                assert hashlib.sha256(raw).hexdigest()==pin["sha256"]
                for cc,rec in json.loads(raw)["records"].items():
                    if (not spec["directory_candidate_family"] or len(rec["directory_candidates"])==1) and rec["rows"]:
                        extfixtures[sid]=(cc,shard,rec);break
                if sid in extfixtures:break
        assert len(extfixtures)==10
        extension_qcor_checks=[]
        # ASC exact bookmarks use the unchanged reduced public FS-025 projection.
        asc_event_checks=[]
        asc_event_bucket="FS-025-00";asc_event_ccn="01C0001056";asc_event_date="2026-02-11"
        asc_event_name="1E316F-H1";asc_event_other="1E316F-L1"
        asc_event_edition="87be909585e91ce0c2bf97586944e79eb640fc338dab5b7d54b9bc8c93be9bbb"
        asc_event_blob=(extroot/"shards"/(asc_event_bucket+".json")).read_bytes()
        assert hashlib.sha256(asc_event_blob).hexdigest()==extmanifest["shards"][asc_event_bucket]["sha256"]
        asc_event_pack=json.loads(asc_event_blob)
        assert asc_event_pack["source_sha256"]==asc_event_edition
        asc_event_rows=asc_event_pack["records"][asc_event_ccn]["rows"]
        ase_expected=[r for r in asc_event_rows if r[1:3]==[asc_event_name,asc_event_date]]
        ase_other=[r for r in asc_event_rows if r[1:3]==[asc_event_other,asc_event_date]]
        assert len(asc_event_rows)==16 and [r[0] for r in ase_expected]==[388,389,390,391,392] and len(ase_other)==7
        ase_broad="#additional-regulatory?"+urlencode({"sid":"FS-025","ccn":asc_event_ccn})
        ase_exact=ase_broad+"&"+urlencode({"asc_event":asc_event_name,"asc_date":asc_event_date,"asc_pin":asc_event_edition})
        dialysis_exact_dossier_checks=[]
        pnroot=ROOT/"web/cms-public-certification-notices"
        pnraw=(pnroot/"manifest.json").read_bytes()
        assert hashlib.sha256(pnraw).hexdigest()=="ba5a4841dd413564b90a82e3d41377dd16b889e58a75dfcb7430803a47ee5b9a"
        pnmanifest=json.loads(pnraw)
        pnshard=(pnroot/"shards/notices.json").read_bytes()
        assert hashlib.sha256(pnshard).hexdigest()==pnmanifest["shards"]["notices"]["sha256"]=="7e380451a8ae0c2c4927656ba9aa95ea8e967b4c13ed85fe9c12b5f559a5cfbc"
        pnrows=json.loads(pnshard)["rows"]
        assert len(pnrows)==382 and sum(x[8] is not None for x in pnrows)==119 and sum(x[7] is None for x in pnrows)==48
        pncandidate=next(x[8] for x in pnrows if x[8] is not None)
        public_notice_checks=[]
        saved_notice_checks=[]
        oporoot=ROOT/"web/cms-qcor-opo"
        oporaw=(oporoot/"manifest.json").read_bytes()
        assert hashlib.sha256(oporaw).hexdigest()=="b72d9c8849219baeda87b2afeabc70f1ec2102e87d04e5398c75300844b6ec7a"
        opomanifest=json.loads(oporaw)
        oposhard=(oporoot/"shards/observations.json").read_bytes()
        assert hashlib.sha256(oposhard).hexdigest()==opomanifest["shards"]["observations"]["sha256"]=="b7213eccf433f5b797aa43ec6d8fbde4625010e951a05b7302dfa3c77f46fc31"
        oporows=json.loads(oposhard)["rows"]
        assert len(oporows)==917 and len({(x[1],x[2],x[3]) for x in oporows})==263 and len({x[1] for x in oporows})==58
        opokey=oporows[0][1]
        opoexpected=[x for x in oporows if x[1]==opokey]
        opo_checks=[]
        opo_timeline_checks=[]
        # Verify the CLIA candidate directly from all exact pinned state files.
        cliaroot=ROOT/"web/cms-qcor-clia"
        cliaraw=(cliaroot/"manifest.json").read_bytes()
        assert hashlib.sha256(cliaraw).hexdigest()=="805a4ef4baaadb6c48335a22717ba8a5813ed4d6d30e41f9ae59a4d8ab8b3cfb"
        cliam=json.loads(cliaraw);cliarows={}
        for st,pin in cliam["shards"].items():
            raw=(cliaroot/"shards"/(st+".json")).read_bytes()
            assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
            shard=json.loads(raw)
            assert shard["state"]==st and len(shard["rows"])==pin["rows"]
            cliarows[st]=shard["rows"]
        cliaall=sorted((r for rows in cliarows.values() for r in rows),key=lambda x:x[0])
        assert len(cliaall)==187643 and [r[0] for r in cliaall]==list(range(2,187645))
        cliaknown=next(x for x in cliarows["AK"] if x[8]=="clia_registry_candidate" and x[5]=="nonmemo_tag")
        cliaunmatched=next(x for x in cliaall if x[8]=="no_clia_registry_candidate")
        cliamismatch=next(x for x in cliaall if x[8]=="registry_state_mismatch")
        clia_checks=[]
        cahroot=ROOT/"web/cms-qcor-cah"
        cahraw=(cahroot/"manifest.json").read_bytes()
        assert hashlib.sha256(cahraw).hexdigest()=="ee1bbc91c01ead95af58838a1d6c4733fdbd0aff5e91e5662441618cd8a3dd38"
        cahmanifest=json.loads(cahraw);cahrows=[]
        for st,pin in cahmanifest["shards"].items():
            raw=(cahroot/"shards"/(st+".json")).read_bytes()
            assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
            rr=json.loads(raw)["rows"];assert len(rr)==pin["rows"]
            cahrows.extend(rr)
        assert len(cahrows)==56226 and len({x[0] for x in cahrows})==56226
        cahsort=lambda rows: sorted(rows,key=lambda x:(-int(x[3].replace("-","")),x[0]))
        cahknown=next(x for x in cahrows if x[12]=="one_exact_ccn_state_candidate" and x[6]=="complaint" and x[11]=="nonmemo_tag")
        cahunmatched=next(x for x in cahrows if x[12]=="no_ccn_candidate")
        cahunknown=next(x for x in cahrows if x[7]=="unqualified_literal")
        cah_checks=[]
        saved_survey_checks=[]


        certroot=ROOT/"web/cms-certification"
        certbytes=(certroot/"manifest.json").read_bytes()
        assert hashlib.sha256(certbytes).hexdigest()=="08f95d8bd09de10ec3ddadae458892e91ffa4c5952e40ad68f0aa780c851cb6d"
        certmanifest=json.loads(certbytes);certfixtures={};certdirs={}
        for shard,pin in sorted(certmanifest["shards"].items(),key=lambda x:x[1]["bytes"]):
            registry=shard.split("-")[0]
            if registry in certfixtures and (registry=="clia" or all(d in certdirs for d in (("hospital","rehabilitation","long-term-hospital") if registry=="qies" else ("nursing","dialysis","home-health","hospice")))):continue
            raw=(certroot/"shards"/(shard+".json")).read_bytes()
            assert hashlib.sha256(raw).hexdigest()==pin["sha256"]
            for key,rec in json.loads(raw)["records"].items():
                if registry not in certfixtures and (registry!="iqies" or rec["record"][-1]=="ambiguous"):
                    certfixtures[registry]=(key,shard,rec)
                if len(rec["directory_candidates"])==1:
                    d,st,*_=rec["directory_candidates"][0]
                    certdirs.setdefault(d,(registry,key,st,shard,rec))
        assert set(certfixtures)=={"qies","iqies","clia"} and set(certdirs)==set(certmanifest["directories"])
        # New hospice pack is delivered directly from the admitted immutable Blob release.
        # Standalone checkout has no private row mirror; restored and live gates must test it.
        hospice_present=args.live or (ROOT/"web/cms-qcor-hospice/manifest.json").is_file()
        def hospice_bytes(path):
            if args.live:
                with urlopen(BASE+"../web/cms-qcor-hospice/"+path,timeout=45) as r:return r.read()
            return (ROOT/"web/cms-qcor-hospice"/path).read_bytes()
        if hospice_present:
            raw=hospice_bytes("manifest.json")
            assert hashlib.sha256(raw).hexdigest()=="2c68f65cd425f22763d4ac5c652e702a12869124d00ca57058ac480e1dd895d3"
            hm=json.loads(raw);hfields=hm["source"]["fields"]
            assert len(hm["shards"])==54 and hm["summary"]["source_observations"]==78509 and len(hfields)==31
            hospice_state="AL";raw=hospice_bytes("shards/"+hospice_state+".json")
            assert hashlib.sha256(raw).hexdigest()==hm["shards"][hospice_state]["sha256"]
            hrows=json.loads(raw)["rows"]
            hlinked=next(x for x in hrows if x[28] and x[4] and x[23]=="nonmemo_tag")
            hccn=hlinked[4]
        # HHA is Blob-only, no row mirror. Full source assertions run in restored/live gates.
        hha_present=args.live or (ROOT/"web/cms-qcor-hha-factual/manifest.json").is_file()
        def hha_bytes(path):
            if args.live:
                try:
                    with urlopen(BASE+"../web/cms-qcor-hha-factual/"+path,timeout=45) as r:return r.read()
                except HTTPError as exc:
                    if re.fullmatch(r"manifest\.json|shards/[A-Z]{2}\.json",path):
                        print("HHA_HOSTED_EVIDENCE_HTTP",json.dumps({"path":path,"status":exc.code}),flush=True)
                    raise
            return (ROOT/"web/cms-qcor-hha-factual"/path).read_bytes()
        if hha_present:
            hha_m,hha_state,hha_rows,hha_linked,hha_unresolved,hha_unlinked=read_hha_browser_fixture(hha_bytes)
            hha_fields=hha_m["source"]["fields"]
            hha_ccn=hha_linked[4]
        def hha_csv(v):
            if v is None:return ""
            if isinstance(v,bool):return str(v).lower()
            s=str(v)
            return "'"+s if s.lstrip().startswith(("=","+","@","-")) else s
        certification_checks=[]
        survey_registry_checks=[]
        for width in widths:
            verify_organization_notice_journey(b,width)
            if (ROOT/'web/cms-qcor-opo/manifest.json').is_file():
                opo_timeline_checks.append(verify_opo_timeline(b,width,BASE,ROOT,OUT))
            qualified_notices=verify_hospital_notice_journey(b,width)
            if qualified_notices is not None:hospital_notice_timeline_checks.append(qualified_notices)
            ctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
            page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
            readiness_failures=[]
            page.on("requestfailed",lambda req:readiness_failures.append({"path":req.url.split("?")[0],"failure":req.failure}))
            page.on("response",lambda resp:readiness_failures.append({"path":resp.url.split("?")[0],"status":resp.status}) if resp.status>=400 else None)
            def national_qcor_failure(dataset, jurisdictions, start_failures, section):
                outcomes=national_qcor_request_failures(readiness_failures[start_failures:],BASE,jurisdictions,dataset)
                # Nonwaiting DOM read only; do not echo the URL, page text, or exception.
                try:
                    states=page.locator(section).evaluate_all("(els) => els.map(el => el.getAttribute('data-ready'))")
                    state=states[0] if len(states)==1 and states[0] in {"true","error","invalid","loading"} else "unknown"
                except Exception:
                    state="unknown"
                receipt={"dataset":dataset,"width":width,"admitted_shards":len(jurisdictions),
                         "section_state":state,"public_request_failures":outcomes}
                print("NATIONAL_QCOR_READINESS_FAILURE",json.dumps(receipt,sort_keys=True),flush=True)
                (OUT/f"{width}-{dataset}-national-request-failure.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf-8")
            def ready(view):
                try:
                    page.locator(f'main[data-ready="{view}"]').wait_for(timeout=30000)
                except Exception:
                    try:
                        print("PRODUCT_READINESS_FAILURE",json.dumps({"width":width,"view":view,"url":page.url,"ready":page.locator("main").get_attribute("data-ready",timeout=1000),"error":page.locator("main .error").all_text_contents(),"page_errors":errors[-10:],"request_failures":readiness_failures[-30:]}),flush=True)
                        page.screenshot(path=str(OUT/f"{width}-{view}-readiness-failure.png"),animations="disabled",timeout=5000)
                    except Exception as diagnostic_error:
                        print("PRODUCT_READINESS_DIAGNOSTIC_UNAVAILABLE",str(diagnostic_error),flush=True)
                    raise
                if not page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"):
                    page.screenshot(path=str(OUT/f"{width}-{view}-overflow.png"),animations="disabled")
                    geometry=page.evaluate("""() => ({width:innerWidth,scroll:document.documentElement.scrollWidth,offenders:[...document.querySelectorAll('main, main *')].map(e=>({tag:e.tagName,id:e.id,cls:typeof e.className==='string'?e.className:'',x:e.getBoundingClientRect().left,w:e.getBoundingClientRect().width,right:e.getBoundingClientRect().right,scroll:e.scrollWidth})).filter(e=>e.right>innerWidth+1&&e.w>0).slice(0,30)})""")
                    raise AssertionError(f"Document overflow at {width} / {view}: {geometry}")
                assert page.evaluate("""() => [...document.querySelectorAll("a[href]")].every(a=>new URL(a.href,location.href).origin===location.origin)"""),"External navigation link present in product"
                geometry=page.evaluate("""() => {
                    const w=document.documentElement.clientWidth;
                    const main=document.querySelector("main");
                    const footer=document.querySelector("footer");
                    const a=main.getBoundingClientRect(),b=footer.getBoundingClientRect();
                    const s=getComputedStyle(main);
                    const nav=document.querySelector("#primary");
                    const nr=nav.getBoundingClientRect();
                    const links=[...nav.querySelectorAll("a[href]")];
                    const bounds=links.map(link=>{
                        const r=link.getBoundingClientRect();
                        return {href:link.getAttribute("href"),left:r.left,right:r.right,top:r.top,bottom:r.bottom,width:r.width,height:r.height};
                    });
                    return {viewport:w,main_width:a.width,main_left:a.left,main_right:a.right,
                            primary_nav_links:bounds.length,primary_nav_client_width:nav.clientWidth,primary_nav_scroll_width:nav.scrollWidth,
                            primary_nav_clipped_links:bounds.filter(r=>r.width<=0||r.height<=0||r.left<Math.max(0,nr.left)-1||r.right>Math.min(w,nr.right)+1||r.top<nr.top-1||r.bottom>nr.bottom+1).map(r=>r.href),
                            primary_nav_min_link_height:Math.min(...bounds.map(r=>r.height)),
                            footer_width:b.width,footer_left:b.left,footer_right:b.right,
                            padding_left:parseFloat(s.paddingLeft),padding_right:parseFloat(s.paddingRight)};
                }""")
                assert abs(geometry["main_width"]-geometry["viewport"])<=1,geometry
                assert abs(geometry["footer_width"]-geometry["viewport"])<=1,geometry
                assert abs(geometry["main_left"])<=1 and abs(geometry["footer_left"])<=1,geometry
                assert abs(geometry["main_right"]-geometry["viewport"])<=1,geometry
                assert abs(geometry["footer_right"]-geometry["viewport"])<=1,geometry
                assert geometry["primary_nav_links"]==7,geometry
                assert geometry["primary_nav_scroll_width"]<=geometry["primary_nav_client_width"]+1,geometry
                assert not geometry["primary_nav_clipped_links"],geometry
                if width<=1379:
                    assert geometry["primary_nav_min_link_height"]>=43.5,geometry
                if width>=1920:
                    assert geometry["padding_left"]==48 and geometry["padding_right"]==48,geometry
                layout_checks.append({"width":width,"view":view,**geometry})
            def capture(view):
                page.screenshot(path=str(OUT/f"{width}-{view}.png"),animations="disabled")
            page.goto(BASE);ready("home")
            assert page.locator("#client-home").get_by_role("heading",name="Know the facility. Understand the evidence.").count()==1
            assert page.locator("#primary a[aria-current=page]").get_attribute("href")=="#home"
            assert page.locator(".client-task-grid a").count()==9
            capture("client-home")
            page.locator("#client-home input[name=q]").fill("030094")
            page.locator("#client-home").get_by_role("button",name="Find facilities").click();ready("directory")
            assert page.locator("tbody tr").count()>=1
            page.goto(BASE+"#inspections");ready("inspections")
            assert page.locator(".client-task-grid a").count()==(20 if '/FacilitySignal/product/' in BASE else 14)
            if '/FacilitySignal/product/' in BASE:
                assert page.locator(".client-task-grid a[href*='context=building-water']").count()==5
                assert page.locator(".client-task-grid a[href*='context=medical-water']").count()==1
            assert page.locator("a[href='#hha-regulatory']").count()==1
            assert page.locator("a[href='#hospice-regulatory']").count()==1
            assert page.locator("a[href='#clia-regulatory']").count()==1
            capture("client-inspections")
            if hospice_present:
                page.goto(BASE+"#hospice-regulatory?state="+hospice_state);ready("hospice-regulatory")
                history=page.locator("#hospice-regulatory-history")
                assert history.get_attribute("data-ready")=="true"
                result=history.locator("#hospice-results")
                assert result.get_attribute("data-rows")==str(len(hrows))
                capture("hospice-research")
                result.get_by_role("button",name=str(hrows[0][0]),exact=True).click()
                record=history.locator("#hospice-row-detail")
                assert record.get_attribute("data-ordinal")==str(hrows[0][0])
                assert record.locator("tbody tr").count()==31
                capture("hospice-finding")
                with page.expect_download() as dl:result.get_by_role("button",name="Export matching hospice observations",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:
                    reader=csv.reader(f);assert next(reader)==["source_id","source_sha256","source_period",*hfields];export=list(reader)
                def hospice_csv(v):
                    if v is None:return ""
                    if isinstance(v,bool):return str(v).lower()
                    s=str(v)
                    return "'"+s if s.lstrip().startswith(("=","+","@","-")) else s
                assert export==[[hm["source"]["source_id"],hm["source"]["source_sha256"],hm["source"]["report_period"],*[hospice_csv(v) for v in x]] for x in hrows]
                page.goto(BASE+"#hospice-regulatory?state="+hospice_state+"&q="+hccn);ready("hospice-regulatory")
                assert page.locator("#hospice-results").get_attribute("data-rows")==str(sum(hccn.upper() in [str(x[i]).upper() for i in (0,4,10,17) if x[i] is not None] for x in hrows))
                page.goto(BASE+"#facility?source=hospice&state="+hospice_state+"&ccn="+hccn);ready("facility")
                history=page.locator("#hospice-regulatory-history")
                assert history.get_attribute("data-ready")=="true"
                assert history.locator("#hospice-results").get_attribute("data-rows")==str(sum(x[28] and x[4]==hccn and x[1]==hospice_state for x in hrows))
                history.scroll_into_view_if_needed();capture("hospice-dossier")
                if width in (390,1440):
                    from urllib.parse import urlencode as hospice_encode
                    key0=dict(state="AK",ccn="021500",event="65912-H1",date="2025-03-13",reporter="State Agency",edition=hm["source"]["source_sha256"])
                    target=BASE+"#hospice-regulatory?"+hospice_encode(key0)
                    fixture_bytes=hospice_bytes("shards/AK.json");assert hashlib.sha256(fixture_bytes).hexdigest()==hm["shards"]["AK"]["sha256"]
                    fixture=json.loads(fixture_bytes)["rows"]
                    expected=[x for x in fixture if x[28] and x[11]=="qualified" and (x[4],x[10],x[9],x[6])==("021500","65912-H1","2025-03-13","State Agency")]
                    assert [x[0] for x in expected]==list(range(1785,1791))
                    page.goto(BASE+"#facility?source=hospice&state=AK&ccn=021500");ready("facility")
                    selected=page.locator("#hospice-regulatory-history[data-ready=true]")
                    assert selected.get_by_role("link",name="Open a recent hospice survey group",exact=True).count()==1
                    selected.get_by_role("link",name="Open reported hospice survey 65912-H1 dated 2025-03-13 by State Agency",exact=True).first.press("Enter");ready("hospice-regulatory")
                    assert page.url==target
                    exact=page.locator("#hospice-regulatory-history[data-ready=true]")
                    assert exact.get_by_role("heading",name="Exact reported hospice survey").count()==1
                    assert exact.locator("#hospice-results").get_attribute("data-rows")=="6"
                    assert exact.locator("#hospice-results tbody td:first-child").all_text_contents()==[str(x[0]) for x in expected]
                    assert exact.locator("#hospice-results tbody").get_by_text("Memo (not a deficiency citation)",exact=True).count()==2
                    with page.expect_download() as exact_dl:
                        exact.get_by_role("button",name="Export matching hospice observations",exact=True).click()
                    with open(exact_dl.value.path(),newline="",encoding="utf-8") as f:
                        reader=csv.reader(f);assert next(reader)==["source_id","source_sha256","source_period",*hfields]
                        assert list(reader)==[[hm["source"]["source_id"],hm["source"]["source_sha256"],hm["source"]["report_period"],*[hospice_csv(v) for v in x]] for x in expected]
                    exact.locator("#hospice-results .table-scroll").scroll_into_view_if_needed();capture("hospice-exact-reported-survey")
                    exact.get_by_role("link",name="Open linked hospice dossier",exact=True).press("Enter");ready("facility")
                    page.get_by_role("link",name="Back to research",exact=True).press("Enter");ready("hospice-regulatory");assert page.url==target
                    page.go_back();ready("facility");page.go_forward();ready("hospice-regulatory");assert page.url==target
                    for fault in (target+"&event=duplicate",BASE+"#hospice-regulatory?"+hospice_encode({**key0,"reporter":"CHAP"})):
                        page.goto(fault);ready("hospice-regulatory")
                        assert page.locator("#hospice-regulatory-history[data-ready=invalid]").count()==1
                        assert page.locator("#hospice-results").count()==0
                if width==1440:
                    page.goto(BASE+"#hospice-regulatory?state="+hospice_state+"&q=NO_MATCH_TEST");ready("hospice-regulatory")
                    assert page.locator("#hospice-results").get_attribute("data-rows")=="0"
                    assert page.get_by_role("button",name="Export matching hospice observations",exact=True).is_disabled()
                    page.route("**/web/cms-qcor-hospice/shards/"+hospice_state+".json?*",lambda route:route.fulfill(status=200,body="{}"))
                    page.goto(BASE+"#hospice-regulatory?state="+hospice_state);page.reload();ready("hospice-regulatory")
                    assert page.locator("#hospice-regulatory-history").get_attribute("data-ready")=="error"
                    page.unroute("**/web/cms-qcor-hospice/shards/"+hospice_state+".json?*")
                    start_failures=len(readiness_failures)
                    try:
                        page.goto(BASE+"#hospice-regulatory?state=all");ready("hospice-regulatory")
                        assert page.locator("#hospice-regulatory-history").get_attribute("data-ready")=="true", "National hospice did not verify all admitted sources"
                        assert page.locator("#hospice-results").get_attribute("data-rows")=="78509"
                    except Exception:
                        national_qcor_failure("hospice",hm["shards"],start_failures,"#hospice-regulatory-history")
                        raise
                    capture("hospice-national")
            else:
                page.goto(BASE+"#hospice-regulatory?state=AL");ready("hospice-regulatory")
                assert page.locator("#hospice-regulatory-history").get_attribute("data-ready")=="error"
            if hha_present:
                page.goto(BASE+"#hha-regulatory?state="+hha_state);ready("hha-regulatory")
                hha_history=page.locator("#hha-regulatory-history")
                assert hha_history.get_attribute("data-ready")=="true"
                hha_result=hha_history.locator("#hha-results")
                assert hha_result.get_attribute("data-rows")==str(len(hha_rows))
                capture("hha-research")
                hha_result.get_by_role("button",name=str(hha_rows[0][0]),exact=True).click()
                hha_detail=hha_history.locator("#hha-row-detail")
                assert hha_detail.get_attribute("data-ordinal")==str(hha_rows[0][0])
                assert hha_detail.locator("tbody tr").count()==30
                for i,v in enumerate(hha_rows[0]):
                    expected="Not reported" if v is None or v=="" else str(v).lower() if isinstance(v,bool) else str(v)
                    assert hha_detail.locator("tbody tr").nth(i).locator("td").nth(1).inner_text().split()==expected.split()
                capture("hha-finding")
                with page.expect_download() as hha_dl:hha_result.get_by_role("button",name="Export matching home health observations",exact=True).click()
                with open(hha_dl.value.path(),newline="",encoding="utf-8") as f:
                    hha_reader=csv.reader(f);assert next(hha_reader)==["source_id","source_sha256","source_period",*hha_fields];hha_export=list(hha_reader)
                assert hha_export==[[hha_m["source"]["source_id"],hha_m["source"]["source_sha256"],hha_m["source"]["report_period"],*[hha_csv(v) for v in x]] for x in hha_rows]
                page.goto(BASE+"#hha-regulatory?state="+hha_state+"&q="+hha_ccn);ready("hha-regulatory")
                assert page.locator("#hha-results").get_attribute("data-rows")==str(sum(hha_ccn.upper() in [str(x[i]).upper() for i in (0,4,10,12) if x[i] is not None] for x in hha_rows))
                page.goto(BASE+"#hha-regulatory?state="+hha_state+"&q="+str(hha_unresolved[0]));ready("hha-regulatory")
                assert page.locator("#hha-results tbody").get_by_text("Finding type unresolved",exact=True).count()>=1
                page.goto(BASE+"#hha-regulatory?state="+hha_state+"&q="+str(hha_unlinked[0]));ready("hha-regulatory")
                assert page.locator("#hha-results tbody a[href^='#facility']").count()==0
                page.goto(BASE+"#facility?source=home-health&state="+hha_state+"&ccn="+hha_ccn);ready("facility")
                hha_history=page.locator("#hha-regulatory-history")
                assert hha_history.get_attribute("data-ready")=="true"
                hha_expected=[x for x in hha_rows if x[27] and x[4]==hha_ccn and x[1]==hha_state]
                assert hha_history.locator("#hha-results").get_attribute("data-rows")==str(len(hha_expected))
                hha_summary=page.locator("#client-facility-summary[data-ready=true]")
                assert hha_summary.locator("[data-metric=hha-tag-rows] strong").inner_text()==f"{sum(x[24]=='nonmemo_tag' for x in hha_expected):,}"
                assert hha_summary.locator("[data-metric=hha-unresolved-rows] strong").inner_text()==f"{sum(x[24]=='unresolved_tag_kind' for x in hha_expected):,}"
                with page.expect_download() as hha_dl:hha_history.get_by_role("button",name="Export matching home health observations",exact=True).click()
                with open(hha_dl.value.path(),newline="",encoding="utf-8") as f:
                    hha_reader=csv.reader(f);assert next(hha_reader)==["source_id","source_sha256","source_period",*hha_fields];hha_export=list(hha_reader)
                assert hha_export==[[hha_m["source"]["source_id"],hha_m["source"]["source_sha256"],hha_m["source"]["report_period"],*[hha_csv(v) for v in x]] for x in hha_expected]
                hha_history.scroll_into_view_if_needed();capture("hha-dossier")
                if width in (390,1440):
                    from urllib.parse import urlencode as hha_encode
                    hha_latest=max((x for x in hha_expected if x[11]=="qualified" and x[10]),key=lambda x:x[9])
                    hha_key=dict(state=hha_state,ccn=hha_ccn,event=hha_latest[10],date=hha_latest[9],reporter=hha_latest[6],edition=hha_m["source"]["source_sha256"])
                    hha_exact_url=BASE+"#hha-regulatory?"+hha_encode(hha_key)
                    hha_exact_rows=[x for x in hha_expected if x[11]=="qualified" and (x[10],x[9],x[6])==(hha_latest[10],hha_latest[9],hha_latest[6])]
                    hha_history.get_by_role("link",name="Open a recent home health survey group",exact=True).press("Enter")
                    ready("hha-regulatory")
                    assert page.url==hha_exact_url
                    hha_exact=page.locator("#hha-regulatory-history[data-ready=true]")
                    assert hha_exact.get_by_role("heading",name="Exact reported home health survey").count()==1
                    assert hha_exact.locator("#hha-results").get_attribute("data-rows")==str(len(hha_exact_rows))
                    assert hha_exact.locator("#hha-results tbody td:first-child").all_text_contents()==[str(x[0]) for x in hha_exact_rows[:25]]
                    with page.expect_download() as hha_exact_dl:
                        hha_exact.get_by_role("button",name="Export matching home health observations",exact=True).click()
                    with open(hha_exact_dl.value.path(),newline="",encoding="utf-8") as f:
                        hha_reader=csv.reader(f)
                        assert next(hha_reader)==["source_id","source_sha256","source_period",*hha_fields]
                        assert list(hha_reader)==[[hha_m["source"]["source_id"],hha_m["source"]["source_sha256"],hha_m["source"]["report_period"],*[hha_csv(v) for v in x]] for x in hha_exact_rows]
                    hha_exact.locator("#hha-results .table-scroll").scroll_into_view_if_needed()
                    capture("hha-exact-reported-survey")
                    hha_exact.get_by_role("link",name="Open linked home health dossier",exact=True).press("Enter")
                    ready("facility")
                    page.get_by_role("link",name="Back to research",exact=True).press("Enter")
                    ready("hha-regulatory")
                    assert page.url==hha_exact_url
                    page.go_back();ready("facility")
                    page.go_forward();ready("hha-regulatory")
                    assert page.url==hha_exact_url
                    wrong_edition={**hha_key,"edition":"0"*64}
                    for bad in (hha_exact_url+"&event=duplicate",BASE+"#hha-regulatory?"+hha_encode(wrong_edition)):
                        page.goto(bad);ready("hha-regulatory")
                        assert page.locator("#hha-regulatory-history[data-ready=invalid]").count()==1
                        assert page.locator("#hha-results").count()==0
                if width in (390,768,1024,1440) and hospice_present:
                    # Exact published survey-to-registry ordinal checks, not a new name or address join.
                    fixtures=[
                        ("hha-regulatory","MI","239074","63897-H1","2024-08-01","State Agency",hha_m,hha_bytes,28,29,"iqies_hha_registry_candidate",40378),
                        ("hospice-regulatory","AK","021500","65912-H1","2025-03-13","State Agency",hm,hospice_bytes,29,30,"iqies_hospice_registry_candidate",3159),
                    ]
                    for view,st,cc,event,date,authority,manifest,member,aidx,oidx,assoc,ordinal in fixtures:
                        raw=member("shards/"+st+".json")
                        assert hashlib.sha256(raw).hexdigest()==manifest["shards"][st]["sha256"]
                        rows=[r for r in json.loads(raw)["rows"] if (r[1],r[4],r[9],r[10],r[6])==(st,cc,date,event,authority)]
                        assert rows and all(r[aidx]==assoc and r[oidx]==ordinal for r in rows)
                        args0=dict(state=st,ccn=cc,event=event,date=date,reporter=authority,edition=manifest["source"]["source_sha256"])
                        origin="#"+view+"?"+urlencode(args0)
                        page.goto(BASE+origin);ready(view)
                        sr=page.locator("#survey-registry-link[data-ready=true]");sr.wait_for()
                        assert sr.get_by_text(str(ordinal),exact=True).count()==1
                        assert sr.get_by_text("2026-07-01/2026-09-30",exact=True).count()==1
                        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                        sr.scroll_into_view_if_needed();capture(view+"-matched-registry-link")
                        sr.get_by_role("link",name="Open matched historical iQIES record",exact=True).press("Enter")
                        ready("certification-registry")
                        registry=page.locator("#certification-history[data-ready=true]")
                        assert registry.locator("#certification-results tbody").first.get_by_text(str(ordinal),exact=True).count()==1
                        ret=registry.get_by_role("link",name="Return to exact reported survey",exact=True)
                        ret.wait_for();assert ret.get_attribute("href")==origin
                        ret.scroll_into_view_if_needed();capture(view+"-matched-survey-return")
                        ret.press("Enter");ready(view);assert page.url==BASE+origin
                        page.go_back();ready("certification-registry");ret.wait_for()
                        page.go_forward();ready(view);assert page.url==BASE+origin
                        stale_return_checked=width in (390,1440)
                        if stale_return_checked:
                            stale="#"+view+"?"+urlencode({**args0,"edition":"0"*64})
                            page.goto(BASE+"#certification-registry?"+urlencode({"registry":"iqies","key":cc,"return":stale}))
                            ready("certification-registry")
                            assert registry.locator("#certification-results").count()==1 and ret.count()==0
                        survey_registry_checks.append({"width":width,"survey_program":view,"source_registry_ordinal":ordinal,"same_edition_return":True,"stale_return_refused":stale_return_checked})
                if width==1440:
                    page.goto(BASE+"#hha-regulatory?state="+hha_state+"&q=NO_MATCH_TEST");ready("hha-regulatory")
                    assert page.locator("#hha-results").get_attribute("data-rows")=="0"
                    assert page.get_by_role("button",name="Export matching home health observations",exact=True).is_disabled()
                if width in (390,1440):
                    page.route("**/web/cms-qcor-hha-factual/shards/"+hha_state+".json?*",lambda route:route.fulfill(status=200,body="{}"))
                    page.goto(BASE+"#hha-regulatory?state="+hha_state);page.reload();ready("hha-regulatory")
                    assert page.locator("#hha-regulatory-history").get_attribute("data-ready")=="error"
                    assert page.locator("#hha-results").count()==0
                    retry_action=page.get_by_role("button",name="Retry home health verification",exact=True)
                    retry_action.scroll_into_view_if_needed();capture("hha-verification-error")
                    page.unroute("**/web/cms-qcor-hha-factual/shards/"+hha_state+".json?*")
                    retry_url=page.url
                    retry_action.click()
                    retry_scope=f'#hha-regulatory-history[data-jurisdiction="{hha_state}"]'
                    page.locator(retry_scope+'[data-ready="true"], '+retry_scope+'[data-ready="error"]').wait_for(timeout=30000)
                    assert page.locator(retry_scope).get_attribute("data-ready")=="true","HHA state did not recover after valid pinned bytes were restored"
                    assert page.url==retry_url and page.locator("#hha-results").get_attribute("data-rows")==str(len(hha_rows))
                    assert page.get_by_role("button",name="Retry home health verification",exact=True).count()==0
                    page.locator("#hha-results").scroll_into_view_if_needed()
                    capture("hha-verification-recovered")
                if width==1440:
                    start_failures=len(readiness_failures)
                    national_scope='#hha-regulatory-history[data-jurisdiction="all"]'
                    try:
                        page.goto(BASE+"#hha-regulatory?state=all")
                        page.locator(national_scope+'[data-ready="true"], '+national_scope+'[data-ready="error"]').wait_for(timeout=120000)
                        assert page.locator(national_scope).get_attribute("data-ready")=="true","National HHA returned an explicit source verification error"
                        ready("hha-regulatory")
                        assert page.locator("#hha-results").get_attribute("data-rows")=="134770"
                    except Exception:
                        national_qcor_failure("hha",hha_m["shards"],start_failures,national_scope)
                        raise
                    capture("hha-national")
            else:
                page.goto(BASE+"#hha-regulatory?state=AL");ready("hha-regulatory")
                assert page.locator("#hha-regulatory-history").get_attribute("data-ready")=="error"
            page.goto(BASE+"#markets");ready("markets")
            assert page.locator("a[href='#capacity']").count()==1
            capture("client-markets")
            page.goto(BASE+"#capacity?source=nursing&state=AZ&reported=known");ready("capacity")
            source=json.loads((ROOT/"web/public-directory/nursing.json").read_text())
            known=[r for r in source["records"] if r["state"]=="AZ" and str(r.get("capacity","")).strip().isdigit()]
            cs=page.locator("#client-capacity-summary")
            assert cs.locator(".facts div").filter(has_text="With numeric capacity").locator("dd").inner_text()==f"{len(known):,}"
            assert cs.locator(".facts div").filter(has_text="Total reported certified beds").locator("dd").inner_text()==f"{sum(int(r['capacity']) for r in known):,}"
            capture("client-capacity")
            page.goto(BASE+"#landscape");ready("landscape")
            assert page.get_by_text("48,004",exact=True).count()==2
            assert page.locator("svg.map path").count()==56
            assert page.locator(".metrics").get_by_text("Historical nursing citation rows",exact=True).count()==0
            assert page.locator(".metrics").get_by_text("Provider categories",exact=True).count()==1
            coverage=page.locator("#research-coverage")
            assert coverage.get_by_role("heading",name="Research datasets in FacilitySignal",exact=True).count()==1
            expected_coverage={
                "Research hospital quality ratings":5435,"Hospital patient experience":512209,
                "Health deficiency citations":418682,"Fire safety citations":200387,
                "Survey dates":148956,"Survey summaries":43931,"Penalty records":15007,
                "Hospital QCOR surveys and tags":284391,"Additional QCOR source families":628073,
                "Critical access hospital surveys":56226,"EMTALA survey observations":11772,
                "Hospital price transparency actions":13355,"OPO surveys":917,"CLIA laboratory surveys":187643,
                "Civil monetary penalty notice index":28,"QIES registry":13598,
                "iQIES registry":100334,"CLIA laboratory registry":686058,"Public certification notices":382,
                "Browse home health data":12409,"Browse hospice data":5790,"Browse dialysis data":2194,
                "Browse hospital reports":3561,"Browse nursing reports":13408,"Browse county ratings":3232,
            }
            expected_coverage.update({
                "Complications and deaths — Hospital measures":95740,
                "Complications and deaths — National benchmark":20,
                "Complications and deaths — State benchmark":1120,
                "Outpatient imaging efficiency — Hospital measures":9246,
                "Outpatient imaging efficiency — National benchmark":2,
                "Outpatient imaging efficiency — State benchmark":112,
                "Healthcare-associated infections — Hospital measures":172332,
                "Healthcare-associated infections — National benchmark":6,
                "Healthcare-associated infections — State benchmark":1008,
                "Timely and effective care — Hospital measures":161313,
                "Timely and effective care — National benchmark":57,
                "Timely and effective care — State benchmark":2408,
                "Unplanned hospital visits — Hospital measures":67018,
                "Unplanned hospital visits — National benchmark":14,
                "Unplanned hospital visits — State benchmark":784,
                "State patient-experience benchmarks":4704,"National patient-experience benchmarks":84,
                "CMS measure dates":178,"CMS footnote definitions":32,"Browse organizations":612,
                "Browse source register":181,"Browse regulatory evidence":14686,
            })
            expected_coverage.update({"Hospital outpatient departments — Facility measures":92460,"Hospital outpatient departments — State benchmark":840,"Hospital outpatient departments — National benchmark":15,"Ambulatory surgical centers — Facility measures":169700,"Ambulatory surgical centers — State benchmark":840,"Ambulatory surgical centers — National benchmark":15})
            expected_coverage.update({paylabels[k]:v["rows"] for k,v in paym["summary"].items()})
            expected_coverage.update({aqlabels[k]:count for k,count in aqcounts.items()})
            expected_coverage.update({clabels[k]:len(rows) for k,rows in crows.items()})
            expected_coverage.update({final_labels[k]:len(rows) for k,rows in final_rows.items()})
            for label,count in expected_coverage.items():
                tile=coverage.get_by_role("link",name=label,exact=True).locator("xpath=../..")
                assert tile.locator("dd strong").inner_text()==f"{count:,}",label
                assert tile.get_by_role("link").get_attribute("href").startswith("#"),label
            capture("landscape")
            expected_columns=3 if width>=1440 else 2 if width>=1000 else 1
            assert coverage.locator(":scope > .dossier-grid").evaluate("(e) => getComputedStyle(e).gridTemplateColumns.split(' ').length")==expected_columns
            assert coverage.locator(":scope > .dossier-grid > .panel").count()==14
            assert coverage.locator("a").count()==106
            for label,present,count,href in (("Hospice surveys",hospice_present,78509,"#hospice-regulatory"),("Home health surveys",hha_present,134770,"#hha-regulatory")):
                tile=coverage.get_by_role("link",name=label,exact=True).locator("xpath=../..")
                assert tile.locator("dd strong").inner_text()==(f"{count:,}" if present else "Manifest unavailable"),label
                assert tile.get_by_role("link").get_attribute("href")==href,label
            assert coverage.locator(".clinical-coverage-family").count()==5
            assert coverage.locator(".clinical-coverage-family .facts>div").count()==15
            assert coverage.locator(".clinical-coverage-family a[aria-label]").count()==15
            assert coverage.locator(".facts dd strong").first.evaluate("(e) => parseFloat(getComputedStyle(e).fontSize)")>=18
            coverage.screenshot(path=str(OUT/f"{width}-landscape-research-coverage-full.png"),animations="disabled")
            coverage.scroll_into_view_if_needed();capture("landscape-research-coverage")
            page.locator(".map-panel").scroll_into_view_if_needed();capture("atlas")
            page.locator('select[name=state]').select_option("AZ");ready("landscape")
            assert page.locator(".map-side .count").inner_text()=="810"
            page.get_by_role("link",name="Investigate AZ").click();ready("directory")
            assert page.get_by_text("810 matching source records").count()==1
            page.locator('select[name=source]').select_option("hospital")
            page.get_by_role("button",name="Search",exact=True).click();ready("directory")
            assert page.get_by_text("108 matching source records").count()==1
            capture("directory")
            # Exact rich directory exports preserve existing selected CSV and page/filter scopes.
            directory_source=json.loads((ROOT/"web/public-directory/hospital.json").read_text())
            directory_digest=hashlib.sha256((ROOT/"web/public-directory/hospital.json").read_bytes()).hexdigest()
            az_rows={r["ccn"]:r for r in directory_source["records"] if r["state"]=="AZ"}
            def directory_download(label):
                with page.expect_download() as directory_dl:
                    page.get_by_role("button",name=label,exact=True).click()
                with open(directory_dl.value.path(),newline="",encoding="utf-8") as f:
                    return list(csv.DictReader(f))
            def directory_safe(v):
                s="" if v is None else str(v)
                return "'"+s if s.lstrip().startswith(("=","+","@","-")) else s
            def displayed_directory_ccns():
                return page.locator("tbody a").evaluate_all("(links)=>links.map(a=>new URLSearchParams(a.hash.split('?')[1]).get('ccn'))")
            rich=directory_download("Export matching directory evidence")
            assert len(rich)==108 and {r["ccn"] for r in rich}==set(az_rows)
            assert set(rich[0])==set("source release ccn state name address city zip capacity_source_literal reported_capacity capacity_unit capacity_evidence dataset_id directory_sha256 institutional_filter_field institutional_filter_value institutional_evidence institutional_source_sha256 historical_fire_rows fire_source_release fire_payload_sha256 historical_health_rows health_source_release health_payload_sha256".split())
            for r in rich:
                original=az_rows[r["ccn"]]
                assert all(r[k]==directory_safe(original.get(k)) for k in ("ccn","state","name","address","city","zip"))
                assert [r[k] for k in ("source","release","dataset_id","directory_sha256","capacity_evidence","institutional_evidence")]==["hospital",directory_source["release"],"xubh-q36u",directory_digest,"not_applicable","not_evaluated"]
                assert all(r[k]=="" for k in ("capacity_source_literal","reported_capacity","capacity_unit","institutional_filter_field","institutional_filter_value","institutional_source_sha256","historical_fire_rows","fire_source_release","fire_payload_sha256","historical_health_rows","health_source_release","health_payload_sha256"))
            first_page=directory_download("Export current page evidence")
            assert [r["ccn"] for r in first_page]==displayed_directory_ccns()
            assert first_page==rich[:25]
            page.locator("tbody input[type=checkbox]").first.check()
            original_selected=directory_download("Export selected")
            assert len(original_selected)==1 and list(original_selected[0])==["source","release","ccn","state","name","city","zip","reported_capacity","capacity_unit"]
            assert original_selected[0]["ccn"]==first_page[0]["ccn"]
            page.get_by_role("link",name="Next",exact=True).click();ready("directory")
            second_page=directory_download("Export current page evidence")
            assert second_page==rich[25:50] and [r["ccn"] for r in second_page]==displayed_directory_ccns()
            capture("directory-export-page-two")
            # Directory selection is page-scoped; comparison uses existing exact v1 storage.
            selection_store="facilitysignal.public.portfolio.v1"
            prior_storage=page.evaluate("(k)=>localStorage.getItem(k)",selection_store)
            prior_hash=page.evaluate("location.hash")
            compare_button=page.get_by_role("button",name="Save & compare",exact=True)
            checks=page.locator("tbody input[type=checkbox]")
            assert compare_button.is_disabled()
            page.get_by_role("button",name="Select page",exact=True).click()
            assert page.locator("tbody input[type=checkbox]:checked").count()==25 and compare_button.is_disabled()
            page.get_by_role("button",name="Clear selection",exact=True).click()
            assert page.locator("tbody input[type=checkbox]:checked").count()==0 and compare_button.is_disabled()
            checks.nth(0).check()
            assert compare_button.is_disabled()
            checks.nth(1).check()
            assert compare_button.is_enabled()
            capture("directory-selection-two")
            compare_button.click();ready("compare")
            expected_keys=["hospital:AZ:"+r["ccn"] for r in second_page[:2]]
            assert page.evaluate("new URLSearchParams(location.hash.split('?')[1]).get('records')")== "|".join(expected_keys)
            stored=page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))",selection_store)
            previous=json.loads(prior_storage) if prior_storage else []
            previous_keys={":".join([r["source"],r["state"],r["ccn"]]) for r in previous}
            assert {":".join([r["source"],r["state"],r["ccn"]]) for r in stored}==previous_keys|set(expected_keys)
            assert all(set(r)=={"source","state","ccn","name","release"} for r in stored)
            back=page.get_by_role("link",name="Back to directory results",exact=True)
            assert back.get_attribute("href")==prior_hash
            capture("directory-selection-comparison")
            back.click();ready("directory")
            assert page.evaluate("location.hash")==prior_hash
            assert displayed_directory_ccns()==[r["ccn"] for r in second_page]
            assert page.locator("tbody input[type=checkbox]:checked").count()==0
            page.evaluate("([k,v])=>v===null?localStorage.removeItem(k):localStorage.setItem(k,v)",[selection_store,prior_storage])
            page.goto(BASE+"#directory?source=hospital&q=NO_MATCH_TEST_987654321");ready("directory")
            assert page.get_by_role("button",name="Export matching directory evidence",exact=True).is_disabled()
            assert page.get_by_role("button",name="Export current page evidence",exact=True).is_disabled()
            capture("directory-export-empty")
            # Bounded legacy advanced bookmark import; canonical defaults and root remain unchanged.
            page.goto(BASE+"#advanced?source=long-term-hospital&q=022001")
            page.wait_for_function("location.hash.startsWith('#directory?')")
            ready("directory")
            assert page.locator('select[name=field]').input_value()=="name"
            assert page.get_by_role("heading",name="0 matching source records",exact=True).count()==1
            page.goto(BASE+"#advanced?source=long-term-hospital&field=id&q=022001&run=1")
            page.wait_for_function("location.hash.startsWith('#directory?')")
            ready("directory")
            assert displayed_directory_ccns()==["022001"]
            assert [r["ccn"] for r in directory_download("Export current page evidence")]==["022001"]
            page.goto(BASE+"#advanced?source=rehabilitation&page=2")
            page.wait_for_function("location.hash.startsWith('#directory?')")
            ready("directory")
            assert page.get_by_role("heading",name="1,222 matching source records",exact=True).count()==1
            assert page.locator(".page-count").inner_text()=="Showing 26–50 of 1,222"
            imported=page.evaluate("location.hash")
            imported_ccns=displayed_directory_ccns()
            assert len(imported_ccns)==25
            assert [r["ccn"] for r in directory_download("Export current page evidence")]==imported_ccns
            page.locator(".table-scroll").first.scroll_into_view_if_needed();capture("directory-legacy-bookmark")
            page.reload();ready("directory")
            assert page.evaluate("location.hash")==imported and displayed_directory_ccns()==imported_ccns
            page.get_by_role("link",name="Next",exact=True).click();ready("directory")
            assert page.locator(".page-count").inner_text()=="Showing 51–75 of 1,222"
            page.goto(BASE+"#directory?source=long-term-hospital&q=022001");ready("directory")
            assert displayed_directory_ccns()==["022001"]
            if width==1440:
                for fragment in ("source=all", "source=long-term-hospital&page=14", "source=rehabilitation&min=1", "source=rehabilitation&field=any", "source=rehabilitation&source=long-term-hospital", "source=nursing&min_fire_rows=1", "source=hospice&min_hospice_zip_count=96"):
                    page.goto(BASE+"#advanced?"+fragment);ready("error")
                    assert page.evaluate("location.hash")=="#advanced?"+fragment
                    assert page.get_by_text("This legacy bookmark is outside the qualified import scope; use the existing legacy application.").count()==1
            # Bounded nursing fire import: compare actual legacy page CSV with canonical exact ordered identities.
            fire_path=ROOT/"web/public-directory/nursing-fire.json"
            fire_doc=json.loads(fire_path.read_text())
            fire_digest=hashlib.sha256(fire_path.read_bytes()).hexdigest()
            assert fire_digest=="60365b05b5241c289049eaea04c39cecce53ee6aebbfb719b5577a315bdba0f0"
            fire_expected={(r["state"],r["ccn"]):r["citation_rows"] for r in fire_doc["records"] if r["state"]=="NY" and r["citation_rows"]>=10}
            assert len(fire_expected)==426
            fire_fragment="source=nursing&state=NY&min_fire_rows=10&page=2"
            page.goto(BASE.replace("/product/","/")+"#advanced?"+fire_fragment)
            page.locator('.advanced-status[data-total="426"][data-complete="true"]').wait_for(timeout=30000)
            with page.expect_download() as legacy_fire_dl:
                page.get_by_role("button",name="Export current page (CSV)",exact=True).click()
            with open(legacy_fire_dl.value.path(),newline="",encoding="utf-8") as f:
                legacy_fire_page=list(csv.DictReader(f))
            assert len(legacy_fire_page)==25
            page.goto(BASE+"#advanced?"+fire_fragment)
            page.wait_for_url(lambda url: url.partition("#")[2].startswith("directory?"))
            ready("directory")
            assert page.get_by_role("heading",name="426 matching source records",exact=True).count()==1
            assert page.locator('input[name=fire]').input_value()=="10"
            assert page.locator(".page-count").inner_text()=="Showing 26–50 of 426"
            fire_hash=page.evaluate("location.hash")
            fire_page=directory_download("Export current page evidence")
            assert [(r["source"],r["state"],r["ccn"],r["release"]) for r in fire_page]==[(r["source"],r["state"],r["ccn"],r["release"]) for r in legacy_fire_page]
            assert [r["ccn"] for r in fire_page]==displayed_directory_ccns()
            fire_all=directory_download("Export matching directory evidence")
            assert len(fire_all)==426 and {(r["state"],r["ccn"]):int(r["historical_fire_rows"]) for r in fire_all}==fire_expected
            assert all(r["fire_source_release"]==fire_doc["release"] and r["fire_payload_sha256"]==fire_digest for r in fire_all)
            assert fire_page==fire_all[25:50]
            assert page.locator("tbody a").first.evaluate("(a)=>new URLSearchParams(a.hash.split('?')[1]).get('return')")==fire_hash
            page.locator(".table-scroll").first.scroll_into_view_if_needed();capture("directory-legacy-nursing-fire-bookmark")
            page.reload();ready("directory")
            assert page.evaluate("location.hash")==fire_hash and directory_download("Export current page evidence")==fire_page
            page.get_by_role("link",name="Next",exact=True).click();ready("directory")
            assert directory_download("Export current page evidence")==fire_all[50:75]
            if width==1440:
                page.goto(BASE+"#advanced?source=nursing&state=PA&min_fire_rows=25")
                page.wait_for_url(lambda url: url.partition("#")[2].startswith("directory?"));ready("directory")
                assert page.get_by_role("heading",name="69 matching source records",exact=True).count()==1
                page.goto(BASE+"#advanced?source=nursing&state=NY&min_fire_rows=98")
                page.wait_for_url(lambda url: url.partition("#")[2].startswith("directory?"));ready("directory")
                assert page.get_by_role("heading",name="0 matching source records",exact=True).count()==1
                for fragment in ("source=nursing&state=NY&min_fire_rows=0","source=nursing&state=AZ&min_fire_rows=10","source=nursing&state=NY&min_fire_rows=10&page=19","source=rehabilitation&min_fire_rows=10","source=nursing&state=NY&min_fire_rows=10&min_fire_rows=25"):
                    page.goto(BASE+"#advanced?"+fragment);ready("error")
                    assert page.evaluate("location.hash")=="#advanced?"+fragment
                page.route("**/web/public-directory/nursing-fire.json?*",lambda route:route.fulfill(status=200,body="{}"))
                page.goto(BASE+"#advanced?"+fire_fragment)
                page.reload()
                ready("error")
                assert page.get_by_text("Source edition changed; requalification required",exact=True).count()==1
                assert page.evaluate("location.hash")=="#advanced?"+fire_fragment
                page.unroute("**/web/public-directory/nursing-fire.json?*")
                page.reload();page.wait_for_url(lambda url: url.partition("#")[2].startswith("directory?"));ready("directory")
            # Existing admitted hospice ZIP source, used natively in the directory.
            hospice_zip_path=ROOT/"web/hospice-service-zip-counts.json"
            hospice_zip_doc=json.loads(hospice_zip_path.read_text())
            hospice_zip_expected={ccn:count for ccn,count in hospice_zip_doc["records"].items() if count>=96}
            assert len(hospice_zip_expected)==578
            page.goto(BASE+"#directory?source=hospice&min_hospice_zip_count=96");ready("directory")
            assert page.get_by_role("heading",name="578 matching source records",exact=True).count()==1
            assert page.locator('input[name=min_hospice_zip_count]').input_value()=="96"
            # Preserve the original accessible-column assertion, but retain concrete DOM
            # and viewport evidence on failure to distinguish role resolution from rendering.
            zip_header_label="Matched historical ZIP count"
            zip_role_count=page.get_by_role("columnheader",name=zip_header_label,exact=True).count()
            zip_table_diagnostic=page.locator("main .table-scroll table").evaluate_all("""tables => tables.map(t => ({
                headers:[...t.querySelectorAll('thead th')].map(h=>({text:h.textContent,scope:h.getAttribute('scope'),role:h.getAttribute('role'),display:getComputedStyle(h).display,visibility:getComputedStyle(h).visibility,rect:h.getBoundingClientRect().toJSON()})),
                bodyRows:t.querySelectorAll('tbody tr').length,
                firstRow:[...t.querySelectorAll('tbody tr:first-child td')].map(c=>c.textContent)
            }))""")
            zip_matching_tables=[t for t in zip_table_diagnostic if any(h["text"]==zip_header_label for h in t["headers"])]
            if zip_role_count!=1 or len(zip_matching_tables)!=1:
                capture("directory-hospice-zip-header-failure")
                if len(zip_matching_tables)==1:
                    page.locator("main .table-scroll table thead th").filter(has_text=zip_header_label).scroll_into_view_if_needed()
                    capture("directory-hospice-zip-header-failure-in-view")
                print("HOSPICE_ZIP_HEADER_DIAGNOSTIC",json.dumps({"width":width,"hash":page.evaluate("location.hash"),"role_count":zip_role_count,"tables":zip_table_diagnostic},sort_keys=True),flush=True)
            assert len(zip_matching_tables)==1,zip_table_diagnostic
            assert zip_role_count==1,{"width":width,"role_count":zip_role_count,"tables":zip_table_diagnostic}
            zip_table=page.locator("main .table-scroll table").filter(has=page.get_by_role("columnheader",name=zip_header_label,exact=True))
            zip_headers=[h["text"] for h in zip_matching_tables[0]["headers"]]
            assert zip_headers==["Select","Provider","Reported location","Capacity",zip_header_label,"Source edition"],zip_headers
            assert zip_matching_tables[0]["bodyRows"]==25
            zip_cells=zip_table.locator("tbody tr").evaluate_all("(rows)=>rows.map(r=>({ccn:new URLSearchParams(r.querySelector('a').hash.split('?')[1]).get('ccn'),count:r.cells[4].textContent}))")
            assert len(zip_cells)==25 and all(int(r["count"].replace(",",""))==hospice_zip_expected[r["ccn"]] for r in zip_cells),zip_cells
            zip_export=directory_download("Export matching directory evidence")
            assert len(zip_export)==578 and {r["ccn"]:int(r["hospice_historical_distinct_zip_count"]) for r in zip_export}==hospice_zip_expected
            assert all(r["hospice_zip_source_release"]==hospice_zip_doc["publisher_release"] and r["hospice_zip_dataset_id"]==hospice_zip_doc["dataset"] and r["hospice_zip_source_sha256"]==hospice_zip_doc["source_sha256"] and r["hospice_zip_payload_sha256"]==hashlib.sha256(hospice_zip_path.read_bytes()).hexdigest() for r in zip_export)
            zip_page=directory_download("Export current page evidence")
            assert zip_page==zip_export[:25] and [r["ccn"] for r in zip_page]==displayed_directory_ccns()
            capture("directory-hospice-zip")
            page.get_by_role("columnheader",name=zip_header_label,exact=True).scroll_into_view_if_needed()
            capture("directory-hospice-zip-results")
            page.locator("main .table-scroll").evaluate("(e)=>e.scrollLeft=0")
            page.evaluate("window.scrollTo(0,0)")
            page.get_by_role("button",name="Search",exact=True).click();ready("directory")
            assert page.evaluate("new URLSearchParams(location.hash.split('?')[1]).get('min_hospice_zip_count')")=="96"
            assert directory_download("Export matching directory evidence")==zip_export
            page.get_by_role("link",name="Next",exact=True).click();ready("directory")
            assert directory_download("Export current page evidence")==zip_export[25:50]
            if width==1440:
                page.goto(BASE+"#directory?source=hospital&min_hospice_zip_count=96")
                page.locator('main[data-ready="error"]').wait_for(timeout=30000)
                assert page.get_by_text("Historical hospice ZIP filtering requires hospice and a positive source-count minimum",exact=True).count()==1
                page.route("**/web/hospice-service-zip-counts.json?*",lambda route:route.fulfill(status=200,body="{}"))
                page.goto(BASE+"#directory?source=hospice&min_hospice_zip_count=96")
                page.reload()  # Clear the in-document verified source cache before the corruption probe.
                page.locator('main[data-ready="error"]').wait_for(timeout=30000)
                assert page.get_by_text("Source edition changed; requalification required",exact=True).count()==1
                page.unroute("**/web/hospice-service-zip-counts.json?*")
                page.reload();ready("directory")
            page.goto(BASE+"#directory?source=hospital&institutional_field=emergency_services&institutional_value=reported_yes")
            ready("directory")
            assert page.get_by_text("4,501 matching source records",exact=True).count()==1
            capture("advanced-evidence")
            filtered=directory_download("Export matching directory evidence")
            inst=json.loads((ROOT/"web/institutional-evidence.json").read_text())["sources"]["hospital"]
            expected_flags={(x[1],x[0]) for x in inst["records"] if x[2]=="reported_yes"}
            assert len(filtered)==4501 and {(r["state"],r["ccn"]) for r in filtered}==expected_flags
            assert all([r["institutional_filter_field"],r["institutional_filter_value"],r["institutional_evidence"],r["institutional_source_sha256"]]==["emergency_services","reported_yes","qualified_filter_evidence",inst["source_sha256"]] for r in filtered)

            page.goto(BASE+"#directory?source=nursing&fire=1")
            ready("directory")
            assert page.get_by_text("13,909 matching source records",exact=True).count()==1
            fire=json.loads((ROOT/"web/public-directory/nursing-fire.json").read_text())["records"]
            fire_export=directory_download("Export matching directory evidence")
            fire_counts={(r["state"],r["ccn"]):str(r["citation_rows"]) for r in fire}
            assert len(fire_export)==13909 and {(r["state"],r["ccn"]):r["historical_fire_rows"] for r in fire_export}==fire_counts
            fire_digest=hashlib.sha256((ROOT/"web/public-directory/nursing-fire.json").read_bytes()).hexdigest()
            assert all(r["fire_source_release"]=="2026-10-28" and r["fire_payload_sha256"]==fire_digest and r["historical_health_rows"]=="" for r in fire_export)
            fire_record=fire[0]
            page.goto(BASE+"#facility?source=nursing&state="+fire_record["state"]+"&ccn="+fire_record["ccn"]);ready("facility")
            section=page.locator(".panel").filter(has=page.get_by_role("heading",name="Historical fire citation evidence",exact=True))
            assert section.get_by_text(f'{fire_record["citation_rows"]:,}',exact=True).count()==1
            dossier_url=page.url
            history_before_skip=page.evaluate("history.length")
            page.get_by_role("link",name="Skip to content",exact=True).press("Enter")
            assert page.url==dossier_url,(width,"Skip to content changed the dossier route")
            assert page.evaluate('document.activeElement===document.querySelector("main#content")'),(width,"Skip to content did not focus main")
            assert page.evaluate("history.length")==history_before_skip,(width,"Skip to content changed browser history")
            page.keyboard.press("Tab")
            assert page.evaluate('document.querySelector("main#content").contains(document.activeElement)'),(width,"Tab did not continue inside the facility dossier")
            assert section.get_by_text(f'{fire_record["citation_rows"]:,}',exact=True).count()==1
            dossier_skip_checks.append({"width":width,"dossier_unchanged":True,"focus_in_main":True,"history_unchanged":True})
            if width in (390,1440):capture("dossier-keyboard-skip")
            page.goto(BASE+"#directory?source=nursing&health=1");ready("directory")
            assert page.get_by_text("14,624 matching source records",exact=True).count()==1
            health=json.loads((ROOT/"web/public-directory/nursing-health.json").read_text())["records"]
            health_export=directory_download("Export matching directory evidence")
            health_counts={(r["state"],r["ccn"]):str(r["citation_rows"]) for r in health}
            health_digest=hashlib.sha256((ROOT/"web/public-directory/nursing-health.json").read_bytes()).hexdigest()
            assert len(health_export)==14624 and {(r["state"],r["ccn"]):r["historical_health_rows"] for r in health_export}==health_counts
            assert all(r["health_source_release"]=="2026-10-28" and r["health_payload_sha256"]==health_digest and r["historical_fire_rows"]=="" for r in health_export)
            health_record=health[0]
            page.goto(BASE+"#facility?source=nursing&state="+health_record["state"]+"&ccn="+health_record["ccn"]);ready("facility")
            section=page.locator(".panel").filter(has=page.get_by_role("heading",name="Historical health citation evidence",exact=True))
            assert section.get_by_text(f'{health_record["citation_rows"]:,}',exact=True).count()==1
            report_rows=json.loads((ROOT/"web/hcris-capacity/snf.json").read_text())["records"]
            report=next(r for r in report_rows if r["measures"]["available_beds_at_period_end"] is not None and sum(x["ccn"]==r["ccn"] for x in report_rows)==1)
            page.goto(BASE+"#facility?source=nursing&state="+report["state"]+"&ccn="+report["ccn"]);ready("facility")
            history=page.locator(".panel").filter(has=page.get_by_role("heading",name="Historical FY2024 cost-report capacity",exact=True))
            assert history.get_by_text(report["report_key"],exact=True).count()==1
            assert history.get_by_text(report["period_begin"]+" to "+report["period_end"],exact=True).count()==1
            assert history.get_by_text(f'{report["measures"]["available_beds_at_period_end"]:,}',exact=True).count()>=1
            history.scroll_into_view_if_needed();capture("historical-dossier")
            page.goto(BASE+"#directory?source=hospital&state=AZ");ready("directory")
            page.locator('tbody a').first.click();ready("facility");capture("facility")
            assert page.get_by_role("heading",name="Historical FY2024 cost-report capacity").count()==1
            page.get_by_role("button",name="Save to portfolio").click()
            page.locator("#primary").get_by_role("link",name="My portfolio",exact=True).click();ready("portfolio")
            assert page.get_by_text("1 saved records").count()==1
            capture("portfolio")
            page.goto(BASE+"#organizations?id=507&state=AZ");ready("organizations")
            assert page.get_by_text("40 matching source records").count()==1
            # Separate legacy-compatible group affiliation export. Preserve existing member CSV and saves.
            chain_raw=(ROOT/"web/nursing-chain-evidence.json").read_bytes()
            nursing_raw=(ROOT/"web/public-directory/nursing.json").read_bytes()
            assert hashlib.sha256(chain_raw).hexdigest()=="93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322"
            assert hashlib.sha256(nursing_raw).hexdigest()=="36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce"
            chain_pack=json.loads(chain_raw)
            chain_group=next(g for g in chain_pack["groups"] if g[0]=="507")
            chain_members={(st,ccn) for ccn,st,gid in chain_pack["members"] if gid=="507"}
            chain_directory={(r["state"],r["ccn"]):r for r in json.loads(nursing_raw)["records"]}
            assert chain_group[2]==len(chain_members)==347
            def chain_export(scope):
                selected={k for k in chain_members if not scope or k[0]==scope}
                with page.expect_download() as dl:page.get_by_role("button",name="Export affiliation evidence (CSV)",exact=True).click()
                assert dl.value.suggested_filename=="facilitysignal-cms-chain-507.csv"
                with open(dl.value.path(),newline="",encoding="utf-8") as f:
                    reader=csv.DictReader(f)
                    assert reader.fieldnames==["source","release","cms_chain_id","cms_group_label","ccn","provider_name","city","state","reported_certified_beds","capacity_evidence"]
                    output=list(reader)
                assert len(output)==len(selected) and {(r["state"],r["ccn"]) for r in output}==selected
                for r in output:
                    src=chain_directory[(r["state"],r["ccn"])]
                    literal=str(src.get("capacity") or "").strip()
                    known=literal.isascii() and literal.isdigit() and int(literal)<=9007199254740991
                    assert r["source"]=="CMS Care Compare nursing" and r["release"]==chain_pack["release"]
                    assert r["cms_chain_id"]==chain_group[0] and r["cms_group_label"]==chain_group[1]
                    assert r["provider_name"]==src["name"] and r["city"]==src["city"]
                    assert r["reported_certified_beds"]==(str(int(literal)) if known else "")
                    assert r["capacity_evidence"]==("reported_numeric" if known else "not_reported")
                return selected
            az_members=chain_export("AZ")
            assert len(az_members)==40
            with page.expect_download() as dl:page.get_by_role("button",name="Export matching members",exact=True).click()
            assert dl.value.suggested_filename=="facilitysignal-provider-records.csv"
            with open(dl.value.path(),newline="",encoding="utf-8") as f:
                reader=csv.DictReader(f)
                assert reader.fieldnames==["source","release","ccn","state","name","city","zip","reported_capacity","capacity_unit"]
                old_output=list(reader)
            assert len(old_output)==40 and {(r["state"],r["ccn"]) for r in old_output}==az_members
            capture("organization-affiliation-export")
            # Native group regulatory report: independent pinned shard oracle, full scope export and report navigation.
            page.get_by_role("link",name="Investigate regulatory evidence",exact=True).click();ready("organizations")
            def ready_organization_report(expected="true"):
                selector="#organization-regulatory-report"
                result=page.locator(", ".join(f"{selector}[data-ready={state}]" for state in ("true","empty","error")))
                result.wait_for(state="visible",timeout=120000)
                actual=result.get_attribute("data-ready")
                if actual!=expected:
                    observed=organization_regulatory_failed_requests(readiness_failures,BASE)
                    print("ORGANIZATION_REGULATORY_READINESS_FAILURE",json.dumps({
                        "width":width, "expected":expected, "observed":actual,
                        "public_request_failures":observed,
                    },sort_keys=True),flush=True)
                    try:
                        result.screenshot(path=str(OUT/f"{width}-organization-regulatory-readiness-failure.png"),animations="disabled",timeout=5000)
                    except Exception:
                        print("ORGANIZATION_REGULATORY_SCREENSHOT_UNAVAILABLE",flush=True)
                assert actual==expected, f"Organization regulatory report expected {expected}, got {actual}: {result.inner_text()[:400]}"
                assert result.evaluate("(section) => Array.from(section.childNodes).every(n => n.nodeType !== Node.TEXT_NODE || !n.textContent.trim())"), "Organization report contains stray text nodes"
                return result
            organization_report=ready_organization_report()
            families=["survey_dates","health_citations","fire_citations","survey_summary","penalties"]
            def group_report(scope):
                selected={k for k in chain_members if not scope or k[0]==scope}
                source_counts={}
                for st,ccn in selected:
                    bucket=st+"-"+str(sum(ord(c) for c in ccn)%8)
                    pin=regmanifest["shards"][bucket]
                    raw=(regroot/"shards"/(bucket+".json")).read_bytes()
                    assert len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"]
                    obs=json.loads(raw)["records"][ccn]
                    source_counts[(st,ccn)]={s:len(obs[s]) for s in families}
                expected={s:(sum(v[s]>0 for v in source_counts.values()),sum(v[s]==0 for v in source_counts.values()),sum(v[s] for v in source_counts.values())) for s in families}
                organization_report=ready_organization_report()
                summary=organization_report.locator("#organization-regulatory-summary tbody tr")
                assert summary.count()==5
                for i,s in enumerate(families):
                    a,b,c=expected[s];cells=summary.nth(i).locator("td")
                    assert cells.nth(1).text_content()==f"{a:,} of {len(selected):,}"
                    assert cells.nth(2).text_content()==f"{b:,}" and cells.nth(3).text_content()==f"{c:,}"
                cards=organization_report.locator("#organization-regulatory-summary-mobile")
                assert cards.is_visible()==(width<=650)
                assert organization_report.locator("#organization-regulatory-summary").is_visible()==(width>650)
                if width<=650:
                    rows=summary.evaluate_all("rs=>rs.map(r=>Array.from(r.cells,c=>c.textContent))")
                    same=cards.locator("li").evaluate_all("rs=>rs.map(r=>[r.querySelector('h3').textContent,...Array.from(r.querySelectorAll('dd'),d=>d.textContent)])")
                    assert rows==same, "Mobile regulatory summary changed or omitted a source value"
                    assert cards.evaluate("r=>Array.from(r.querySelectorAll('h3,dt,dd')).every(e=>e.getBoundingClientRect().right<=innerWidth+1&&e.scrollWidth<=e.clientWidth+1)"),"Mobile regulatory summary clips a label or value"
                    cards.scroll_into_view_if_needed();capture("organization-regulatory-summary-mobile")
                for label,filename in [("Export regulatory summary (CSV)","facilitysignal-organization-regulatory-summary-507.csv"),("Export member regulatory evidence (CSV)","facilitysignal-organization-regulatory-members-507.csv")]:
                    with page.expect_download() as dl:organization_report.get_by_role("button",name=label,exact=True).click()
                    assert dl.value.suggested_filename==filename
                    with open(dl.value.path(),newline="",encoding="utf-8") as f:out=list(csv.DictReader(f))
                    assert len(out)==(5 if "summary" in filename else len(selected)*5)
                    for r in out:
                        s=r["regulatory_family"];p=regmanifest["sources"][s]
                        assert r["cms_chain_id"]=="507" and r["cms_group_label"]==chain_group[1]
                        assert r["reported_jurisdiction_scope"]==(scope or "All jurisdictions") and r["source_edition"]==regmanifest["release"]
                        assert r["national_member_records"]=="347" and int(r["scoped_member_records"])==len(selected)
                        assert r["dataset_id"]==p["dataset"] and r["source_sha256"]==p["source_sha256"] and r["association"]==p["linkage"]
                    if "summary" in filename:
                        assert [r["regulatory_family"] for r in out]==families
                        for r in out:assert tuple(int(r[k]) for k in ("members_with_matching_rows","members_without_matching_rows","historical_source_observations"))==expected[r["regulatory_family"]]
                    else:
                        assert {(r["reported_state"],r["ccn"],r["regulatory_family"]) for r in out}=={(st,ccn,s) for st,ccn in selected for s in families}
                        for r in out:
                            key=(r["reported_state"],r["ccn"]);count=source_counts[key][r["regulatory_family"]]
                            assert int(r["historical_source_observations"])==count and r["coverage_status"]==("matching_historical_rows" if count else "no_matching_historical_rows")
                if width in (390,1440):
                    with page.expect_download() as dl:
                        organization_report.get_by_role("button",name="Export links to source records (CSV)",exact=True).click()
                    assert dl.value.suggested_filename=="facilitysignal-organization-source-links-507.csv"
                    with open(dl.value.path(),newline="",encoding="utf-8") as f:
                        export_links=list(csv.DictReader(f))
                    assert len(export_links)==sum(v[s]>0 for v in source_counts.values() for s in families)
                    assert {(r["directory_state"],r["directory_ccn"],r["regulatory_family"]) for r in export_links}=={
                        (st,ccn,s) for (st,ccn),v in source_counts.items() for s in families if v[s]>0}
                    manifest_digest=hashlib.sha256((regroot/"manifest.json").read_bytes()).hexdigest()
                    origin=urlsplit(page.url)
                    for r in export_links:
                        st,ccn,s=r["directory_state"],r["directory_ccn"],r["regulatory_family"]
                        meta=regmanifest["sources"][s]
                        address=urlsplit(r["record_family_url"])
                        args=parse_qs(address.fragment.partition("?")[2])
                        back=parse_qs(args["return"][0].partition("?")[2])
                        assert (address.scheme,address.netloc,address.path,address.query)==(origin.scheme,origin.netloc,origin.path,"")
                        assert address.fragment.startswith("facility?") and args["state"]==[st] and args["ccn"]==[ccn]
                        assert args["regulatory_source"]==[s] and args["regulatory_focus"]==["1"]
                        assert back["id"]==["507"] and back.get("state",[])==([scope] if scope else [])
                        assert back["regulatory"]==["1"] and 1<=int(back["regpage"][0])<=(len(selected)+24)//25
                        assert r["source_sha256"]==meta["source_sha256"] and r["association"]==meta["linkage"]
                        assert r["dataset_id"]==meta["dataset"] and r["source_edition"]==regmanifest["release"]
                        assert r["regulatory_manifest_sha256"]==manifest_digest
                        assert int(r["historical_source_observations"])==source_counts[(st,ccn)][s]
                # Compare every visible drill-through link with the independently verified original source shards.
                member_table=organization_report.locator("#organization-regulatory-members")
                assert member_table.get_attribute("aria-label")=="Member regulatory evidence"
                assert member_table.get_attribute("tabindex")=="0"
                for row in member_table.locator("tbody tr").evaluate_all("""rs=>rs.map(r=>Array.from(r.cells,c=>({text:c.textContent,href:c.querySelector('a')?.getAttribute('href')||null,label:c.querySelector('a')?.getAttribute('aria-label')||null})))"""):
                    member=parse_qs(row[0]["href"].partition("?")[2])
                    identity=member["state"][0],member["ccn"][0]
                    assert identity in source_counts
                    for family,cell in zip(families,row[1:],strict=True):
                        count=source_counts[identity][family]
                        if count==0:
                            assert cell=={"text":"No matching rows","href":None,"label":None}
                        else:
                            view,_,query=cell["href"].partition("?")
                            q=parse_qs(query)
                            assert view=="#facility" and q["source"]==["nursing"] and q["state"]==[identity[0]] and q["ccn"]==[identity[1]]
                            assert q["regulatory_source"]==[family] and q["regulatory_focus"]==["1"]
                            origin=parse_qs(q["return"][0].partition("?")[2])
                            assert q["return"][0].startswith("#organizations?") and origin["id"]==["507"] and origin["regulatory"]==["1"]
                            assert origin.get("state",[""])==[scope] and origin["regpage"]==["1"]
                            assert cell["text"]==f"{count:,}" and "source observations for" in cell["label"]
                return expected
            assert group_report("AZ")=={"survey_dates":(40,0,407),"health_citations":(40,0,676),"fire_citations":(37,3,199),"survey_summary":(40,0,120),"penalties":(11,29,11)}
            assert organization_report.locator("#organization-regulatory-members tbody tr").count()==25
            organization_report.scroll_into_view_if_needed();capture("organization-regulatory-report")
            if width in (390,1440):
                orgday=page.context.new_page()
                try:
                    orgday.goto(BASE+"#organizations?id=507&state=AZ&regulatory=1&orgdates=1")
                    date_panel=orgday.locator("#organization-regulatory-dates")
                    expect(date_panel.get_by_role("heading",name="Dated regulatory evidence across members",exact=True)).to_be_visible(timeout=30000)
                    source_meta=regmanifest["sources"]["fire_citations"]
                    field_name="survey_date";date_i=source_meta["fields"].index(field_name)
                    oracle={}
                    for state,ccn in sorted(az_members):
                        bucket=state+"-"+str(sum(ord(c) for c in ccn)%8)
                        raw=(regroot/"shards"/(bucket+".json")).read_bytes()
                        assert hashlib.sha256(raw).hexdigest()==regmanifest["shards"][bucket]["sha256"]
                        oracle[(state,ccn)]=[r[date_i] for r in json.loads(raw)["records"][ccn]["fire_citations"]]
                    import datetime as exact_calendar
                    def safe_date(value):
                        try: return exact_calendar.date.fromisoformat(value).isoformat()==value
                        except (ValueError,TypeError): return False
                    day=max(x for values in oracle.values() for x in values if safe_date(x))
                    assert sum(len(v) for v in oracle.values())==199
                    axis=date_panel.locator("select[name=od_axis]")
                    lo=date_panel.locator("input[name=od_from]");hi=date_panel.locator("input[name=od_to]")
                    mode=date_panel.locator("select[name=od_mode]")
                    apply_dates=date_panel.get_by_role("button",name="Apply member chronology filters",exact=True)
                    axis.select_option("fire_citations:survey_date");lo.fill(day);hi.fill(day);apply_dates.click()
                    expect(lo).to_have_value(day,timeout=30000)
                    coverage=date_panel.get_by_role("region",name="Member date-reference coverage")
                    expect(coverage.locator("tbody tr")).to_have_count(25)
                    with orgday.expect_download() as dates_dl:
                        date_panel.get_by_role("button",name="Export member chronology coverage (CSV)").click()
                    with dates_dl.value.path().open(encoding="utf-8",newline="") as f:
                        result=list(csv.DictReader(f))
                    assert len(result)==40 and {(r["directory_state"],r["directory_ccn"]) for r in result}==az_members
                    for r in result:
                        raw=oracle[(r["directory_state"],r["directory_ccn"])]
                        assert (int(r["matching_date_references"]),int(r["missing_or_uninterpreted_references"]),int(r["retained_family_rows"]))==(raw.count(day),sum(not safe_date(x) for x in raw),len(raw))
                        assert r["date_reference_field"]==field_name and r["regulatory_family"]=="fire_citations" and r["date_qualification"]=="calendar_date"
                        assert r["inclusive_from"]==r["inclusive_through"]==day and r["dataset_id"]==source_meta["dataset"] and r["source_edition"]==regmanifest["release"]
                        assert r["pack_manifest_sha256"]==hashlib.sha256((regroot/"manifest.json").read_bytes()).hexdigest()
                    assert int(sum(int(r["matching_date_references"]) for r in result))>0
                    assert orgday.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    date_panel.screenshot(path=str(OUT/f"{width}-organization-member-chronology.png"))
                    date_panel.get_by_role("link",name="Next member chronology page",exact=True).click()
                    expect(coverage.locator("tbody tr")).to_have_count(15,timeout=30000)
                    member=coverage.locator("tbody a").first
                    href=member.get_attribute("href")
                    assert "nursing_chronology=1" in href and f"nc_from={day}" in href and f"nc_to={day}" in href
                    member.click()
                    dossier=orgday.locator("#nursing-chronology")
                    expect(dossier.locator("input[name=nc_from]")).to_have_value(day,timeout=30000)
                    expect(dossier.locator("select[name=nc_axis]")).to_have_value("fire_citations:survey_date")
                    orgday.get_by_role("link",name="Back to research",exact=True).click()
                    expect(coverage.locator("tbody tr")).to_have_count(15,timeout=30000)
                    expect(hi).to_have_value(day)
                    mode.select_option("undated")
                    expect(lo).to_have_count(0);expect(hi).to_have_count(0)
                    mode.select_option("");expect(lo).to_have_value(day);expect(hi).to_have_value(day)
                    orgday.goto(BASE+"#organizations?id=507&state=AZ&regulatory=1&orgdates=1&od_axis=unsupported")
                    expect(date_panel.get_by_text("Invalid member chronology filter.",exact=False)).to_be_visible(timeout=30000)
                    assert date_panel.get_by_role("button",name="Export member chronology coverage (CSV)").count()==0
                finally:
                    orgday.close()
            if width in (390,1440):
                organization_report.get_by_role("link",name="Next regulatory members",exact=True).click();ready("organizations")
                organization_report=ready_organization_report()
                expect(organization_report.locator("#organization-regulatory-members tbody tr")).to_have_count(15,timeout=30000)
                organization_report.locator("#organization-regulatory-members tbody a").first.click();ready("facility")
                page.get_by_role("link",name="Back to research",exact=True).click();ready("organizations")
                organization_report=ready_organization_report()
                expect(organization_report.locator("#organization-regulatory-members tbody tr")).to_have_count(15,timeout=30000)
                member_link=organization_report.locator("#organization-regulatory-members tbody a[href*='regulatory_source=health_citations']").first
                drill=member_link.get_attribute("href")
                requested=parse_qs(drill.partition("?")[2])
                assert parse_qs(requested["return"][0].partition("?")[2])["regpage"]==["2"]
                with page.expect_download() as source_dl:
                    organization_report.get_by_role("button",name="Export links to source records (CSV)",exact=True).click()
                with open(source_dl.value.path(),newline="",encoding="utf-8") as f:
                    exact_links=[r for r in csv.DictReader(f) if
                                 (r["directory_state"],r["directory_ccn"],r["regulatory_family"])==
                                 (requested["state"][0],requested["ccn"][0],"health_citations")]
                assert len(exact_links)==1 and urlsplit(exact_links[0]["record_family_url"]).fragment==drill.lstrip("#")
                page.goto(exact_links[0]["record_family_url"]);ready("facility")
                expect(page.locator("#nursing-regulatory-history select[name='regulatory_source']")).to_have_value("health_citations")
                assert parse_qs(page.url.partition("?")[2])["ccn"]==requested["ccn"]
                assert parse_qs(page.url.partition("?")[2])["state"]==requested["state"]
                capture("organization-member-exact-family")
                page.reload();ready("facility")
                expect(page.locator("#nursing-regulatory-history select[name='regulatory_source']")).to_have_value("health_citations")
                page.get_by_role("link",name="Back to research",exact=True).click();ready("organizations")
                organization_report=ready_organization_report()
                expect(organization_report.locator("#organization-regulatory-members tbody tr")).to_have_count(15,timeout=30000)
                assert page.url.endswith(requested["return"][0])
                page.goto(BASE+"#organizations?id=507&regulatory=1");ready("organizations");group_report("")
                page.goto(BASE+"#organizations?id=507&state=AR&regulatory=1");ready("organizations")
                ready_organization_report("empty")
                assert page.get_by_role("button",name="Export regulatory summary (CSV)",exact=True).count()==0
            page.goto(BASE+"#organizations?id=507&state=AZ");ready("organizations")
            if width==1440:
                page.goto(BASE+"#organizations?id=507");ready("organizations")
                assert len(chain_export(""))==347
                page.goto(BASE+"#organizations?id=507&state=AR");ready("organizations")
                assert not any(st=="AR" for st,_ in chain_members)
                assert page.get_by_role("button",name="Export affiliation evidence (CSV)",exact=True).count()==0
                page.goto(BASE+"#organizations?id=507&state=AZ");ready("organizations")
            # Organization historical capacity: exact same-period report and complete member coverage export.
            page.get_by_role("link",name="Investigate historical capacity",exact=True).click();ready("organizations")
            oh_panel=page.locator("#organization-historical-report[data-ready=true]")
            assert oh_panel.count()==1
            oh_raw=(ROOT/"web/hcris-capacity/snf.json").read_bytes()
            assert hashlib.sha256(oh_raw).hexdigest()=="fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f"
            oh_pack=json.loads(oh_raw)
            oh_fields=("available_beds_at_period_end","available_bed_days")
            def check_org_history(scope,period):
                oh_keys={k for k in chain_members if not scope or k[0]==scope}
                oh_all=[r for r in oh_pack["records"] if (r["state"],r["ccn"]) in oh_keys]
                oh_selected=[r for r in oh_all if not period or r["period_begin"]+"/"+r["period_end"]==period]
                oh_matched={(r["state"],r["ccn"]) for r in oh_selected}
                oh_all_matched={(r["state"],r["ccn"]) for r in oh_all}
                oh_current=page.locator("#organization-historical-report[data-ready=true]")
                assert oh_current.count()==1
                assert oh_current.locator("#organization-historical-coverage dd").all_inner_texts()==[f"{len(oh_keys):,}",f"{len(oh_matched):,} of {len(oh_keys):,}",f"{len(oh_keys-oh_matched):,}",f"{len(oh_selected):,}"]
                if period:
                    oh_totals=oh_current.locator("#organization-historical-totals tbody tr")
                    assert oh_totals.count()==2
                    for oh_i,oh_field in enumerate(oh_fields):
                        oh_values=[r["measures"][oh_field] for r in oh_selected if r["measures"][oh_field] is not None]
                        assert oh_totals.nth(oh_i).locator("td").all_inner_texts()[1:]==[f"{len(oh_values):,}",f"{len(oh_selected)-len(oh_values):,}",f"{sum(oh_values):,}" if oh_values else "Unavailable"]
                else:
                    assert oh_current.locator("#organization-historical-totals").count()==0
                with page.expect_download() as oh_dl:oh_current.get_by_role("button",name="Export historical member evidence (CSV)",exact=True).click()
                assert oh_dl.value.suggested_filename=="facilitysignal-organization-historical-507.csv"
                with open(oh_dl.value.path(),newline="",encoding="utf-8") as oh_file:oh_export=list(csv.DictReader(oh_file))
                assert len(oh_export)==len(oh_selected)+len(oh_keys-oh_matched)
                oh_by_report={r["report_key"]:r for r in oh_selected}
                assert {r["report_key"] for r in oh_export if r["report_key"]}==set(oh_by_report)
                assert {(r["reported_state"],r["ccn"]) for r in oh_export if not r["report_key"]}==oh_keys-oh_matched
                for oh_r in oh_export:
                    oh_key=(oh_r["reported_state"],oh_r["ccn"])
                    assert oh_r["cms_chain_id"]=="507" and oh_r["cms_group_label"]==chain_group[1] and oh_r["affiliation_edition"]=="2026-10-28"
                    assert oh_r["reported_jurisdiction_scope"]==(scope or "All jurisdictions") and oh_r["selected_fiscal_period"]==(period or "All individual reports")
                    assert oh_r["national_member_records"]=="347" and int(oh_r["scoped_member_records"])==len(oh_keys)
                    assert oh_r["report_form"]=="CMS-2540-10" and oh_r["public_projection_sha256"]=="fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f"
                    assert oh_r["provider_name"]==chain_directory[oh_key]["name"]
                    if oh_r["report_key"]:
                        oh_src=oh_by_report[oh_r["report_key"]]
                        assert (oh_src["state"],oh_src["ccn"])==oh_key and oh_r["report_coverage"]=="matching_report"
                        assert oh_r["period_begin"]==oh_src["period_begin"] and oh_r["period_end"]==oh_src["period_end"]
                        for oh_field in oh_fields:
                            oh_value=oh_src["measures"][oh_field]
                            assert oh_r[oh_field]==("" if oh_value is None else str(oh_value))
                            assert oh_r[oh_field+"_evidence"]==("not_reported" if oh_value is None else "reported_zero" if oh_value==0 else "reported_positive")
                    else:
                        assert oh_r["report_coverage"]==("no_report_in_selected_period" if oh_key in oh_all_matched else "no_matching_historical_report")
                        assert not oh_r["period_begin"] and not oh_r["period_end"]
                        assert all(not oh_r[f] and oh_r[f+"_evidence"]=="not_applicable_no_report" for f in oh_fields)
                return len(oh_keys),len(oh_matched),len(oh_selected)
            assert check_org_history("AZ","")== (40,39,41)
            oh_panel.locator("select[name=orgperiod]").select_option("2024-01-01/2024-12-31");ready("organizations")
            assert check_org_history("AZ","2024-01-01/2024-12-31")== (40,37,37)
            oh_panel.scroll_into_view_if_needed();capture("organization-historical-capacity")
            if width==1440:
                oh_panel.get_by_role("link",name="Next historical reports",exact=True).click();ready("organizations")
                assert oh_panel.locator("#organization-historical-reports tbody tr").count()==12
                oh_panel.locator("#organization-historical-reports tbody a[href^='#historical-report?']").first.click();ready("historical-report")
                page.get_by_role("link",name="Back to historical research",exact=True).click();ready("organizations")
                assert oh_panel.locator("#organization-historical-reports tbody tr").count()==12
                page.goto(BASE+"#organizations?id=507&historical=1&orgperiod=2024-01-01%2F2024-12-31");ready("organizations")
                assert check_org_history("","2024-01-01/2024-12-31")== (347,232,232)
                page.goto(BASE+"#organizations?id=507&state=AZ&historical=1&orgperiod=1900-01-01%2F1900-12-31");ready("organizations")
                assert page.locator("#organization-historical-report[data-ready=unavailable]").count()==1
                assert page.get_by_role("button",name="Export historical member evidence (CSV)",exact=True).count()==0
                page.goto(BASE+"#organizations?id=507&state=AR&historical=1");ready("organizations")
                assert page.locator("#organization-historical-report[data-ready=empty]").count()==1
            page.goto(BASE+"#organizations?id=507&state=AZ");ready("organizations")
            page.get_by_role("button",name="Save matching members").click()
            page.locator("#primary").get_by_role("link",name="My portfolio",exact=True).click();ready("portfolio")
            assert page.get_by_text("41 saved records").count()==1
            page.get_by_role("link",name="Investigate portfolio evidence",exact=True).click();ready("portfolio-evidence")
            assert page.get_by_text("41 of 41 exact published source records resolved",exact=False).count()==1
            page.locator('select[name=source]').select_option("nursing")
            page.get_by_role("button",name="Apply scope",exact=True).click();ready("portfolio-evidence")
            assert page.get_by_text("40 of 40 exact published source records resolved",exact=False).count()==1
            stored=page.evaluate("JSON.parse(localStorage.getItem('facilitysignal.public.portfolio.v1'))")
            ids={(r["state"],r["ccn"]) for r in stored if r["source"]=="nursing"}
            for kind,records in [("health",health),("fire",fire)]:
                matched=[r for r in records if (r["state"],r["ccn"]) in ids]
                row=page.locator(".portfolio-evidence-citations tbody tr").filter(has_text=f"Nursing {kind} citations")
                assert row.locator("td").nth(2).inner_text()==f"{len(matched):,} of 40"
                assert row.locator("td").nth(4).inner_text()==f'{sum(r["citation_rows"] for r in matched):,}'
            page.locator(".portfolio-evidence-citations").scroll_into_view_if_needed();capture("portfolio-evidence")
            with page.expect_download() as dl:page.get_by_role("button",name="Export portfolio evidence",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exported=list(csv.DictReader(f))
            assert len(exported)==40 and {(r["State"],r["CCN"]) for r in exported}==ids
            for r in exported:
                for label,records in [("Health",health),("Fire",fire)]:
                    found=next((v for v in records if (v["state"],v["ccn"])==(r["State"],r["CCN"])),None)
                    assert r[label+" citation rows"]==(str(found["citation_rows"]) if found else "")
                    assert r[label+" evidence"]==("Matched historical group" if found else "No matching historical group")
            # New on-demand report. Oracle uses verified exact state/CCN shards, not the renderer's totals.
            en_panel=page.locator("#portfolio-nursing-enforcement")
            assert en_panel.get_by_role("button",name="Export nursing enforcement summary",exact=True).count()==0
            expected_penalties={}
            for state,ccn in ids:
                en_bucket=state+"-"+str(sum(map(ord,ccn))%8)
                en_raw=(regroot/"shards"/(en_bucket+".json")).read_bytes()
                assert hashlib.sha256(en_raw).hexdigest()==regmanifest["shards"][en_bucket]["sha256"]
                expected_penalties[state,ccn]=json.loads(en_raw)["records"][ccn]["penalties"]
            assert any(expected_penalties.values()) and any(not v for v in expected_penalties.values())
            en_panel.get_by_role("link",name="Review saved nursing enforcement",exact=True).click();ready("portfolio-evidence")
            en_panel.locator("table").wait_for()
            assert en_panel.get_attribute("data-ready")=="true"
            assert en_panel.locator("tbody tr").count()==40
            with page.expect_download() as dl:
                en_panel.get_by_role("button",name="Export nursing enforcement summary",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:penalty_summary=list(csv.DictReader(f))
            en_manifest=hashlib.sha256(regraw).hexdigest()
            en_source=regmanifest["sources"]["penalties"]
            assert {(r["reported_state"],r["ccn"]) for r in penalty_summary}==ids
            for r in penalty_summary:
                raw=expected_penalties[r["reported_state"],r["ccn"]]
                assert r["coverage_status"]==("Matched historical source rows" if raw else "No matching historical rows")
                assert r["source_edition"]==regmanifest["release"] and r["dataset_id"]==en_source["dataset"]
                assert r["source_sha256"]==en_source["source_sha256"] and r["pack_manifest_sha256"]==en_manifest and r["association"]=="exact_ccn_state"
                fine=sum(x[2]=="Fine" for x in raw);denial=sum(x[2]=="Payment Denial" for x in raw)
                assert r["fine_source_rows"]==(str(fine) if raw else "") and r["payment_denial_source_rows"]==(str(denial) if raw else "")
                assert r["other_source_rows"]==(str(len(raw)-fine-denial) if raw else "")
                assert r["latest_reported_penalty_date"]==max((x[1] for x in raw if x[1]),default="")
            with page.expect_download() as dl:
                en_panel.get_by_role("button",name="Export matched penalty source rows",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:penalty_items=list(csv.DictReader(f))
            expected_by_ordinal={str(x[0]):(k,x) for k,group in expected_penalties.items() for x in group}
            assert len(penalty_items)==len(expected_by_ordinal)
            assert {x["source_ordinal"] for x in penalty_items}==set(expected_by_ordinal)
            for rec in penalty_items:
                ident,fields=expected_by_ordinal[rec["source_ordinal"]]
                assert (rec["reported_state"],rec["ccn"])==ident
                assert [rec[k] for k in en_source["fields"]]==[hha_csv(x) for x in fields]
                assert rec["pack_manifest_sha256"]==en_manifest and rec["dataset_id"]==en_source["dataset"]
            en_panel.scroll_into_view_if_needed();capture("portfolio-nursing-enforcement")
            sample=next(r for r in penalty_summary if r["coverage_status"]=="Matched historical source rows")
            en_panel.get_by_role("link",name=sample["provider_name"],exact=True).click();ready("facility")
            assert page.locator('select[name=regulatory_source]').input_value()=="penalties"
            if b'function nursingPenaltyDetail' in (ROOT/"product/product.js").read_bytes():
                verified_penalty=verify_nursing_penalty_row(page,width,BASE,sample,expected_penalties[sample["reported_state"],sample["ccn"]],regmanifest,OUT)
                print("EXACT_NURSING_PENALTY",json.dumps(verified_penalty),flush=True)
                if width in (390,1440):
                    original_penalty_dossier=page.url
                    dc,ds="145024","IL"
                    db=ds+"-"+str(sum(map(ord,dc))%8)
                    db_raw=(regroot/"shards"/(db+".json")).read_bytes()
                    assert hashlib.sha256(db_raw).hexdigest()==regmanifest["shards"][db]["sha256"]
                    dr=json.loads(db_raw)["records"][dc]["penalties"]
                    assert next(x for x in dr if x[2]=="Payment Denial")==[2396,"2026-03-04","Payment Denial",None,None,"2026-04-02",68,"2026-10-01"]
                    page.goto(BASE+"#facility?"+urlencode(dict(source="nursing",state=ds,ccn=dc,regulatory_source="penalties")));ready("facility")
                    verified_denial=verify_nursing_penalty_row(page,width,BASE,{"ccn":dc,"reported_state":ds},dr,regmanifest,OUT,"Payment Denial")
                    print("EXACT_NURSING_PENALTY",json.dumps(verified_denial),flush=True)
                    if b"function nursingPenaltyDateContextLink" in (ROOT/"product/product.js").read_bytes():
                        verify_nursing_penalty_date_context(page,width,BASE)
                    if b'function nursingPenaltyChronologyReturn' in (ROOT/'product/product.js').read_bytes():
                        verify_nursing_penalty_chronology(page,width,BASE,OUT)
                    page.goto(original_penalty_dossier);ready("facility")
            page.get_by_role("link",name="Back to research",exact=True).click();ready("portfolio-evidence")
            assert en_panel.get_attribute("data-ready")=="true"
            assert "enforcement=1" in page.url and "source=nursing" in page.url
            assert page.evaluate("JSON.parse(localStorage.getItem('facilitysignal.public.portfolio.v1'))")==stored
            if width==390 and not args.live:
                report_path=page.url
                err_ctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
                try:
                    err=err_ctx.new_page()
                    bad_bucket=sample["reported_state"]+"-"+str(sum(map(ord,sample["ccn"]))%8)
                    err.route("**/web/cms-nursing-regulatory/shards/"+bad_bucket+".json?*",lambda r:r.fulfill(status=200,body="{}"))
                    err.goto(BASE)
                    err.locator('main[data-ready="home"]').wait_for()
                    err.evaluate("(records)=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(records))",stored)
                    err.goto(report_path)
                    bad=err.locator("#portfolio-nursing-enforcement[data-ready='true']")
                    bad.locator("table").wait_for()
                    broken=bad.locator("tbody tr").filter(has_text=sample["ccn"])
                    assert broken.get_by_text("Source unavailable",exact=True).count()==1
                    with err.expect_download() as dl:
                        bad.get_by_role("button",name="Export nursing enforcement summary",exact=True).click()
                    with open(dl.value.path(),newline="",encoding="utf-8") as f:partial=list(csv.DictReader(f))
                    blocked=next(r for r in partial if r["ccn"]==sample["ccn"] and r["reported_state"]==sample["reported_state"])
                    assert blocked["coverage_status"]=="Source unavailable" and blocked["fine_source_rows"]==blocked["payment_denial_source_rows"]==""
                    assert any((r["reported_state"]+"-"+str(sum(map(ord,r["ccn"]))%8))!=bad_bucket and r["coverage_status"]!="Source unavailable" for r in partial)
                finally:
                    err_ctx.close()
            page.get_by_role("link",name="Back to saved portfolio",exact=True).click();ready("portfolio")
            page.locator('tbody input[type=checkbox]').nth(0).check()
            page.locator('tbody input[type=checkbox]').nth(1).check()
            page.get_by_role("button",name="Compare selected").click();ready("compare");capture("compare")
            # Canonical saved-list scope and exact legacy-compatible CSV, without mutating storage.
            page.goto(BASE+"#portfolio");ready("portfolio")
            original_storage=page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")
            original_saved=json.loads(original_storage)
            portfolio=page.locator("#portfolio-list")
            portfolio.locator('select[name=source]').select_option("hospital")
            portfolio.locator('select[name=state]').select_option("AZ")
            portfolio.get_by_role("button",name="Filter portfolio").click();ready("portfolio")
            assert page.get_by_text("1 of 41 saved records",exact=True).count()==1
            assert portfolio.locator("tbody tr").count()==1
            expected_saved=[r for r in original_saved if r["source"]=="hospital" and r["state"]=="AZ"]
            with page.expect_download() as dl:portfolio.get_by_role("button",name="Export filtered portfolio CSV",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:
                reader=csv.DictReader(f);scoped_rows=list(reader)
                assert reader.fieldnames==["source","source_identifier","reported_name_at_save","reported_state","saved_source_release","current_published_release","evidence_scope"]
            assert scoped_rows==[{"source":r["source"],"source_identifier":r["ccn"],"reported_name_at_save":r["name"],"reported_state":r["state"],"saved_source_release":r["release"],"current_published_release":"2026-11-12","evidence_scope":"Saved public source record; not a unique property or an inferred ownership relationship"} for r in expected_saved]
            with page.expect_download() as dl:portfolio.get_by_role("button",name="Export saved list",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:scoped_list=list(csv.DictReader(f))
            assert scoped_list==[{"source":r["source"],"state":r["state"],"ccn":r["ccn"],"reported_name":r["name"],"saved_release":r["release"]} for r in expected_saved]
            capture("portfolio-filtered")
            # Directory review uses exact live source keys, not captured names or inferred closure.
            if width in (390,1440):
                old=dict(expected_saved[0],name="Previously saved display name",release="2026-01-01")
                page.evaluate("(r)=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify([r]))",old)
                page.reload();ready("portfolio")
                scoped_url=page.url
                portfolio.get_by_role("link",name="Review directory changes",exact=True).click();ready("portfolio")
                review=page.locator("#portfolio-directory-review[data-ready='true']")
                expect(review.get_by_text("Exact record; different edition and reported name",exact=True)).to_be_visible()
                directory_url=page.url
                with page.expect_download() as dl:
                    review.get_by_role("button",name="Export directory comparison CSV",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:result=list(csv.DictReader(f))
                assert result==[{"source":old["source"],"reported_state":old["state"],"source_identifier":old["ccn"],"saved_directory_edition":old["release"],"saved_reported_name":old["name"],"verified_directory_edition":"2026-11-12","verified_reported_name":expected_saved[0]["name"],"directory_status":"Exact record; different edition and reported name"}]
                assert page.evaluate("JSON.parse(localStorage.getItem('facilitysignal.public.portfolio.v1'))")==[old]
                comparison=review.get_by_role("region",name="Saved provider directory comparison",exact=True)
                comparison.scroll_into_view_if_needed()
                card=comparison.get_by_role("article")
                expect(card).to_have_count(1)
                result_cell=card.get_by_text("Exact record; different edition and reported name",exact=True)
                card_box=card.bounding_box()
                result_box=result_cell.bounding_box()
                assert card_box and result_box and card_box["x"] >= 0 and card_box["x"]+card_box["width"] <= width
                assert result_box["y"] < card.locator("dl").bounding_box()["y"]
                assert result_box["x"] >= card_box["x"] and result_box["x"]+result_box["width"] <= card_box["x"]+card_box["width"]+1
                assert comparison.evaluate("(el)=>el.scrollWidth <= el.clientWidth")
                assert card.locator("dl").evaluate("(el)=>el.scrollWidth <= el.clientWidth")
                expect(card.locator("dt")).to_have_text(["Saved edition","Saved name","Verified edition","Current reported name"])
                capture("portfolio-directory-review")
                page.go_back();ready("portfolio")
                assert page.url==scoped_url
                page.go_forward();ready("portfolio")
                assert page.url==directory_url
                review.get_by_role("link",name=expected_saved[0]["name"],exact=True).click();ready("facility")
                page.get_by_role("link",name="Back to research",exact=True).click();ready("portfolio")
                assert page.url==directory_url
                review.get_by_role("link",name="Back to saved portfolio",exact=True).click();ready("portfolio")
                assert page.url==scoped_url
                page.evaluate("(r)=>localStorage.setItem('facilitysignal.public.portfolio.v1',r)",original_storage)
                page.reload();ready("portfolio")
                assert portfolio.locator("tbody tr").count()==1
            portfolio.get_by_role("link",name="Investigate portfolio evidence",exact=True).click();ready("portfolio-evidence")
            assert page.get_by_text("1 of 1 exact published source records resolved",exact=False).count()==1
            page.get_by_role("link",name="Back to saved portfolio",exact=True).click();ready("portfolio")
            assert portfolio.locator('select[name=source]').input_value()=="hospital"
            assert portfolio.locator('select[name=state]').input_value()=="AZ"
            assert portfolio.locator("tbody tr").count()==1
            portfolio.locator('select[name=source]').select_option("nursing")
            portfolio.get_by_role("button",name="Filter portfolio").click();ready("portfolio")
            assert portfolio.locator("tbody tr").count()==40
            portfolio.locator('tbody input[type=checkbox]').nth(0).check()
            portfolio.locator('tbody input[type=checkbox]').nth(1).check()
            portfolio.get_by_role("button",name="Compare selected").click();ready("compare")
            if width in (390,1440):
                compare_url=page.url
                selected_keys=page.evaluate("new URLSearchParams(location.hash.split('?')[1]).get('records').split('|')")
                assert len(selected_keys)==2 and all(k.startswith("nursing:AZ:") for k in selected_keys)
                page.get_by_role("link",name="Open combined nursing evidence report",exact=True).click();ready("compare")
                combined_url=page.url
                assert page.get_by_role("heading",name="Combined nursing evidence report",exact=True).count()==1
                with page.expect_download() as dl:page.get_by_role("button",name="Download combined evidence CSV",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:combined=list(csv.DictReader(f))
                assert {"nursing:"+x["directory_state"]+":"+x["directory_ccn"] for x in combined}==set(selected_keys)
                assert all(x["provider_resolution"]=="Exact source record" and x["saved_edition"] for x in combined)
                capture("combined-nursing-evidence-report")
                for k in selected_keys:
                    _,st,ccn=k.split(":")
                    expect(page.get_by_role("region",name="Evidence for "+st+" "+ccn,exact=True)).to_be_visible()
                    page.goto(BASE+"#facility-brief?"+urlencode({"source":"nursing","state":st,"ccn":ccn}));ready("facility-brief")
                    with page.expect_download() as dl:page.get_by_role("button",name="Download evidence brief CSV",exact=True).click()
                    with open(dl.value.path(),newline="",encoding="utf-8") as f:individual=list(csv.DictReader(f))
                    assert [{a:b for a,b in x.items() if a not in ("saved_name","saved_edition","provider_resolution")} for x in combined if x["directory_state"]==st and x["directory_ccn"]==ccn]==individual
                    page.goto(combined_url);ready("compare")
                page.get_by_role("link",name="Open provider dossier",exact=True).first.click();ready("facility")
                page.get_by_role("link",name="Back to research",exact=True).click();ready("compare")
                assert page.url==combined_url
                page.get_by_role("link",name="Back to comparison",exact=True).click();ready("compare")
                assert page.url==compare_url
                assert page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")==original_storage
                hospital=next(r for r in original_saved if r["source"]=="hospital")
                mixed=selected_keys[0]+"|"+":".join((hospital["source"],hospital["state"],hospital["ccn"]))
                page.goto(BASE+"#compare?"+urlencode({"records":mixed,"briefs":"1"}));ready("error")
                assert page.get_by_text("Combined nursing evidence requires only saved nursing records",exact=True).count()==1
                page.goto(BASE+"#compare?"+urlencode({"records":mixed}));ready("compare")
                mixed_compare_url=page.url
                page.get_by_role("link",name="Open combined facility evidence report",exact=True).click();ready("compare")
                mixed_report_url=page.url
                public_nursing_link=page.get_by_role("link",name="Open shareable public report",exact=True).get_attribute("href")
                assert page.get_by_role("heading",name="Combined facility evidence report",exact=True).count()==1
                with page.expect_download() as dl:page.get_by_role("button",name="Download combined evidence CSV",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:mixed_rows=list(csv.DictReader(f))
                assert {x["directory_source"]+":"+x["directory_state"]+":"+x["directory_ccn"] for x in mixed_rows}==set(mixed.split("|"))
                assert [x for x in mixed_rows if x["directory_source"]=="nursing"]==[x for x in combined if x["directory_source"]+":"+x["directory_state"]+":"+x["directory_ccn"]==selected_keys[0]]
                mixed_hospital_rows=[x for x in mixed_rows if x["directory_source"]=="hospital"]
                assert all(x["provider_resolution"]=="Exact source record" and x["saved_edition"] for x in mixed_hospital_rows)
                rating=next(x for x in mixed_hospital_rows if x["metric"]=="CMS overall hospital quality rating")
                gen=ROOT/"web/cms-hospital-general/shards"/(hospital["state"]+".json")
                if gen.is_file():
                    raw=next(x for x in json.loads(gen.read_text())["rows"] if x[1]==hospital["ccn"])
                    assert rating["value"]==raw[3][11] and rating["source_reference"].startswith(str(raw[0])+":")
                    assert rating["evidence_state"]==("not_reported" if raw[3][11] in ("","Not Available") else "reported")
                else:assert rating["evidence_state"]=="source_unavailable" and rating["value"]==""
                hist=json.loads((ROOT/"web/hcris-capacity/hospital.json").read_text())["records"]
                expected=[x for x in hist if x["ccn"]==hospital["ccn"] and x["state"]==hospital["state"]]
                actual=[x for x in mixed_hospital_rows if x["evidence_section"]=="Historical cost-report capacity"]
                if expected:
                    assert {x["source_reference"]:(x["source_edition_or_fiscal_period"],x["value"]) for x in actual}=={x["report_key"]:(x["period_begin"]+" to "+x["period_end"],"" if x["measures"]["available_beds_at_period_end"] is None else str(x["measures"]["available_beds_at_period_end"])) for x in expected}
                else:assert len(actual)==1 and actual[0]["evidence_state"]=="no_report_in_published_cohort"
                assert any("EMTALA (overlaps hospital QCOR)" in x["metric"] for x in mixed_hospital_rows)
                check_hospital_hpt_brief(mixed_hospital_rows,hospital["state"],hospital["ccn"])
                bucket=hospital["state"]+"-"+str(sum(map(ord,hospital["ccn"]))%8)
                for pack,label in (("cms-qcor-hospital","Hospital QCOR"),("cms-qcor-emtala","EMTALA (overlaps hospital QCOR)")):
                    row=next(x for x in mixed_hospital_rows if x["metric"]==label+" deficiency-tag rows")
                    manifest=ROOT/"web"/pack/"manifest.json"
                    shard=ROOT/"web"/pack/"shards"/(bucket+".json")
                    if manifest.is_file():
                        pin=json.loads(manifest.read_text())["shards"].get(bucket)
                        if pin is None:expected_state,expected_value="no_retained_rows","0"
                        elif shard.is_file():
                            assert hashlib.sha256(shard.read_bytes()).hexdigest()==pin["sha256"]
                            record=json.loads(shard.read_text())["records"].get(hospital["ccn"])
                            if record is None:expected_state,expected_value="no_retained_rows","0"
                            elif record["directory_sources"]!=["hospital"]:expected_state,expected_value="association_unresolved",""
                            else:expected_state,expected_value="retained",str(sum(x[7]=="tag" for x in record["rows"]))
                        else:expected_state,expected_value="source_unavailable",""
                    else:expected_state,expected_value="source_unavailable",""
                    assert (row["evidence_state"],row["value"])==(expected_state,expected_value),(pack,row,expected_state,expected_value)
                if gen.is_file():
                    for kind in ("tag","memo"):
                        link_row=next(x for x in mixed_hospital_rows if x["source_reference"]=="row_kind="+kind and x["metric"].startswith("Hospital QCOR"))
                        if link_row["evidence_state"]=="retained":
                            assert "qcor_view=survey" in link_row["facilitysignal_url"] and "kind="+kind in link_row["facilitysignal_url"]
                    latest_link=next(x for x in mixed_hospital_rows if x["metric"]=="Most recent retained hospital QCOR survey date")
                    if latest_link["evidence_state"]=="reported":
                        assert "#hospital-finding?" in latest_link["facilitysignal_url"] and "ordinal=" in latest_link["facilitysignal_url"]
                capture("combined-mixed-provider-evidence-report")
                if width in (390,1440):
                    page.get_by_role("link",name="Open individual hospital evidence brief",exact=True).click();ready("hospital-brief")
                    expect(page.get_by_role("heading",name="Hospital evidence brief",exact=True)).to_be_visible()
                    expect(page.get_by_text(hospital["name"]+" · "+hospital["state"]+" · CMS "+hospital["ccn"],exact=True)).to_be_visible()
                    for heading in ("Historical regulatory evidence","CMS hospital general information","Historical price transparency enforcement","Historical cost-report capacity"):
                        expect(page.get_by_role("region",name=heading,exact=True)).to_be_visible()
                    with page.expect_download() as dl:page.get_by_role("button",name="Download hospital evidence brief CSV",exact=True).click()
                    with open(dl.value.path(),newline="",encoding="utf-8") as f:brief=list(csv.DictReader(f))
                    assert [{a:b for a,b in x.items() if a not in ("saved_name","saved_edition","provider_resolution")} for x in mixed_hospital_rows]==brief
                    capture("standalone-hospital-evidence-brief")
                    page.get_by_role("link",name="Back to combined evidence report",exact=True).click();ready("compare")
                    assert page.url==mixed_report_url
                    hpt_base=ROOT/"web/cms-hpt-enforcement"
                    if all((hpt_base/p).is_file() for p in ("manifest.json","shards/AL.json","shards/MS.json")):
                        for hpt_state,hpt_ccn in (("AL","010138"),("AL","010079"),("MS","250043")):
                            brief_url=BASE+"#hospital-brief?"+urlencode({"source":"hospital","state":hpt_state,"ccn":hpt_ccn})
                            page.goto(brief_url);ready("hospital-brief")
                            hpt_region=page.get_by_role("region",name="Historical price transparency enforcement",exact=True)
                            expect(hpt_region).to_be_visible()
                            with page.expect_download() as dl:page.get_by_role("button",name="Download hospital evidence brief CSV",exact=True).click()
                            with open(dl.value.path(),newline="",encoding="utf-8") as f:hpt_brief=list(csv.DictReader(f))
                            expected=check_hospital_hpt_brief(hpt_brief,hpt_state,hpt_ccn)
                            if hpt_ccn=="010138":
                                assert expected["Exact candidate historical action rows"]==("retained","4")
                                assert expected["Civil monetary penalty notice rows"]==("retained","1")
                                assert expected["Assigned action rows without a normalized date"]==("retained","2")
                                assert expected["Most recent qualified historical action date"]==("reported","2025-05-16")
                                capture("hospital-price-transparency-evidence-brief")
                                evidence=hpt_region.get_by_role("link",name="Open source_ordinal:6806;case_id:1388",exact=True)
                                evidence.focus();page.keyboard.press("Enter");ready("hpt-enforcement")
                                exact_row=next(r for r in hptstates["AL"] if r[0]==6806)
                                assert exact_row[2]=="1388" and exact_row[13]==[["hospital","AL","010138"]]
                                assert page.url==BASE+exact_hpt("AL",exact_row)
                                page.locator('#hpt-enforcement-history[data-ready="true"]').wait_for()
                                focused_rows=page.locator("#hpt-enforcement-results tbody tr")
                                expect(focused_rows).to_have_count(1)
                                expect(focused_rows.locator("td").first).to_have_text("6806")
                                page.go_back();ready("hospital-brief");assert page.url==brief_url
                            elif hpt_ccn=="010079":
                                assert expected["Most recent qualified historical action date"]==("date_not_reported","")
                            else:
                                assert expected["Exact candidate historical action rows"]==("association_unresolved","")
                                assert expected["Unresolved source rows (not attributed)"]==("retained","3")
                        page.goto(mixed_report_url);ready("compare")
                page.get_by_role("link",name="Open provider dossier",exact=True).last.click();ready("facility")
                if width in (390,1440):
                    dossier_url=page.url
                    page.get_by_role("link",name="Open hospital evidence brief",exact=True).click();ready("hospital-brief")
                    page.get_by_role("link",name="Back to provider dossier",exact=True).click();ready("facility")
                    assert page.url==dossier_url
                    if width==1440:
                        direct=page.context.browser.new_context(viewport={"width":1440,"height":900})
                        try:
                            standalone=direct.new_page()
                            standalone.goto(BASE+"#hospital-brief?"+urlencode({"source":"hospital","state":hospital["state"],"ccn":hospital["ccn"],"return":"https://example.invalid/"}))
                            expect(standalone.get_by_role("heading",name="Hospital evidence brief",exact=True)).to_be_visible()
                            assert standalone.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')") is None
                            expect(standalone.get_by_role("button",name="Download hospital evidence brief CSV",exact=True)).to_be_enabled()
                            expect(standalone.get_by_role("link",name="Back to provider dossier",exact=True)).to_have_attribute("href","#facility?"+urlencode({"source":"hospital","state":hospital["state"],"ccn":hospital["ccn"]}))
                        finally:direct.close()
                page.get_by_role("link",name="Back to research",exact=True).click();ready("compare")
                assert page.url==mixed_report_url
                page.get_by_role("link",name="Back to comparison",exact=True).click();ready("compare")
                assert page.url==mixed_compare_url
                assert page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")==original_storage

                # The report accepts the same exact home-care identities as their separate briefs.
                # Private payloads may be absent in checkout; restored/live must exercise all source families.
                home_keys=("home-health:MI:239074","hospice:CA:051689","hospice:AK:021500")
                home_saved=[]
                for qkey in home_keys:
                    family,st,ccn=qkey.split(":")
                    src=json.loads((ROOT/"web/public-directory"/(family+".json")).read_text())
                    r=next(x for x in src["records"] if x["state"]==st and x["ccn"]==ccn)
                    home_saved.append({"source":family,"state":st,"ccn":ccn,"name":r["name"],"release":{"home-health":"2026-10-21","hospice":"2026-11-20"}[family]})
                mixed_with_care="|".join([":".join((hospital["source"],hospital["state"],hospital["ccn"])),*home_keys])
                page.evaluate("v=>localStorage.setItem('facilitysignal.public.portfolio.v1',v)",json.dumps([hospital,*home_saved]))
                try:
                    page.goto(BASE+"#compare?"+urlencode({"records":mixed_with_care}));ready("compare")
                    page.get_by_role("link",name="Open combined facility evidence report",exact=True).click();ready("compare")
                    care_url=page.url
                    assert page.get_by_role("heading",name="Combined facility evidence report",exact=True).count()==1
                    assert page.get_by_text("Home-health and hospice surveys",exact=False).is_visible()
                    actions=page.get_by_role("heading",name="Report actions",exact=True)
                    scope_heading=page.get_by_role("heading",name="Evidence scope",exact=True)
                    export_button=page.get_by_role("button",name="Download combined evidence CSV",exact=True)
                    assert actions.bounding_box()["y"]<scope_heading.bounding_box()["y"]
                    if width==390:
                        box=export_button.bounding_box()
                        assert 0<=box["y"] and box["y"]+box["height"]<=page.viewport_size["height"]
                    with page.expect_download() as dl:page.get_by_role("button",name="Download combined evidence CSV",exact=True).click()
                    with open(dl.value.path(),newline="",encoding="utf-8") as f:
                        parsed=csv.DictReader(f);assert parsed.fieldnames[-1]=="reported_event_date";new=list(parsed)
                    assert {x["directory_source"]+":"+x["directory_state"]+":"+x["directory_ccn"] for x in new}==set(mixed_with_care.split("|"))
                    assert [{k:v for k,v in x.items() if k!="reported_event_date"} for x in new if x["directory_source"]=="hospital"]==mixed_hospital_rows
                    for pos,qkey in enumerate(home_keys):
                        family,st,ccn=qkey.split(":")
                        shown=[x for x in new if (x["directory_source"],x["directory_state"],x["directory_ccn"])==(family,st,ccn)]
                        assert shown and all(x["provider_resolution"]=="Exact source record" for x in shown)
                        page.get_by_role("link",name="Open individual home-care evidence brief",exact=True).nth(pos).click();ready("home-care-brief")
                        with page.expect_download() as dl:page.get_by_role("button",name="Download source-linked regulatory brief",exact=True).click()
                        with open(dl.value.path(),newline="",encoding="utf-8") as f:individual=list(csv.DictReader(f))
                        assert len(shown)==len(individual)
                        for x,y in zip(shown,individual):
                            assert (x["metric"],x["evidence_state"],x["source_dataset_or_form"],x["source_or_qualified_pack_sha256"],x["source_edition_or_fiscal_period"],x["reported_event_date"],x["source_reference"],x["facilitysignal_url"].split("#",1)[1])==(y["evidence_kind"],y["evidence_status"],y["source_id"],y["source_sha256"],y["source_period_or_capture"],y["reported_event_date"],y["source_reference"],y["evidence_path"][1:])
                        if hha_present and hospice_present:
                            # Independently checked against the pinned restored FS-032,
                            # FS-021, FS-181 and iQIES data, not the shared brief renderer.
                            exact_expected={
                                "home-health:MI:239074":(
                                    (("63897-H1","2024-08-01"),("5EBA3-H1","2023-01-18"),("H0GN-H3","2021-10-27")),
                                    (("2","2026-11-24"),),"40378"),
                                "hospice:CA:051689":(
                                    (("1DFAB2-H2","2026-01-22"),("1DFAB2-H1","2025-12-18")),
                                    (("295","2025-07-25"),),"4572"),
                                "hospice:AK:021500":(
                                    (("65912-H2","2025-05-05"),("65912-H1","2025-03-13"),
                                     ("OZL112","2022-07-12"),("OZL111","2022-05-20")),(),"3159"),
                            }
                            surveys,notices,ordinal=exact_expected[qkey]
                            assert tuple((x["source_reference"],x["reported_event_date"]) for x in shown if x["evidence_state"]=="exact_historical_group")==surveys
                            assert tuple((x["source_reference"],x["reported_event_date"]) for x in shown if x["evidence_state"]=="exact_historical_row")==notices
                            assert [x["source_reference"] for x in shown if x["evidence_state"]=="exact_historical_registry_observation"]==[ordinal]
                            assert len(shown)==len(surveys)+max(1,len(notices))+1
                            if not notices:
                                assert [x["evidence_state"] for x in shown if x["source_dataset_or_form"]=="FS-181"]==["no_match"]
                        page.go_back();ready("compare");assert page.url==care_url
                    page.reload();ready("compare");assert page.url==care_url
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    capture("combined-home-care-facility-evidence-report")
                    public_link=page.get_by_role("link",name="Open shareable public report",exact=True).get_attribute("href")
                    raw=parse_qs(public_link.split("?",1)[1])
                    assert list(raw)==["providers"]
                    shared_keys=raw["providers"][0].split("|")
                    assert [":".join(x.split(":")[:3]) for x in shared_keys]==mixed_with_care.split("|")
                    assert all(re.fullmatch(r"[a-f0-9]{64}",x.split(":")[3]) for x in shared_keys)
                    shared_ctx=page.context.browser.new_context(viewport={"width":width,"height":900},accept_downloads=True,service_workers="block")
                    try:
                        shared_ctx.add_init_script("localStorage.setItem('facilitysignal.public.portfolio.v1','invalid-portfolio-test-sentinel');")
                        shared=shared_ctx.new_page()
                        def shared_ready():
                            shared.locator("#content[data-ready=compare]").wait_for(timeout=30000)
                            expect(shared.get_by_role("button",name="Download combined evidence CSV",exact=True)).to_be_enabled()
                        shared.goto(BASE+public_link);shared_ready()
                        expect(shared.get_by_text("No portfolio is needed.",exact=False)).to_be_visible()
                        with shared.expect_download() as sh:shared.get_by_role("button",name="Download combined evidence CSV",exact=True).click()
                        with open(sh.value.path(),newline="",encoding="utf-8") as f:
                            public_reader=csv.DictReader(f)
                            assert not set(public_reader.fieldnames)&{"saved_name","saved_edition"}
                            assert list(public_reader)==[{k:v for k,v in row.items() if k not in ("saved_name","saved_edition")} for row in new]
                        assert shared.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                        shared.screenshot(path=OUT/f"{width}-portable-public-facility-evidence-report.png")
                        shared.get_by_role("link",name="Open individual hospital evidence brief",exact=True).click()
                        shared.get_by_role("link",name="Back to combined evidence report",exact=True).click();shared_ready()
                        assert shared.url==BASE+public_link
                        shared.reload();shared_ready()
                        for family_context in ("home-health-MI-239074","hospice-AK-021500"):
                            care=shared.locator("#portfolio-brief-"+family_context)
                            # The named table and its provider actions are in the same panel.
                            care.locator("xpath=..").get_by_role("link",name="Open individual home-care evidence brief",exact=True).click()
                            shared.locator("#content[data-ready=home-care-brief]").wait_for(timeout=30000)
                            back=shared.get_by_role("link",name="Back to combined evidence report",exact=True)
                            assert back.get_attribute("href")==public_link
                            shared.reload()
                            shared.locator("#content[data-ready=home-care-brief]").wait_for(timeout=30000)
                            expect(back).to_be_visible()
                            back.click();shared_ready()
                            assert shared.url==BASE+public_link
                        shared.goto(BASE+public_nursing_link);shared_ready()
                        shared.get_by_role("link",name="Open individual evidence brief",exact=True).click()
                        shared.locator("#content[data-ready=facility-brief]").wait_for(timeout=30000)
                        nursing_back=shared.get_by_role("link",name="Back to combined evidence report",exact=True)
                        assert nursing_back.get_attribute("href")==public_nursing_link
                        nursing_brief_url=shared.url
                        shared.goto(nursing_brief_url+"&"+urlencode({"return":public_nursing_link}))
                        shared.locator("#content[data-ready=facility-brief]").wait_for(timeout=30000)
                        expect(nursing_back).to_have_count(0)
                        expect(shared.get_by_role("link",name="Back to provider dossier",exact=True)).to_be_visible()
                        shared.goto(nursing_brief_url)
                        shared.locator("#content[data-ready=facility-brief]").wait_for(timeout=30000)
                        nursing_back.click();shared_ready()
                        assert shared.url==BASE+public_nursing_link
                        assert shared.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")=="invalid-portfolio-test-sentinel"
                        stale=shared_keys[0][:-1]+("0" if shared_keys[0][-1]!="0" else "1")
                        shared.goto(BASE+"#compare?"+urlencode({"providers":"|".join([stale,*shared_keys[1:]])}))
                        expect(shared.get_by_text("A directory edition in this link is no longer published",exact=False)).to_be_visible()
                        assert not shared.get_by_role("button",name="Download combined evidence CSV",exact=True).count()
                        shared.goto(BASE+public_link+"&providers="+raw["providers"][0])
                        expect(shared.get_by_text("Invalid shareable evidence report link",exact=True)).to_be_visible()
                    finally:
                        shared_ctx.close()
                finally:
                    page.evaluate("v=>localStorage.setItem('facilitysignal.public.portfolio.v1',v)",original_storage)
                page.goto(compare_url);ready("compare")
            page.get_by_role("link",name="Back to portfolio",exact=True).click();ready("portfolio")
            assert portfolio.locator('select[name=source]').input_value()=="nursing"
            assert portfolio.locator('select[name=state]').input_value()=="AZ"
            portfolio.locator('select[name=state]').select_option("AK")
            portfolio.get_by_role("button",name="Filter portfolio").click();ready("portfolio")
            assert portfolio.get_by_text("No saved records match these filters.",exact=True).count()==1
            assert portfolio.get_by_role("button",name="Compare selected").is_disabled()
            capture("portfolio-empty-scope")
            portfolio.get_by_role("link",name="Reset portfolio filters").click();ready("portfolio")
            assert portfolio.locator("tbody tr").count()==41
            assert page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")==original_storage
            page.goto(BASE+"#portfolio?state=INVALID");ready("error")
            assert page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")==original_storage
            page.goto(BASE+"#directory?source=nursing&min=100&reported=known&sort=capacity_desc");ready("directory")
            capacity_export=directory_download("Export matching directory evidence")
            nursing_source=json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"]
            capacity_expected={(r["state"],r["ccn"]):r for r in nursing_source if str(r.get("capacity","")).strip().isdigit() and int(r["capacity"])>=100}
            assert len(capacity_export)==len(capacity_expected) and {(r["state"],r["ccn"]) for r in capacity_export}==set(capacity_expected)
            assert all(r["capacity_source_literal"]==directory_safe(capacity_expected[(r["state"],r["ccn"])]["capacity"]) and int(r["reported_capacity"])==int(capacity_expected[(r["state"],r["ccn"])]["capacity"]) and r["capacity_evidence"]=="reported_numeric" and r["capacity_unit"]=="Certified beds" for r in capacity_export)
            data=json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"]
            expected=[r for r in data if str(r["capacity"]).strip().isdigit() and int(r["capacity"])>=100]
            assert page.get_by_text(f"{len(expected):,} matching source records",exact=True).count()==1
            page.goto(BASE+"#directory?source=nursing&reported=unknown");ready("directory")
            unknown_export=directory_download("Export matching directory evidence")
            unknown_expected={(r["state"],r["ccn"]):r for r in nursing_source if not str(r.get("capacity","")).strip().isdigit()}
            assert len(unknown_export)==len(unknown_expected)==11
            assert {(r["state"],r["ccn"]) for r in unknown_export}==set(unknown_expected)
            assert all(r["reported_capacity"]=="" and r["capacity_evidence"]=="missing_or_nonnumeric" and r["capacity_source_literal"]==directory_safe(unknown_expected[(r["state"],r["ccn"])].get("capacity")) for r in unknown_export)
            page.goto(BASE+"#directory?source=dialysis&min=0&max=0");ready("directory")
            zero_export=directory_download("Export matching directory evidence")
            dialysis_source=json.loads((ROOT/"web/public-directory/dialysis.json").read_text())["records"]
            zero_expected={(r["state"],r["ccn"]) for r in dialysis_source if str(r.get("capacity","")).strip()=="0"}
            assert len(zero_export)==len(zero_expected)==147 and {(r["state"],r["ccn"]) for r in zero_export}==zero_expected
            assert all(r["reported_capacity"]=="0" and r["capacity_evidence"]=="reported_numeric" and r["capacity_unit"]=="Dialysis stations" for r in zero_export)
            page.goto(BASE+"#directory?source=hospital&min=1");ready("error")
            assert page.get_by_text("Choose one capacity-qualified category",exact=False).count()==1
            page.goto(BASE+"#directory?source=home-health&state=AK");ready("directory")
            page.get_by_role("link",name="Research community services").click();ready("community-services")
            page.goto(BASE+"#community-services?source=home-health&service=Nursing+Care&value=yes");ready("community-services")
            assert page.get_by_role("heading",name="10,208 matching source records",exact=True).count()==1
            page.goto(BASE+"#community-services?source=home-health&state=AK&service=Nursing+Care&value=yes");ready("community-services")
            flags=json.loads((ROOT/"web/hha-service-evidence.json").read_text())["records"]
            zip_counts=json.loads((ROOT/"web/home-health-service-zip-counts.json").read_text())["records"]
            actual={k.split(":")[1] for k,v in flags.items() if k.startswith("AK:") and v["Nursing Care"]=="yes"}
            assert page.get_by_role("heading",name=f"{len(actual):,} matching source records",exact=True).count()==1
            with page.expect_download() as dl:page.get_by_role("button",name="Export matching evidence",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exported=list(csv.DictReader(f))
            assert {r["CCN"] for r in exported}==actual
            assert all(r["Nursing Care"]=="Reported yes" and int(r["Matched historical ZIP count"])==zip_counts[r["CCN"]] for r in exported)
            capture("community-services")
            page.goto(BASE+"#facility?source=home-health&state=AK&ccn=027002");ready("facility")
            sec=page.locator(".panel").filter(has=page.get_by_role("heading",name="Historical service ZIP coverage",exact=True))
            assert sec.get_by_text("1",exact=True).count()==1
            flags_panel=page.locator(".panel").filter(has=page.get_by_role("heading",name="Reported home health services",exact=True))
            assert flags_panel.get_by_text("Reported yes",exact=True).count()==6
            page.goto(BASE+"#community-services?source=hospice&zip=missing");ready("community-services")
            assert page.get_by_role("heading",name="680 matching source records",exact=True).count()==1
            page.goto(BASE+"#facility?source=hospice&state=AZ&ccn=001500");ready("facility")
            sec=page.locator(".panel").filter(has=page.get_by_role("heading",name="Historical service ZIP coverage",exact=True))
            assert sec.get_by_text("96",exact=True).count()==1
            page.route("**/web/hospice-service-zip-counts.json?*",lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("facility")
            assert page.get_by_text("Qualified coverage evidence unavailable; no ZIP count inferred.").count()==1
            page.unroute("**/web/hospice-service-zip-counts.json?*")
            page.goto(BASE+"#directory?source=dialysis");ready("directory")
            page.get_by_role("link",name="Research dialysis services",exact=True).click();ready("dialysis-services")
            assert page.get_by_role("heading",name="2,194 matching source records",exact=True).count()==1
            page.goto(BASE+"#dialysis-services?field=hmdlys_srvc_sw&value=reported_yes");ready("dialysis-services")
            assert page.get_by_role("heading",name="2,043 matching source records",exact=True).count()==1
            page.goto(BASE+"#dialysis-services?field=sp_home_trng_sprt_pd_sw&value=reported_yes");ready("dialysis-services")
            assert page.get_by_role("heading",name="981 matching source records",exact=True).count()==1
            capture("dialysis-services")
            with page.expect_download() as dl:page.get_by_role("button",name="Export matching evidence",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exported=list(csv.DictReader(f))
            pd=json.loads((ROOT/"web/dialysis-home-pd-evidence.json").read_text())["records"]
            assert {r["CCN"] for r in exported}=={k for k,v in pd.items() if v=="reported_yes"}
            assert all(r["Continued home peritoneal dialysis evidence"]=="Reported yes" and r["iQIES period"]=="2026-07-01/2026-09-30" for r in exported)
            r=next(r for r in json.loads((ROOT/"web/public-directory/dialysis.json").read_text())["records"] if (r["state"],r["ccn"])==("AL","012306") and pd.get(r["ccn"])=="reported_yes")
            page.goto(BASE+"#facility?source=dialysis&state="+r["state"]+"&ccn="+r["ccn"]);ready("facility")
            section=page.locator(".panel").filter(has=page.get_by_role("heading",name="Historical iQIES dialysis services",exact=True))
            assert section.get_by_text("Continued home peritoneal dialysis",exact=True).count()==1
            assert section.get_by_text("Continued home peritoneal dialysis",exact=True).locator("..").locator("dd").inner_text()=="Reported yes"
            directory_file=ROOT/"web/public-directory/dialysis.json"
            base_file=ROOT/"web/dialysis-service-evidence.json"
            home_file=ROOT/"web/dialysis-home-pd-evidence.json"
            base_pack=json.loads(base_file.read_text())
            def exact_dialysis_download(provider, pd_missing=False):
                button=section.get_by_role("button",name="Download exact iQIES evidence",exact=True)
                with page.expect_download() as event: button.click()
                filename="facilitysignal-dialysis-iqies-"+provider["state"]+"-"+provider["ccn"]+".csv"
                assert event.value.suggested_filename==filename
                with open(event.value.path(),newline="",encoding="utf-8") as fd: exact_rows=list(csv.DictReader(fd))
                fields=["dlys_stn_cnt","hmdlys_srvc_sw","prtnl_dlys_srvc_sw","home_trng_sprt_only_srvc_sw","sp_home_trng_sprt_pd_sw"]
                assert [x["Observation field"] for x in exact_rows]==fields and len(exact_rows)==5
                ccn=provider["ccn"]
                for idx,x in enumerate(exact_rows):
                    field=fields[idx];home=idx==4
                    status=("unavailable" if pd_missing else pd[ccn]) if home else base_pack["records"][ccn][field]["state"]
                    value=str(base_pack["records"][ccn][field]["count"]) if status=="reported_count" else {"reported_yes":"yes","reported_no":"no"}.get(status,"")
                    payload="" if home and pd_missing else hashlib.sha256((home_file if home else base_file).read_bytes()).hexdigest()
                    assert (x["Provider category"],x["Reported jurisdiction"],x["CCN"],x["Provider"])==("dialysis",provider["state"],ccn,provider["name"])
                    assert (x["Directory release"],x["Directory SHA-256"])==("2026-10-28",hashlib.sha256(directory_file.read_bytes()).hexdigest())
                    assert (x["Source period"],x["Source SHA-256"],x["Dictionary SHA-256"],x["Public evidence payload SHA-256"])==(base_pack["period"],base_pack["source_sha256"],base_pack["dictionary_sha256"],payload)
                    assert (x["Evidence state"],x["Reported value"])==(status,value)
            assert (r["state"], r["ccn"])==("AL","012306")
            exact_dialysis_download(r)
            if width in (390,1440): capture("dialysis-dossier-evidence-export")
            page.route("**/web/dialysis-home-pd-evidence.json?*",lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("facility")
            assert section.get_by_text("Source unavailable",exact=True).count()==1
            exact_dialysis_download(r,pd_missing=True)
            base_pack_refused=None
            if width in (390,1440):
                base_bad="**/web/dialysis-service-evidence.json?*"
                base_intercepts=[]
                def corrupt_dialysis_base(route):
                    base_intercepts.append(route.request.url)
                    route.fulfill(status=200,body="{}")
                page.route(base_bad,corrupt_dialysis_base)
                page.reload();ready("facility")
                refusal=page.get_by_text("Qualified iQIES evidence unavailable; no service value inferred.",exact=True)
                refusal.wait_for(state="visible")
                assert base_intercepts
                assert page.get_by_role("button",name="Download exact iQIES evidence",exact=True).count()==0
                page.unroute(base_bad)
                page.reload();ready("facility")
                assert section.get_by_text("Source unavailable",exact=True).count()==1
                base_pack_refused=True
            dialysis_exact_dossier_checks.append({"width":width,"provider":["dialysis","AL","012306"],
                "exact_csv_rows":5,"directory_and_source_hashes":True,"partial_pd_failure":True,"base_pack_refused":base_pack_refused})
            page.goto(BASE+"#dialysis-services?field=sp_home_trng_sprt_pd_sw&value=reported_yes");ready("error")
            page.unroute("**/web/dialysis-home-pd-evidence.json?*")
            page.reload();ready("dialysis-services")
            page.goto(BASE+"#historical-reports?source=hospital");ready("historical-reports")
            assert page.get_by_role("heading",name="3,561 matching historical reports",exact=True).count()==1
            # Both CMS records are valid for one facility but have distinct fiscal periods.
            public_period_path=BASE+"#historical-report?source=hospital&state=CA&ccn=050855&report=775808"
            page.goto(public_period_path);ready("historical-report")
            expect(page.get_by_role("heading",name="Historical cost report 775808",exact=True)).to_be_visible()
            page.goto(public_period_path+"&report=810697");ready("error")
            expect(page.get_by_text("Invalid or ambiguous exact historical report link. No different report was substituted.",exact=True)).to_be_visible()
            assert page.get_by_role("button",name="Export exact report",exact=True).count()==0
            page.go_back();ready("historical-report")
            assert page.url==public_period_path
            expect(page.get_by_role("heading",name="Historical cost report 775808",exact=True)).to_be_visible()
            page.goto(BASE+"#historical-reports?source=nursing&ccn="+report["ccn"]);ready("historical-reports")
            assert page.get_by_role("heading",name="1 matching historical reports",exact=True).count()==1
            assert page.get_by_text(report["report_key"],exact=True).count()==1
            with page.expect_download() as dl:page.get_by_role("button",name="Export matching reports",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exported=list(csv.DictReader(f))
            assert len(exported)==1 and exported[0]["Report key"]==report["report_key"]
            assert exported[0]["Period begin"]==report["period_begin"] and exported[0]["Period end"]==report["period_end"]
            assert exported[0]["Available beds at period end"]==str(report["measures"]["available_beds_at_period_end"])
            capture("historical-reports")
            if width in (390,1440):
                brief_id={"source":"nursing","state":report["state"],"ccn":report["ccn"]}
                facility_path=BASE+"#facility?"+urlencode(brief_id)
                page.goto(facility_path);ready("facility")
                prior_saves=page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")
                page.get_by_role("link",name="Open due diligence brief",exact=True).click();ready("facility-brief")
                brief_url=page.url
                assert page.get_by_role("heading",name="Nursing facility evidence brief",exact=True).count()==1
                expect(page.get_by_role("region",name="Historical regulatory evidence",exact=True)).to_be_visible()
                capture("nursing-facility-evidence-brief")
                with page.expect_download() as brief_dl:page.get_by_role("button",name="Download evidence brief CSV",exact=True).click()
                with open(brief_dl.value.path(),newline="",encoding="utf-8") as f:brief_export=list(csv.DictReader(f))
                assert all((x["directory_state"],x["directory_ccn"])==(report["state"],report["ccn"]) for x in brief_export)
                pin_dir=ROOT/"web/cms-nursing-regulatory"
                bucket=report["state"]+"-"+str(sum(map(ord,report["ccn"]))%8)
                brief_manifest=json.loads((pin_dir/"manifest.json").read_bytes())
                raw=(pin_dir/"shards"/(bucket+".json")).read_bytes()
                assert hashlib.sha256(raw).hexdigest()==brief_manifest["shards"][bucket]["sha256"]
                source_rows=json.loads(raw)["records"][report["ccn"]]
                count_records=[x for x in brief_export if x["unit"]=="source rows"]
                assert {x["source_reference"]:int(x["value"]) for x in count_records}=={k:len(v) for k,v in source_rows.items()}
                assert all(x["source_or_qualified_pack_sha256"]==brief_manifest["sources"][x["source_reference"]]["source_sha256"] for x in count_records)
                cycle_bytes=(ROOT/"web/nursing-cycle1-fire-summary.json").read_bytes()
                assert hashlib.sha256(cycle_bytes).hexdigest()=="7013f208cc98eee164bb67e52b53289012a8a9b004407fda88c5ced255dca5d8"
                cycle_data=json.loads(cycle_bytes)
                expected_cycle=cycle_data["records"][report["ccn"]]
                brief_cycle={x["metric"]:x for x in brief_export if x["evidence_section"]=="Cycle 1 fire safety summary"}
                assert len(brief_cycle)==2
                count=brief_cycle["Reported fire safety deficiencies"]
                assert count["value"]==("" if expected_cycle is None else str(expected_cycle))
                assert count["evidence_state"]==("not_reported" if expected_cycle is None else "reported_zero" if expected_cycle==0 else "reported")
                assert count["source_or_qualified_pack_sha256"]==cycle_data["source_sha256"]
                process=brief_cycle["Publisher processing date"]
                assert process["value"]==cycle_data["processing_date"] and process["unit"]=="processing date, not inspection date"
                brief_cycle_region=page.get_by_role("region",name="Cycle 1 fire safety summary",exact=True)
                expect(brief_cycle_region).to_be_visible()
                assert page.get_by_text("Opening in Excel?",exact=False).count()==1
                brief_cycle_region.scroll_into_view_if_needed()
                capture("nursing-brief-cycle1-fire")
                brief_cycle_region.get_by_role("link",name="Open Processing date",exact=True).click();ready("facility")
                assert "cycle1_focus=1" in page.url
                inspect_cycle=page.locator("#nursing-cycle1-fire-summary")
                assert inspect_cycle.get_by_text(cycle_data["processing_date"],exact=True).count()==1
                assert inspect_cycle.get_by_text("Cycle 1 is the newest cycle",exact=False).count()==1
                page.get_by_role("link",name="Back to research",exact=True).click();ready("facility-brief")
                assert page.url==brief_url
                page.route("**/web/nursing-cycle1-fire-summary.json?*",lambda route:route.fulfill(status=200,body="{}"))
                page.reload();ready("facility-brief")
                assert brief_cycle_region.get_by_text("Source unavailable or not verified",exact=True).count()==4
                expect(page.get_by_role("region",name="Historical regulatory evidence",exact=True)).to_be_visible()
                page.unroute("**/web/nursing-cycle1-fire-summary.json?*")
                page.reload();ready("facility-brief")
                history=[x for x in brief_export if x["source_reference"]==report["report_key"] and x["source_dataset_or_form"]=="CMS-2540-10"]
                assert {x["unit"]:x["value"] for x in history}=={unit:"" if report["measures"][key] is None else str(report["measures"][key]) for unit,key in (("beds","available_beds_at_period_end"),("bed days","available_bed_days"))}
                assert all(x["source_edition_or_fiscal_period"]==report["period_begin"]+" to "+report["period_end"] for x in history)
                page.get_by_role("link",name="Open "+report["report_key"],exact=True).first.click();ready("historical-report")
                page.get_by_role("link",name="Back to historical research",exact=True).click();ready("facility-brief")
                assert page.url==brief_url and page.evaluate("localStorage.getItem('facilitysignal.public.portfolio.v1')")==prior_saves
                page.route("**/web/cms-nursing-regulatory/manifest.json?*",lambda route:route.fulfill(status=200,body="{}"))
                page.reload();ready("facility-brief")
                assert page.get_by_role("region",name="Historical regulatory evidence",exact=True).get_by_text("Source unavailable or not verified",exact=True).count()==22
                assert page.get_by_role("region",name="Historical cost-report capacity",exact=True).get_by_role("link",name="Open "+report["report_key"],exact=True).count()>0
                page.unroute("**/web/cms-nursing-regulatory/manifest.json?*")
                page.goto(BASE+"#facility-brief?"+urlencode({**brief_id,"source":"hospital"}));ready("error")
            cycle=json.loads((ROOT/"web/nursing-cycle1-fire-summary.json").read_text())["records"]
            nursing_directory=json.loads((ROOT/"web/public-directory/nursing.json").read_text())["records"]
            page.goto(BASE+"#regulatory?cycle=zero");ready("regulatory")
            assert page.get_by_role("heading",name="2,506 matching source records",exact=True).count()==1
            page.goto(BASE+"#regulatory?cycle=missing");ready("regulatory")
            assert page.get_by_role("heading",name="3 matching source records",exact=True).count()==1
            page.goto(BASE+"#regulatory?cycle=positive&state=AZ");ready("regulatory")
            actual={r["ccn"] for r in nursing_directory if r["state"]=="AZ" and cycle[r["ccn"]] is not None and cycle[r["ccn"]]>0}
            assert page.get_by_role("heading",name=f"{len(actual):,} matching source records",exact=True).count()==1
            with page.expect_download() as dl:page.get_by_role("button",name="Export matching evidence",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:reg=list(csv.DictReader(f))
            assert {r["CCN"] for r in reg}==actual
            assert all(int(r["Cycle 1 deficiencies"])==cycle[r["CCN"]] and r["Processing date"]=="2026-10-01" for r in reg)
            capture("regulatory")
            if width in (390,1440):
                portfolio_key="facilitysignal.public.portfolio.v1"
                prior_portfolio=page.evaluate("(key)=>localStorage.getItem(key)",portfolio_key)
                page.evaluate("(key)=>localStorage.removeItem(key)",portfolio_key)
                return_scope={"cycle":"positive","state":"AZ","min_cycle":"1","page":"2"}
                page.goto(BASE+"#regulatory?"+urlencode(return_scope));ready("regulatory")
                with page.expect_download() as before_download:page.get_by_role("button",name="Export matching evidence",exact=True).click()
                original_csv=Path(before_download.value.path()).read_bytes()
                choices=page.get_by_role("checkbox",name=re.compile("^Select "))
                compare_action=page.get_by_role("button",name="Save & compare selected nursing records",exact=True)
                assert choices.count()>=5 and compare_action.is_disabled()
                exact_ccns=[choices.nth(i).get_attribute("aria-label").split()[-1] for i in range(2)]
                assert len(set(exact_ccns))==2 and set(exact_ccns)<=actual
                choices.nth(0).focus();page.keyboard.press("Space")
                assert compare_action.is_disabled()
                choices.nth(1).check()
                assert compare_action.is_enabled()
                for i in range(2,5):choices.nth(i).check()
                assert compare_action.is_disabled()
                for i in range(2,5):choices.nth(i).uncheck()
                compare_action.scroll_into_view_if_needed();capture("regulatory-search-comparison-selected")
                compare_action.click();ready("compare")
                assert page.get_by_role("heading",name="Compare exact source records",exact=True).count()==1
                comparable=page.evaluate("(key)=>JSON.parse(localStorage.getItem(key))",portfolio_key)
                assert {(x["source"],x["state"],x["ccn"]) for x in comparable}=={("nursing","AZ",c) for c in exact_ccns}
                old_url=page.url
                page.get_by_role("link",name="Compare dates across saved nursing facilities",exact=True).click();ready("compare")
                assert page.url!=old_url
                link_back=page.get_by_role("link",name="Back to nursing regulatory results",exact=True)
                assert link_back.count()==1
                link_back.scroll_into_view_if_needed();capture("regulatory-search-comparison-return")
                link_back.click();ready("regulatory")
                assert all(k+"="+v in page.url.split("#",1)[1] for k,v in return_scope.items())
                assert page.get_by_text(re.compile("^Page 2 of ")).count()==1
                with page.expect_download() as after_download:page.get_by_role("button",name="Export matching evidence",exact=True).click()
                assert Path(after_download.value.path()).read_bytes()==original_csv
                page.evaluate("([key,val])=>val===null?localStorage.removeItem(key):localStorage.setItem(key,val)",[portfolio_key,prior_portfolio])
            r=next(r for r in nursing_directory if cycle[r["ccn"]]==0)
            page.goto(BASE+"#facility?source=nursing&state="+r["state"]+"&ccn="+r["ccn"]);ready("facility")
            sec=page.locator(".panel").filter(has=page.get_by_role("heading",name="Fire safety survey summary — cycle 1",exact=True))
            assert sec.get_by_text("0 (reported zero)",exact=True).count()==1
            sec.scroll_into_view_if_needed();capture("survey-summary")
            page.route("**/web/nursing-cycle1-fire-summary.json?*",lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("facility")
            assert sec.get_by_text("Qualified survey summary unavailable; no count or compliance status inferred.",exact=True).count()==1
            page.unroute("**/web/nursing-cycle1-fire-summary.json?*")
            page.goto(BASE+"#regulatory?scope=portfolio");ready("regulatory")
            assert page.get_by_role("heading",name="40 matching source records",exact=True).count()==1
            county=json.loads((ROOT/"web/fema-county-reference.json").read_text())
            page.goto(BASE+"#counties?state=AL&hazard=WFIR");ready("counties")
            expected_counties=[r for r in county["counties"] if r[1]=="AL"]
            assert page.get_by_role("heading",name=f"{len(expected_counties):,} matching county records",exact=True).count()==1
            capture("county-reference")
            page.goto(BASE+"#counties?state=AL&hazard=WFIR&fips=01001");ready("counties")
            r=next(r for r in county["counties"] if r[0]=="01001")
            assert page.locator("tbody tr").count()==19
            expected=county["rating_literals"][county["rating_alphabet"].index(r[4][17])]
            assert page.locator("tbody tr").filter(has=page.get_by_text("Wildfire",exact=True)).locator("td").nth(1).inner_text()==expected
            with page.expect_download() as dl:page.get_by_role("button",name="Export county ratings",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exported=list(csv.DictReader(f))
            assert len(exported)==19 and all(x["FIPS"]=="01001" for x in exported)
            capture("county-detail")
            page.get_by_role("link",name="Back to county results",exact=True).click();ready("counties")
            assert page.get_by_role("heading",name=f"{len(expected_counties):,} matching county records",exact=True).count()==1
            page.goto(BASE+"#commercial?context=dialysis-water&state=AZ");ready("commercial")
            data=json.loads((ROOT/"web/institutional-evidence.json").read_text())["sources"]["dialysis"]
            i=data["fields"].index("in_center_hemodialysis")+2
            actual={r[0] for r in data["records"] if r[1]=="AZ" and r[i]=="reported_yes"}
            assert page.get_by_role("heading",name=f"{len(actual):,} matching source records",exact=True).count()==1
            with page.expect_download() as dl:page.get_by_role("button",name="Export matching evidence",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exported=list(csv.DictReader(f))
            assert {r["CCN"] for r in exported}==actual
            assert all(r["Source value"]=="Reported yes" and r["Source"]=="dialysis" for r in exported)
            page.locator("tbody").last.scroll_into_view_if_needed();capture("commercial")
            page.goto(BASE+"#commercial?context=fire-protection&state=AZ");ready("commercial")
            expected={r["ccn"] for r in nursing_directory if r["state"]=="AZ" and cycle[r["ccn"]] is not None and cycle[r["ccn"]]>0}
            assert page.get_by_role("heading",name=f"{len(expected):,} matching source records",exact=True).count()==1
            # Classify retained source absence separately from an explicit no/zero.
            source_facts=lambda: page.locator("section.panel").filter(has=page.get_by_role("heading",name="Criterion coverage before cohort selection",exact=True))
            def criterion_fact(title,value):
                fact=source_facts().locator("dl.facts > div").filter(has=page.get_by_text(title,exact=True))
                expect(fact.locator("dd")).to_have_text(value)
            az_values=[cycle[r["ccn"]] for r in nursing_directory if r["state"]=="AZ"]
            criterion_fact("Meets the reported criterion",f"{len(expected):,}")
            criterion_fact("Reported zero in this cycle",f"{sum(v==0 for v in az_values):,}")
            criterion_fact("Missing or unknown",f"{sum(v is None for v in az_values):,}")
            criterion_fact("Criterion source","tbry-pc2d · 2026-10-28")
            criterion_fact("CMS processing date","2026-10-01")
            criterion_case={"width":width,"az_fire_matched":len(expected),"az_fire_reported_zero":sum(v==0 for v in az_values),
                            "az_fire_missing":sum(v is None for v in az_values),"az_dialysis_export_rows":len(actual),
                            "catalog":"tbry-pc2d","catalog_edition":"2026-10-28","processing_date":"2026-10-01",
                            "distinct_reported_zero_missing_and_dash":False,"history_and_unavailable_export":False,
                            "zero_result_jurisdiction_note":False}
            if width in (390,1440):
                assert next(r for r in nursing_directory if r["ccn"]=="025039")["state"]=="AK" and cycle["025039"]==0
                assert next(r for r in nursing_directory if r["ccn"]=="215373")["state"]=="MD" and cycle["215373"] is None
                page.goto(BASE+"#commercial?context=fire-protection&state=AK&q=025039");ready("commercial")
                criterion_fact("Reported zero in this cycle","1")
                criterion_fact("Missing or unknown","0")
                expect(page.get_by_role("button",name="Export matching evidence",exact=True)).to_be_disabled()
                page.goto(BASE+"#commercial?context=fire-protection&state=MD&q=215373");ready("commercial")
                criterion_fact("Reported zero in this cycle","0")
                criterion_fact("Missing or unknown","1")
                expect(page.get_by_role("heading",name="0 matching source records",exact=True)).to_be_visible()
                expect(page.get_by_role("button",name="Export matching evidence",exact=True)).to_be_disabled()
                expect(page.get_by_text("No matching source records to group by jurisdiction.",exact=True)).to_be_visible()
                expect(page.get_by_role("columnheader",name="Reported jurisdiction",exact=True)).to_have_count(0)
                source_facts().scroll_into_view_if_needed()
                capture("commercial-criterion-missing")
                page.go_back();ready("commercial")
                criterion_fact("Reported zero in this cycle","1")
                assert "q=025039" in page.url
                page.go_forward();ready("commercial")
                criterion_fact("Missing or unknown","1")
                page.reload();ready("commercial")
                criterion_fact("Missing or unknown","1")
                service=json.loads((ROOT/"web/hha-service-evidence.json").read_text())
                assert service["records"]["AK:027306"]["Nursing Care"]=="dash_marker"
                page.goto(BASE+"#commercial?context=community-health&state=AK&q=027306");ready("commercial")
                criterion_fact("Reported no","0")
                criterion_fact("Missing or unknown","1")
                criterion_fact("Criterion source","6jpm-sxkc · 2026-10-21")
                expect(page.get_by_role("button",name="Export matching evidence",exact=True)).to_be_disabled()
                criterion_case["distinct_reported_zero_missing_and_dash"]=True
                criterion_case["history_and_unavailable_export"]=True
                criterion_case["zero_result_jurisdiction_note"]=True
            commercial_criterion_checks.append(criterion_case)
            system_checks.append(check_system_research(b,width,regroot,regmanifest))
            page.goto(BASE+"#evidence?topic=compliance-research");ready("evidence")
            assert page.get_by_role("heading",name="VA emergency department reporting coverage (OP-22)",exact=True).count()==1
            page.goto(BASE+"#evidence");ready("evidence")
            assert page.locator("#research-coverage").get_by_role("link",name="Hospital QCOR surveys and tags",exact=True).count()==1
            assert page.locator("#research-coverage").get_by_role("link",name="Hospital patient experience",exact=True).count()==1
            assert page.locator("#research-coverage").get_by_role("link",name="Healthcare-associated infections — Hospital measures",exact=True).count()==1
            assert page.get_by_role("link",name="Browse regulatory evidence",exact=True).count()==1
            assert page.get_by_role("link",name="Browse county ratings",exact=True).count()==1
            assert page.get_by_role("link",name="Browse dialysis data",exact=True).count()==1
            assert page.get_by_role("link",name="Browse nursing reports",exact=True).count()==1
            capture("evidence")
            page.locator("#research-coverage").screenshot(path=str(OUT/f"{width}-evidence-research-coverage-full.png"),animations="disabled")
            # Native source-register metadata, exact IDs, scopes, coverage and exports.
            register=json.loads((ROOT/"web"/"product-source-register-20261201.json").read_text())
            assert len(register["sources"])==181
            page.get_by_role("link",name="Browse source register",exact=True).click();ready("sources")
            assert page.get_by_role("heading",name="181 matching source entries",exact=True).count()==1
            page.get_by_role("button",name="Filter sources",exact=True).scroll_into_view_if_needed()
            capture("source-register")
            page.locator('select[name=scope]').select_option("supplemental")
            page.get_by_role("button",name="Filter sources",exact=True).click();ready("sources")
            assert page.get_by_role("heading",name="5 matching source entries",exact=True).count()==1
            with page.expect_download() as dl:page.get_by_role("button",name="Export matching source metadata",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:export=list(csv.DictReader(f))
            assert {v["ID"] for v in export}=={"FS-177","FS-178","FS-179","FS-180","FS-181"}
            assert next(v for v in export if v["ID"]=="FS-180")["Archive evidence"]=="private_archive_partial"
            page.get_by_role("link",name="FS-180",exact=False).click();ready("sources")
            assert page.get_by_role("heading",name="Pinned receipt evidence",exact=True).count()==1
            assert page.get_by_text("48,157",exact=True).count()==1
            assert page.get_by_role("heading",name="Original discovery note (historical)",exact=True).count()==1
            assert page.get_by_role("heading",name="Current pinned evidence limit",exact=True).count()==1
            assert page.get_by_text("Private archive evidence does not grant public row redistribution.",exact=True).count()==1
            page.get_by_role("heading",name="Pinned receipt evidence",exact=True).scroll_into_view_if_needed()
            capture("source-register-detail")
            page.get_by_role("link",name="Back to source register",exact=True).click();ready("sources")
            assert page.locator('select[name=scope]').input_value()=="supplemental"
            assert page.get_by_role("heading",name="5 matching source entries",exact=True).count()==1
            page.goto(BASE+"#sources?status=pinned");ready("sources")
            assert page.get_by_role("heading",name="60 matching source entries",exact=True).count()==1
            page.goto(BASE+"#sources?status=no_projection");ready("sources")
            assert page.get_by_role("heading",name="121 matching source entries",exact=True).count()==1
            assert register["archive_checkpoint"]["publisher_releases"]==86 and register["archive_checkpoint"]["payloads"]==290 and register["archive_checkpoint"]["observations"]==118281609
            page.goto(BASE+"#sources?id=FS-021");ready("sources")
            opo=page.locator("tbody tr").filter(has_text="cms-qcor-opo-2567")
            assert opo.count()==1 and opo.locator("td").nth(2).inner_text()=="917" and opo.locator("td").nth(4).inner_text()=="46798177518"
            assert page.get_by_text("263 source-scoped survey event keys",exact=False).count()==1
            assert page.get_by_text("Private archive evidence does not grant public row redistribution.",exact=True).count()==1
            page.get_by_role("heading",name="Pinned receipt evidence",exact=True).evaluate("(e)=>e.scrollIntoView({block:'start',inline:'nearest',behavior:'instant'})")
            capture("source-register-fs021-detail")
            page.goto(BASE+"#sources?id=FS-023");ready("sources")
            assert page.locator("tbody tr").filter(has_text="cms-qcor-cah-structured-fields").count()==1
            assert page.locator("tbody tr").filter(has_text="cms-qcor-cah-structured-fields").locator("td").nth(2).inner_text()=="56,226"
            assert page.get_by_text("not 112,452 distinct findings",exact=False).count()==1
            page.get_by_role("heading",name="Pinned receipt evidence",exact=True).scroll_into_view_if_needed();capture("source-register-fs023-detail")
            page.goto(BASE+"#sources?id=FS-181");ready("sources")
            fs181=page.locator("tbody tr").filter(has_text="cms-public-certification-notices")
            assert fs181.count()==1 and fs181.locator("td").nth(2).inner_text()=="382" and fs181.locator("td").nth(4).inner_text()=="46779601739"
            assert page.get_by_text("109 distinct directory candidates",exact=False).count()==1
            assert page.get_by_text("Private archive evidence does not grant public row redistribution.",exact=True).count()==1
            page.get_by_role("heading",name="Pinned receipt evidence",exact=True).evaluate("(e)=>e.scrollIntoView({block:'start',inline:'nearest',behavior:'instant'})")
            capture("source-register-fs181-detail")
            page.screenshot(path=str(OUT/f"{width}-source-register-fs181-detail-full.png"),full_page=True,animations="disabled")
            page.goto(BASE+"#sources?id=FS-169");ready("sources")
            assert page.get_by_role("heading",name="Pinned receipt evidence",exact=True).count()==1
            assert page.get_by_text("13,355",exact=True).count()==1
            assert page.get_by_text("cms-hpt-enforcement-july-2026",exact=True).count()==1
            assert page.get_by_text("46739198035",exact=True).count()==1
            cmp=page.locator("tbody tr").filter(has_text="cms-hpt-cmp-notice-index")
            assert cmp.count()==1 and cmp.locator("td").nth(2).inner_text()=="28"
            assert cmp.locator("td").nth(4).inner_text()=="46761853097"
            assert page.get_by_text("two unresolved digest-only references",exact=False).count()==1
            assert page.get_by_text("not distinct penalties",exact=False).count()==1
            page.get_by_role("heading",name="Pinned receipt evidence",exact=True).evaluate("(e)=>e.scrollIntoView({block:'start',inline:'nearest',behavior:'instant'})")
            capture("source-register-hpt-detail")
            page.screenshot(path=str(OUT/f"{width}-source-register-hpt-detail-full.png"),full_page=True,animations="disabled")
            page.goto(BASE+"#sources?status=blocked");ready("sources")
            assert page.get_by_role("heading",name=f'{register["counts"]["blocked_historical"]} matching source entries',exact=True).count()==1
            page.goto(BASE+"#sources?q=FS-999");ready("sources")
            assert page.get_by_text("No matching source entries.",exact=True).count()==1
            page.goto(BASE+"#sources?id=FS-999");ready("error")
            assert page.get_by_text("Source ID absent from pinned register",exact=True).count()==1
            page.goto(BASE+"#evidence");ready("evidence")
            # Exact report dossier and same-form exact-date comparison.
            page.goto(BASE+"#historical-reports?source=nursing&ccn="+report["ccn"]);ready("historical-reports")
            page.get_by_role("link",name=report["report_key"],exact=True).click();ready("historical-report")
            assert page.get_by_role("heading",name="Historical cost report "+report["report_key"],exact=True).count()==1
            with page.expect_download() as dl:page.get_by_role("button",name="Export exact report",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exact_report=list(csv.DictReader(f))
            assert len(exact_report)==1 and exact_report[0]["Report key"]==report["report_key"]
            assert exact_report[0]["Available beds at period end"]==str(report["measures"]["available_beds_at_period_end"])
            capture("exact-historical-report")
            page.get_by_role("link",name="Back to historical research",exact=True).click();ready("historical-reports")
            assert page.get_by_role("heading",name="1 matching historical reports",exact=True).count()==1
            from collections import Counter,defaultdict
            from urllib.parse import urlencode
            occurrences=Counter(x["ccn"] for x in report_rows)
            by_period=defaultdict(list)
            for x in report_rows:
                if occurrences[x["ccn"]]==1:by_period[(x["period_begin"],x["period_end"])].append(x)
            pair=next(v[:2] for v in by_period.values() if len(v)>=2 and v[0]["ccn"]!=v[1]["ccn"])
            for x in pair:
                page.goto(BASE+"#facility?source=nursing&state="+x["state"]+"&ccn="+x["ccn"]);ready("facility")
                page.get_by_role("button",name="Save to portfolio",exact=True).click()
            selection="|".join("nursing:"+x["state"]+":"+x["ccn"] for x in pair)
            period=pair[0]["period_begin"]+"/"+pair[0]["period_end"]
            page.goto(BASE+"#compare?"+urlencode({"records":selection,"nursing_period":period}));ready("compare")
            compare_section=page.locator(".panel").filter(has=page.get_by_role("heading",name="Same fiscal period",exact=False))
            # The admitted nursing expense statement adds a nested ten-row table.
            # Keep the two-provider capacity assertion on the native comparison table.
            comparison_table=compare_section.locator(":scope > .table-scroll > table")
            assert comparison_table.count()==1
            assert comparison_table.locator("tbody tr").count()==2
            for x in pair:
                assert comparison_table.get_by_role("link",name=x["report_key"],exact=True).count()==1
            if args.live or (ROOT/"web/cms-snf-expenses/statement.json").is_file():
                nursing_statement=compare_section.get_by_role("region",name="Nursing report amounts",exact=True)
                assert nursing_statement.locator("tbody tr").count()==10
                statement_headers=nursing_statement.locator("thead th").all_text_contents()
                assert statement_headers[:2]==["Reported measure","CMS coordinate"] and len(statement_headers)==4
                # Compare each native header with its own capacity row, including both fiscal dates.
                statement_capacity_order=comparison_table.locator("tbody tr td:nth-child(2) a").all_text_contents()
                assert sorted(statement_capacity_order)==sorted(x["report_key"] for x in pair)
                for statement_column,statement_report_id in zip(statement_headers[2:],statement_capacity_order,strict=True):
                    statement_provider_name,statement_rid,statement_dates=statement_column.rsplit(" · ",2)
                    assert statement_provider_name.strip() and statement_rid==statement_report_id and statement_dates==period.replace("/"," to ")
            with page.expect_download() as dl:compare_section.get_by_role("button",name="fiscal-period comparison",exact=False).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:comparison=list(csv.DictReader(f))
            assert len(comparison)==2 and {v["Report key"] for v in comparison}=={x["report_key"] for x in pair}
            for v in comparison:
                x=next(x for x in pair if x["report_key"]==v["Report key"])
                assert (v["Period begin"],v["Period end"])==(x["period_begin"],x["period_end"])
                for field,label in (("available_beds_at_period_end","Available beds at period end"),("available_bed_days","Available bed days")):
                    val=x["measures"][field]
                    assert v[label]==("" if val is None else str(val))
                    assert v[label+" evidence"]==("not_reported" if val is None else "reported_zero" if val==0 else "reported_positive")
            compare_section.scroll_into_view_if_needed();capture("historical-comparison")
            compare_section.get_by_role("link",name=pair[1]["report_key"],exact=True).click();ready("historical-report")
            page.get_by_role("link",name="Back to historical research",exact=True).click();ready("compare")
            assert page.locator('select[name=nursing_period]').input_value()==period
            page.goto(BASE+"#compare?"+urlencode({"records":selection,"nursing_period":"1900-01-01/1900-12-31"}));ready("compare")
            assert compare_section.get_by_text("Requested fiscal period is unavailable",exact=False).count()==1
            assert compare_section.locator("tbody tr").count()==0
            page.goto(BASE+"#historical-report?source=nursing&state="+report["state"]+"&ccn="+report["ccn"]+"&report=99999999999999999999");ready("error")
            assert page.get_by_text("Exact historical report not found",exact=False).count()==1
            page.goto(BASE+"#evidence");ready("evidence")

            if width in (390,1440):
                # Fresh private-to-test browser contexts; no mutation of the shared portfolio test state.
                from datetime import date as literal_calendar
                picked=(("AZ","035070","CASAS ADOBES POST ACUTE REHAB CENTER"),
                        ("NY","335148","THE WILLOWS AT RAMAPO REHAB AND NURSING CENTER"),
                        ("NY","335023","A Holly Patterson Extended Care Facility"))
                cstore=[{"source":"nursing","state":st,"ccn":ccn,"name":name,"release":regmanifest["release"]} for st,ccn,name in picked]
                buckets={ccn:st+"-"+str(sum(map(ord,ccn))%8) for st,ccn,_ in picked}
                source_rows={}
                for st,ccn,_ in picked:
                    raw=(regroot/"shards"/(buckets[ccn]+".json")).read_bytes()
                    assert hashlib.sha256(raw).hexdigest()==regmanifest["shards"][buckets[ccn]]["sha256"]
                    source_rows[(st,ccn)]=json.loads(raw)["records"][ccn]
                def real_calendar(d):
                    try:return literal_calendar.fromisoformat(d).isoformat()==d
                    except (TypeError,ValueError):return False
                start_params={"records":"|".join("nursing:"+st+":"+ccn for st,ccn,_ in picked),
                              "portfolio_source":"nursing","nursing_period":"1900-01-01/1900-12-31"}
                start_url=BASE+"#compare?"+urlencode(start_params)
                day="2026-03-13"
                date_url=BASE+"#compare?"+urlencode({**start_params,"cmp_dates":"1","cd_axis":"fire_citations:survey_date","cd_from":day,"cd_to":day})
                mode_url=BASE+"#compare?"+urlencode({**start_params,"cmp_dates":"1","cd_axis":"penalties:reported_payment_denial_start","cd_mode":"undated"})
                marker=hashlib.sha256((regroot/"manifest.json").read_bytes()).hexdigest()
                def read_compare_export(tab, panel, label="Export saved chronology comparison (CSV)"):
                    with tab.expect_download() as info:
                        panel.get_by_role("button",name=label,exact=True).click()
                    return info.value.path().read_bytes()
                def check_coverage(payload, family, field, date=None, bad=""):
                    data=list(csv.DictReader(payload.decode("utf-8").splitlines()))
                    want=[(st,ccn) for st,ccn,_ in picked]
                    assert [(r["directory_state"],r["directory_ccn"]) for r in data]==want
                    source=regmanifest["sources"][family];idx=source["fields"].index(field)
                    observed=[]
                    for row,k0 in zip(data,want):
                        if buckets[k0[1]]==bad:
                            assert row["result_status"]=="regulatory_unavailable"
                            for key0 in ("qualified_dataset_id","qualified_source_edition","qualified_source_sha256","qualified_pack_manifest_sha256","exact_association","matching_date_references","missing_or_uninterpreted_references","retained_family_rows"):
                                assert row[key0]==""
                            observed.append(None);continue
                        rows0=source_rows[k0][family];values=[r[idx] for r in rows0]
                        missing=sum(not real_calendar(v) for v in values)
                        matches=missing if date is None else values.count(date)
                        assert (row["matching_date_references"],row["missing_or_uninterpreted_references"],row["retained_family_rows"])==tuple(map(str,(matches,missing,len(values))))
                        assert row["result_status"]==("verified_rows" if len(values) else "verified_empty_family")
                        assert row["qualified_date_field"]==field and row["qualified_dataset_id"]==source["dataset"]
                        assert row["qualified_source_edition"]==regmanifest["release"] and row["qualified_source_sha256"]==source["source_sha256"]
                        assert row["qualified_pack_manifest_sha256"]==marker and row["exact_association"]==source["linkage"]
                        assert row["date_qualification"]==("missing_or_uninterpreted" if date is None else "calendar_date")
                        assert row["inclusive_from"]==row["inclusive_through"]==(date or "")
                        observed.append(matches)
                    return observed
                cmpctx=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
                try:
                    cmp=cmpctx.new_page()
                    requests=[]
                    cmp.on("request",lambda req: requests.append(req.url.split("?")[0]) if "/web/cms-nursing-regulatory/shards/" in req.url else None)
                    cmp.goto(BASE)
                    expect(cmp.locator("#content[data-ready=home]")).to_have_count(1,timeout=30000)
                    cmp.evaluate("(rows)=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(rows))",cstore)
                    cmp.goto(start_url)
                    expect(cmp.locator("#content[data-ready=compare]")).to_have_count(1,timeout=30000)
                    panel=cmp.locator("#saved-comparison-nursing-dates")
                    unchanged=read_compare_export(cmp,cmp,"Export comparison")
                    assert not requests
                    panel.get_by_role("link",name="Compare dates across saved nursing facilities",exact=True).click()
                    expect(panel.get_by_text("Choose one CMS source date type to compare.",exact=True)).to_be_visible(timeout=30000)
                    assert not requests
                    axis=panel.locator("select[name=cd_axis]")
                    lo=panel.locator("input[name=cd_from]");hi=panel.locator("input[name=cd_to]")
                    mode=panel.locator("select[name=cd_mode]")
                    apply_saved=panel.get_by_role("button",name="Apply saved chronology filters",exact=True)
                    axis.select_option("fire_citations:survey_date");lo.fill(day);hi.fill(day);apply_saved.click()
                    dated=panel.get_by_role("region",name="Saved nursing date-reference coverage")
                    expect(dated.locator("tbody tr")).to_have_count(3,timeout=30000)
                    assert len(requests)==2 and {u.rsplit("/",1)[1] for u in requests}=={p+".json" for p in buckets.values()}
                    assert "nursing_period=1900-01-01%2F1900-12-31" in cmp.url
                    original=read_compare_export(cmp,panel)
                    assert check_coverage(original,"fire_citations","survey_date",day)==[0,8,0]
                    assert read_compare_export(cmp,cmp,"Export comparison")==unchanged
                    assert cmp.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                    if width==390:
                        assert dated.evaluate("e=>e.scrollWidth>e.clientWidth")
                    panel.screenshot(path=str(OUT/f"{width}-saved-nursing-chronology-comparison.png"))
                    dated.get_by_role("link",name=picked[1][2],exact=True).click()
                    dsc=cmp.locator("#nursing-chronology")
                    expect(dsc.locator("select[name=nc_axis]")).to_have_value("fire_citations:survey_date",timeout=30000)
                    expect(dsc.locator("input[name=nc_from]")).to_have_value(day)
                    expect(dsc.locator("tbody tr")).to_have_count(8)
                    cmp.get_by_role("link",name="Back to research",exact=True).click()
                    expect(dated.locator("tbody tr")).to_have_count(3,timeout=30000)
                    expect(hi).to_have_value(day)
                    assert "nursing_period=1900-01-01%2F1900-12-31" in cmp.url
                    assert read_compare_export(cmp,panel)==original
                    axis.select_option("penalties:reported_payment_denial_start");mode.select_option("undated")
                    expect(lo).to_have_count(0);expect(hi).to_have_count(0)
                    apply_saved.click();expect(panel.get_by_text("4 matching source references",exact=False)).to_be_visible(timeout=30000)
                    assert check_coverage(read_compare_export(cmp,panel),"penalties","reported_payment_denial_start")==[0,0,4]
                    assert cmp.evaluate("JSON.parse(localStorage.getItem('facilitysignal.public.portfolio.v1'))")==cstore
                    seen=len(requests)
                    cmp.goto(BASE+"#compare?"+urlencode({**start_params,"cmp_dates":"1","cd_axis":"unsupported"}))
                    expect(panel.get_by_text("Invalid comparison dates.",exact=False)).to_be_visible(timeout=30000)
                    assert panel.get_by_role("button",name="Export saved chronology comparison (CSV)").count()==0 and len(requests)==seen
                finally:
                    cmpctx.close()
                if width==390 and not args.live:
                    err_compare=b.new_context(viewport={"width":width,"height":900},accept_downloads=True)
                    try:
                        badtab=err_compare.new_page();invalid_bucket=buckets[picked[1][1]]
                        badtab.route("**/web/cms-nursing-regulatory/shards/"+invalid_bucket+".json?*",lambda r:r.fulfill(status=200,body="{}"))
                        badtab.goto(BASE)
                        expect(badtab.locator("#content[data-ready=home]")).to_have_count(1,timeout=30000)
                        badtab.evaluate("(rows)=>localStorage.setItem('facilitysignal.public.portfolio.v1',JSON.stringify(rows))",cstore)
                        badtab.goto(date_url)
                        bad_panel=badtab.locator("#saved-comparison-nursing-dates")
                        expect(bad_panel.get_by_role("row")).to_have_count(4,timeout=30000)
                        assert check_coverage(read_compare_export(badtab,bad_panel),"fire_citations","survey_date",day,invalid_bucket)==[0,None,None]
                        expect(bad_panel.get_by_text("Regulatory source unavailable or could not be verified",exact=True)).to_have_count(2)
                    finally:
                        err_compare.close()

            # Every displayed regulatory grain and complete CSV is reconciled
            # against the exact admitted source pack, at all seven viewports.
            regccn,regstate,regshard,regobs=regfixture
            regurl=BASE+"#facility?source=nursing&state="+regstate+"&ccn="+regccn
            page.goto(regurl);ready("facility")
            summary=page.locator("#client-facility-summary[data-ready=true]")
            for family in ("health_citations","fire_citations","penalties"):
                assert summary.locator(f'[data-metric="{family}"] strong').inner_text()==f"{len(regobs[family]):,}"
            page.evaluate("window.scrollTo(0,0)")
            capture("client-nursing-summary")
            if summary.locator(".dossier-topics").count():
                tabs=summary.locator(".dossier-topics [role=tab]")
                assert tabs.count()==9
                tabs.nth(2).click()
                assert summary.locator("#answer-water").is_visible()
                assert summary.locator("#answer-water table tbody tr").count()==sum(row[2]=="F0880" for row in regobs["health_citations"])
                capture("profile-infection-control")
                tabs.nth(2).press("Home")
                assert tabs.first.get_attribute("aria-selected")=="true"
            summary.get_by_role("button",name="CMS inspections & regulatory history",exact=True).click()
            assert page.locator("#nursing-regulatory-history h2").evaluate("e=>document.activeElement===e")
            regsec=page.locator("#nursing-regulatory-history[data-ready=true]")
            regsec.wait_for(timeout=30000)
            regdetail=regsec.locator("#nursing-regulatory-results")
            assert regsec.locator(":scope > .table-scroll tbody tr").count()==5
            for i,source in enumerate(regsources):
                summary=regsec.locator(":scope > .table-scroll tbody tr").nth(i)
                assert summary.locator("td").nth(1).inner_text()==f'{len(regobs[source]):,}'
                assert regsec.get_by_role("heading",name="CMS inspections & regulatory history",exact=True).count()==1
                regsec.locator('select[name=regulatory_source]').select_option(source)
                expected=regobs[source]
                assert regdetail.get_by_text(f"{len(expected):,} matching regulatory source records of {len(expected):,} for this provider.",exact=True).count()==1
                assert regdetail.locator("tbody tr").count()==min(25,len(expected))
                fieldnames=regmanifest["sources"][source]["fields"]
                # Date/ordinal and tag or cycle rendered without loss.
                assert regdetail.locator("tbody tr").first.locator("td").first.inner_text()==str(expected[0][0])
                if source in ("health_citations","fire_citations"):
                    assert regdetail.locator("tbody tr").first.locator("td").nth(2).inner_text()==expected[0][2]
                with page.expect_download() as dl:
                    regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:
                    exported=list(csv.DictReader(file))
                assert len(exported)==len(expected)
                import re
                def csv_value(v):
                    text="" if v is None else str(v)
                    return "'"+text if re.match(r"^\s*[=+@-]",text) else text
                for row,original in zip(exported,expected):
                    assert row["directory_ccn"]==regccn and row["directory_state"]==regstate
                    assert row["source"]==source and row["dataset_id"]==regmanifest["sources"][source]["dataset"]
                    assert row["association"]==regmanifest["sources"][source]["linkage"]
                    assert row["release"]=="2026-10-28"
                    assert [row[k] for k in fieldnames]==[csv_value(v) for v in original]
                regdetail.scroll_into_view_if_needed()
                capture("cms-regulatory-"+source)
                regulatory_checks.append({"width":width,"source":source,"rows":len(expected),"csv_parity":True})
            # Source-date context: independent field positions, no inferred survey event joins.
            assert page.locator("#nursing-date-context").count()==0
            regsec.get_by_role("button",name="Explore regulatory date context",exact=True).click();ready("facility")
            ndc=page.locator("#nursing-date-context[data-ready=true]")
            assert ndc.count()==1
            nd_axes=(("survey_dates","survey_date"),("health_citations","survey_date"),("fire_citations","survey_date"),("survey_summary","health_survey_date"),("survey_summary","fire_survey_date"),("penalties","penalty_date"))
            nd_date=regobs["health_citations"][0][regmanifest["sources"]["health_citations"]["fields"].index("survey_date")]
            nd_axis="health_citations:survey_date"
            ndc.locator('select[name=nursing_context_date]').select_option(nd_date)
            ndc.locator('select[name=nursing_context_axis]').select_option(nd_axis)
            ndc.get_by_role("button",name="Apply date context",exact=True).click();ready("facility")
            def check_date_context(family,field,date,axes=nd_axes,obs=regobs,ccn=regccn,state=regstate):
                def matches(value):return (value is None or value=='' or not valid_correction_date(value)) if date=='undated' else value==date
                nd_current=page.locator("#nursing-date-context[data-ready=true]")
                nd_counts=nd_current.locator("#nursing-date-context-counts tbody tr")
                assert nd_counts.count()==len(axes)
                for nd_i,(nd_f,nd_k) in enumerate(axes):
                    nd_idx=regmanifest["sources"][nd_f]["fields"].index(nd_k)
                    assert nd_counts.nth(nd_i).locator("td").nth(1).inner_text()==f"{sum(matches(r[nd_idx]) for r in obs[nd_f]):,}"
                nd_fields=regmanifest["sources"][family]["fields"];nd_index=nd_fields.index(field)
                nd_expected=[(i,r) for i,r in enumerate(obs[family],1) if matches(r[nd_index])]
                assert nd_current.locator("#nursing-date-context-records tbody tr").count()==min(25,len(nd_expected))
                nd_button=nd_current.get_by_role("button",name="Export selected date-context records",exact=True)
                if not nd_expected:
                    assert nd_button.is_disabled()
                    return
                assert nd_current.locator("#nursing-date-context-records").get_attribute("role")=="region"
                assert nd_current.locator("#nursing-date-context-records").get_attribute("tabindex")=="0"
                nd_first=nd_current.locator("#nursing-date-context-records tbody tr").first.locator("td").first
                nd_pos,nd_row=nd_expected[0]
                if family=="penalties" and b"function nursingPenaltyEvidenceAction" in (ROOT/"product/product.js").read_bytes():
                    expect(nd_first.get_by_role("link",name=f"View penalty, exact CMS source row {nd_row[0]}",exact=True)).to_have_text("View penalty")
                    expect(nd_first.get_by_text(f"Position {nd_pos}",exact=True)).to_be_visible()
                else:
                    assert nd_first.inner_text()==str(nd_pos)
                with page.expect_download() as nd_dl:nd_button.click()
                assert nd_dl.value.suggested_filename=="facilitysignal-nursing-date-context.csv"
                with open(nd_dl.value.path(),newline="",encoding="utf-8") as nd_file:nd_export=list(csv.DictReader(nd_file))
                assert len(nd_export)==len(nd_expected)
                for nd_out,(nd_pos,nd_original) in zip(nd_export,nd_expected):
                    assert nd_out["source"]==family and nd_out["dataset_id"]==regmanifest["sources"][family]["dataset"]
                    assert nd_out["association"]==regmanifest["sources"][family]["linkage"] and nd_out["release"]==regmanifest["release"]
                    assert nd_out["directory_ccn"]==ccn and nd_out["directory_state"]==state
                    assert nd_out["pack_manifest_sha256"]==hashlib.sha256(regraw).hexdigest()
                    assert nd_out["date_reference_field"]==field and nd_out["date_context"]==date and nd_out["retained_pack_position"]==str(nd_pos)
                    assert [nd_out[k] for k in nd_fields]==[csv_value(v) for v in nd_original]
            check_date_context("health_citations","survey_date",nd_date)
            ndc.scroll_into_view_if_needed();capture("nursing-regulatory-date-context")
            ndc.get_by_role("button",name="Explore reported correction dates",exact=True).click();ready("facility")
            ndc=page.locator("#nursing-date-context[data-ready=true]")
            correction_axes=(("health_citations","reported_correction_date"),("fire_citations","reported_correction_date"))
            import datetime
            def valid_correction_date(v):
                if not isinstance(v,str):return False
                try:return datetime.date.fromisoformat(v).isoformat()==v
                except ValueError:return False
            for cf,correction_field in correction_axes:
                ci=regmanifest["sources"][cf]["fields"].index(correction_field)
                cd=next((r[ci] for r in regobs[cf] if valid_correction_date(r[ci])),None)
                assert cd is not None,"expected retained correction-date fixture"
                ndc.locator('select[name=nursing_context_date]').select_option(cd)
                ndc.locator('select[name=nursing_context_axis]').select_option(cf+":"+correction_field)
                ndc.get_by_role("button",name="Apply date context",exact=True).click();ready("facility")
                check_date_context(cf,correction_field,cd,correction_axes)
                assert "nursing_context_corrections=1" in page.url
            ndc.scroll_into_view_if_needed();capture("nursing-regulatory-correction-date-context")
            ndc.get_by_role("button",name="Show survey and penalty date context",exact=True).click();ready("facility")
            assert page.locator("#nursing-date-context-counts tbody tr").count()==6
            denial_ccn,denial_state,denial_obs=denial_fixture
            denial_url=BASE+"#facility?source=nursing&state="+denial_state+"&ccn="+denial_ccn+"&nursing_date_context=1"
            page.goto(denial_url);ready("facility")
            ndc=page.locator("#nursing-date-context[data-ready=true]")
            ndc.get_by_role("button",name="Explore reported payment denial start dates",exact=True).click();ready("facility")
            denial_axes=(("penalties",denial_field),)
            denial_date=next(r[denial_index] for r in denial_obs["penalties"] if valid_correction_date(r[denial_index]))
            for denial_selection in (denial_date,"undated"):
                ndc.locator('select[name=nursing_context_date]').select_option(denial_selection)
                ndc.locator('select[name=nursing_context_axis]').select_option("penalties:"+denial_field)
                ndc.get_by_role("button",name="Apply date context",exact=True).click();ready("facility")
                check_date_context("penalties",denial_field,denial_selection,denial_axes,denial_obs,denial_ccn,denial_state)
                assert "nursing_context_denials=1" in page.url
                ndc.scroll_into_view_if_needed();capture("nursing-regulatory-denial-"+("undated" if denial_selection=="undated" else "dated"))
            denial_bookmark=page.url
            page.reload();ready("facility")
            assert page.url==denial_bookmark
            check_date_context("penalties",denial_field,"undated",denial_axes,denial_obs,denial_ccn,denial_state)
            ndc.get_by_role("button",name="Show survey and penalty date context",exact=True).click();ready("facility")
            assert page.locator("#nursing-date-context-counts tbody tr").count()==6
            page.goto(regurl+"&nursing_date_context=1");ready("facility")
            if width==1440:
                for nd_f,nd_k in nd_axes:
                    page.goto(regurl+"&nursing_date_context=1&nursing_context_date="+nd_date+"&nursing_context_axis="+nd_f+":"+nd_k);ready("facility")
                    check_date_context(nd_f,nd_k,nd_date)
                page.goto(regurl+"&nursing_date_context=1&nursing_context_date=1900-01-01");ready("facility")
                assert page.locator("#nursing-date-context[data-ready=unavailable]").count()==1
                assert page.get_by_role("button",name="Export selected date-context records",exact=True).count()==0
            if width in (390,1440):
                # Actual newest date is a penalty, not a survey; an explicit survey selection stays empty.
                route=BASE+"#facility?source=nursing&state=PR&ccn=405034&nursing_date_context=1"
                page.goto(route);ready("facility")
                newest=page.locator("#nursing-date-context[data-ready=true]")
                newest.wait_for()
                expect(newest.locator('select[name=nursing_context_date]')).to_have_value("2026-05-19")
                expect(newest.locator('select[name=nursing_context_axis]')).to_have_value("penalties:penalty_date")
                assert newest.locator("#nursing-date-context-records tbody tr").count()==1
                newest_links=newest.locator("#nursing-date-context-records tbody a")
                if b"function nursingPenaltyDateContextLink" in (ROOT/"product/product.js").read_bytes():
                    newest_ccn,newest_state="405034","PR"
                    newest_bucket=newest_state+"-"+str(sum(map(ord,newest_ccn))%8)
                    newest_pin=regmanifest["shards"][newest_bucket]
                    newest_raw=(regroot/"shards"/(newest_bucket+".json")).read_bytes()
                    assert len(newest_raw)==newest_pin["bytes"] and hashlib.sha256(newest_raw).hexdigest()==newest_pin["sha256"]
                    newest_source=regmanifest["sources"]["penalties"]
                    newest_rows=json.loads(newest_raw)["records"][newest_ccn]["penalties"]
                    newest_date_index=newest_source["fields"].index("penalty_date")
                    newest_ordinal,=map(lambda row:str(row[0]),(row for row in newest_rows if row[newest_date_index]=="2026-05-19"))
                    expect(newest_links).to_have_count(1)
                    newest_link=newest.get_by_role("link",name="View penalty, exact CMS source row "+newest_ordinal,exact=True)
                    expect(newest_link).to_be_visible()
                    newest_href=newest_link.get_attribute("href")
                    assert newest_href.startswith("#nursing-penalty?")
                    newest_q=parse_qs(urlsplit(newest_href[1:]).query)
                    for name,value in dict(state=newest_state,ccn=newest_ccn,ordinal=newest_ordinal,date_field="penalty_date",date_ref="2026-05-19").items():
                        assert newest_q[name]==[value]
                else:
                    expect(newest_links).to_have_count(0)
                capture("nursing-date-context-newest-available-source")
                page.goto(route+"&nursing_context_date=2026-05-19&nursing_context_axis=survey_dates:survey_date");ready("facility")
                newest.wait_for()
                expect(newest.locator('select[name=nursing_context_axis]')).to_have_value("survey_dates:survey_date")
                assert newest.locator("#nursing-date-context-records").count()==0
                assert newest.get_by_role("button",name="Export selected date-context records",exact=True).is_disabled()
                # The most common form is a newer fire correction-date record, independently hash-pinned.
                ny_date="2026-04-24"
                ny_bytes=(ROOT/"web/cms-nursing-regulatory/shards/NY-0.json").read_bytes()
                assert hashlib.sha256(ny_bytes).hexdigest()==regmanifest["shards"]["NY-0"]["sha256"]
                ny_obs=json.loads(ny_bytes)["records"]["335148"]
                ny_route=BASE+"#facility?source=nursing&state=NY&ccn=335148&nursing_date_context=1&nursing_context_corrections=1"
                page.goto(ny_route);ready("facility")
                newest.wait_for()
                expect(newest.locator('select[name=nursing_context_date]')).to_have_value(ny_date)
                expect(newest.locator('select[name=nursing_context_axis]')).to_have_value("fire_citations:reported_correction_date")
                assert newest.locator("#nursing-date-context-records tbody tr").count()==8
                check_date_context("fire_citations","reported_correction_date",ny_date,correction_axes,ny_obs,"335148","NY")
                newest.scroll_into_view_if_needed();capture("nursing-date-context-newest-fire-correction")
                # Open the pinned original row from real date context, then preserve full navigation history.
                fire_field=regmanifest["sources"]["fire_citations"]["fields"].index("reported_correction_date")
                date_position,date_row=next((i,row) for i,row in enumerate(ny_obs["fire_citations"],1) if row[fire_field]==ny_date)
                date_record_link=newest.locator("#nursing-date-context-records tbody tr").first.get_by_role("link",name=f"Open exact retained finding {date_position}")
                assert date_record_link.count()==1
                date_bookmark=page.url
                if width==390:
                    date_record_link.focus()
                    date_record_link.press("Enter")
                else:
                    date_record_link.click()
                ready("nursing-finding")
                assert page.locator("#nursing-finding-record").get_by_text(date_row[2],exact=True).count()>=1
                assert page.locator("#nursing-finding-provenance").get_by_text(str(date_position),exact=True).count()==1
                page.locator("#nursing-finding-record").scroll_into_view_if_needed();capture("nursing-date-context-exact-finding")
                exact_bookmark=page.url
                page.go_back();ready("facility");newest.wait_for()
                expect(newest.locator('select[name=nursing_context_date]')).to_have_value(ny_date)
                assert page.url==date_bookmark
                page.go_forward();ready("nursing-finding")
                assert page.url==exact_bookmark
                page.get_by_role("link",name="Back to facility date context",exact=True).click();ready("facility");newest.wait_for()
                expect(newest.locator('select[name=nursing_context_date]')).to_have_value(ny_date)
                expect(newest.locator('select[name=nursing_context_axis]')).to_have_value("fire_citations:reported_correction_date")
                assert newest.get_by_text("Date-context page 1 of 1",exact=True).count()==1
                assert newest.locator("#nursing-date-context-records tbody tr").count()==8
                assert date_record_link.count()==1
                # Same-tag history remains inside this exact provider, family, and edition.
                date_record_link.click();ready("nursing-finding")
                same=page.locator("#nursing-finding-same-tag")
                assert same.count()==1 and same.get_attribute("open") is None
                same_tag=[(i,row) for i,row in enumerate(ny_obs["fire_citations"],1)
                          if row[2]==date_row[2] and i!=date_position]
                assert len(same_tag)==1
                related_position,related_row=same_tag[0]
                same.locator("summary").press("Enter") if width==390 else same.locator("summary").click()
                expect(same.locator("tbody tr")).to_have_count(1)
                assert same.locator("tbody td").first.inner_text()==related_row[0]
                same.scroll_into_view_if_needed();capture("nursing-same-tag-history")
                if width==390:
                    same_scroll=same.get_by_role("region",name="Other published records with the exact same tag")
                    assert same_scroll.evaluate("(e)=>e.scrollWidth>e.clientWidth")
                    same_scroll.focus();same_scroll.press("ArrowRight")
                    # Use the existing CSP-compatible native property check.
                    expect(same_scroll).not_to_have_js_property("scrollLeft",0,timeout=30000)
                    assert same_scroll.evaluate("el=>el.scrollLeft>0"),"ArrowRight did not scroll the finding table"
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                # Compare an exact same-tag pair without unverified trend or compliance inference.
                same.get_by_role("link",name=f"Compare row {related_position}",exact=True).click();ready("nursing-finding")
                compare=page.locator("#nursing-finding-comparison")
                expect(compare.get_by_role("heading",name="Compare two retained findings")).to_be_visible()
                expect(compare).to_be_focused()
                expect(page.locator("#nursing-finding-record").get_by_text("Published CMS code F: widespread; no actual harm; more than minimal harm was possible, below immediate jeopardy.",exact=True)).to_be_visible()
                explained=compare.get_by_text("Selected row CMS code F: widespread; no actual harm; more than minimal harm was possible, below immediate jeopardy.",exact=True)
                expect(explained).to_be_visible()
                expect(compare.get_by_text("Compared row CMS code D: isolated; no actual harm; more than minimal harm was possible, below immediate jeopardy.",exact=True)).to_be_visible()
                explained.scroll_into_view_if_needed();capture("nursing-scope-severity-context")
                cells=compare.locator("tbody tr").filter(has_text="Scope / severity").locator("td").all_inner_texts()
                assert cells==["Scope / severity",date_row[5],related_row[5],"Different retained values"]
                assert compare.locator("tbody tr").count()==10
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                capture("nursing-two-row-comparison")
                if width==390:
                    scroller=compare.get_by_role("region",name="Side-by-side retained CMS findings")
                    assert scroller.evaluate("e=>e.scrollWidth>e.clientWidth")
                    scroller.focus()
                    scroller.press("ArrowRight")
                    expect(scroller).not_to_have_js_property("scrollLeft",0,timeout=30000)
                    assert scroller.evaluate("e=>e.scrollLeft>0")
                    capture("nursing-two-row-comparison-scrolled")
                with page.expect_download() as exported:
                    compare.get_by_role("button",name="Export two-row comparison",exact=True).click()
                with exported.value.path().open(encoding="utf-8",newline="") as stream:
                    compared=list(csv.DictReader(stream))
                assert len(compared)==10
                code=next(r for r in compared if r["field"]=="scope_severity")
                assert (code["dataset_id"],code["release"],code["ccn"],code["state"],code["selected_retained_position"],code["compared_retained_position"],code["selected_retained_value"],code["compared_retained_value"],code["pack_manifest_sha256"])==("ifjz-ge4w",regmanifest["release"],"335148","NY",str(date_position),str(related_position),date_row[5],related_row[5],hashlib.sha256(regraw).hexdigest())
                if width in (390,1440):
                    # A separate tab keeps the original comparison's real history unchanged.
                    bookmark=page.context.new_page()
                    try:
                        bookmark.goto(page.url)
                        def bookmark_ready(view):
                            expect(bookmark.locator(f"#content[data-ready={view}]")).to_have_count(1,timeout=30000)
                        bookmark_ready("nursing-finding")
                        exact=bookmark.locator("#nursing-finding-provenance")
                        bcomp=bookmark.locator("#nursing-finding-comparison")
                        exact.get_by_role("button",name="Save exact finding",exact=True).click()
                        expect(exact.get_by_role("status")).to_have_text("Saved in this browser.")
                        bcomp.get_by_role("button",name="Save exact comparison",exact=True).click()
                        expect(bcomp.get_by_role("status")).to_have_text("Saved in this browser.")
                        bcomp.get_by_role("button",name="Save exact comparison",exact=True).click()
                        expect(bcomp.get_by_role("status")).to_have_text("Already saved in this browser.")
                        bcomp.get_by_role("link",name="View saved nursing evidence",exact=True).click()
                        bookmark_ready("portfolio")
                        bpanel=bookmark.locator("#portfolio-nursing-evidence")
                        expect(bpanel.locator("tbody tr")).to_have_count(2)
                        bookmark.reload();bookmark_ready("portfolio")
                        expect(bpanel.locator("tbody tr")).to_have_count(2)
                        assert bookmark.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                        if width==390:
                            savedscroll=bpanel.get_by_role("region",name="Saved exact nursing findings and comparisons")
                            assert savedscroll.evaluate("e=>e.scrollWidth>e.clientWidth")
                            first_link=bpanel.get_by_role("link",name=f"Open finding {date_row[2]}",exact=True)
                            assert first_link.evaluate("(a)=>{const r=a.getBoundingClientRect(),s=a.closest('.table-scroll').getBoundingClientRect();return r.left>=s.left&&r.right<=s.right}")
                            bpanel.screenshot(path=str(OUT/f"{width}-nursing-evidence-bookmarks-first-action.png"))
                            savedscroll.focus();savedscroll.press("ArrowRight")
                            expect(savedscroll).not_to_have_js_property("scrollLeft",0,timeout=30000)
                        bpanel.screenshot(path=str(OUT/f"{width}-nursing-evidence-bookmarks.png"))
                        bpanel.get_by_role("link",name=f"Open comparison {date_row[2]}",exact=True).click()
                        bookmark_ready("nursing-finding")
                        expect(bcomp.get_by_role("heading",name="Compare two retained findings")).to_be_visible()
                        with bookmark.expect_download() as reopened_file:
                            bcomp.get_by_role("button",name="Export two-row comparison",exact=True).click()
                        assert reopened_file.value.path().read_bytes()==exported.value.path().read_bytes()
                        bookmark.go_back();bookmark_ready("portfolio")
                        bpanel.get_by_role("link",name=f"Open finding {date_row[2]}",exact=True).click()
                        bookmark_ready("nursing-finding")
                        expect(bcomp).to_have_count(0)
                        bookmark.go_back();bookmark_ready("portfolio")
                        bpanel.get_by_role("button",name=f"Remove saved finding {date_row[2]} for 335148, Row {date_position}",exact=True).click()
                        expect(bpanel.locator("tbody tr")).to_have_count(1)
                        expect(bpanel.get_by_role("heading",name="Saved nursing evidence")).to_be_focused()
                        bpanel.get_by_role("button",name=f"Remove saved comparison {date_row[2]} for 335148, Rows {date_position} and {related_position}",exact=True).click()
                        expect(bpanel.get_by_text("No nursing findings saved.",exact=False)).to_be_visible()
                    finally:
                        # Every normal path removes both. A failed path stays confined to this test context.
                        bookmark.close()
                if width in (390,1440):
                    chrono=page.context.new_page()
                    try:
                        chrono.goto(page.url.split("#")[0]+"#facility?source=nursing&state=NY&ccn=335148&nursing_chronology=1&regulatory_focus=1")
                        pane=chrono.locator("#nursing-chronology")
                        expect(pane.get_by_role("heading",name="Nursing regulatory chronology",exact=True)).to_be_visible(timeout=30000)
                        t=pane.get_by_role("region",name="Matching nursing regulatory date references")
                        expect(t).to_be_visible()
                        assert chrono.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                        latest=t.locator("tbody tr").first.locator("td").nth(0).inner_text()
                        assert len(latest)==10
                        chronology_source=pane.locator('select[name=nc_axis]')
                        dm=pane.locator('select[name=nc_mode]')
                        first=pane.locator('input[name=nc_from]');last=pane.locator('input[name=nc_to]')
                        apply=pane.get_by_role("button",name="Apply chronology filters")
                        chronology_source.select_option("fire_citations:survey_date")
                        first.fill(date_row[0]);last.fill(date_row[0]);apply.click()
                        expect(first).to_have_value(date_row[0],timeout=30000)
                        expect(last).to_have_value(date_row[0])
                        exact=t.get_by_role("link",name=f"Open exact retained finding {date_position}",exact=True)
                        expect(exact).to_be_visible()
                        with chrono.expect_download() as all_dates:
                            pane.get_by_role("button",name="Export matching date references",exact=True).click()
                        with all_dates.value.path().open(encoding="utf-8",newline="") as stream:
                            dated_export=list(csv.DictReader(stream))
                        assert dated_export and all(r["date_reference_field"]=="survey_date" and r["retained_date_literal"]==date_row[0] and r["directory_ccn"]=="335148" and r["directory_state"]=="NY" and r["date_qualification"]=="calendar_date" for r in dated_export)
                        selected=next(r for r in dated_export if r["retained_pack_position"]==str(date_position))
                        assert (selected["dataset_id"],selected["pack_manifest_sha256"],json.loads(selected["retained_source_row_json"])["tag"])==("ifjz-ge4w",hashlib.sha256(regraw).hexdigest(),date_row[2])
                        date_cell=exact.locator("xpath=ancestor::tr").locator("td").nth(0)
                        expect(date_cell).to_have_text(date_row[0])
                        assert date_cell.evaluate("""cell => {
                            const wrap=cell.closest('[role="region"]');
                            const box=wrap.getBoundingClientRect(), range=document.createRange();
                            range.selectNodeContents(cell);
                            const date=range.getBoundingClientRect(), link=cell.nextElementSibling.querySelector('a').getBoundingClientRect();
                            return box.width>0 && date.width>0 && link.width>0 &&
                                date.left>=box.left-1 && date.right<=box.right+1 &&
                                link.left>=box.left-1 && link.right<=box.right+1;
                        }"""), f"{width}px initial chronology viewport must show the date and exact evidence link"
                        t.screenshot(path=str(OUT/f"{width}-nursing-chronology-date-range.png"))
                        exact.click()
                        expect(chrono.locator("#nursing-finding-record")).to_be_visible(timeout=30000)
                        assert f"position={date_position}" in chrono.url
                        chrono.go_back()
                        expect(first).to_have_value(date_row[0],timeout=30000)
                        expect(exact).to_be_visible()
                        chrono.reload()
                        expect(last).to_have_value(date_row[0],timeout=30000)
                        expect(chronology_source).to_have_value("fire_citations:survey_date")
                        with chrono.expect_download() as reopened:
                            pane.get_by_role("button",name="Export matching date references",exact=True).click()
                        assert all_dates.value.path().read_bytes()==reopened.value.path().read_bytes()
                        chronology_source.select_option("penalties:reported_payment_denial_start")
                        dm.select_option("undated")
                        expect(first).to_have_count(0)
                        expect(last).to_have_count(0)
                        dm.select_option("")
                        expect(first).to_have_value(date_row[0])
                        expect(last).to_have_value(date_row[0])
                        dm.select_option("undated")
                        expect(first).to_have_count(0)
                        apply.click()
                        expect(dm).to_have_value("undated",timeout=30000)
                        assert "nc_from=" not in chrono.url and "nc_to=" not in chrono.url
                        expect(pane.get_by_text("no dates inferred.",exact=False)).to_be_visible()
                        expect(pane.locator('input[name=nc_from]')).to_have_count(0)
                        pane.screenshot(path=str(OUT/f"{width}-nursing-chronology-undated.png"))
                        chrono.goto(chrono.url.replace("penalties%3Areported_payment_denial_start","unsupported"))
                        expect(pane.get_by_text("Invalid chronology filter.",exact=False)).to_be_visible(timeout=30000)
                        expect(pane.get_by_role("button",name="Export matching date references",exact=True)).to_have_count(0)
                    finally:
                        chrono.close()
                invalid_compare=page.url.replace(f"compare_position={related_position}",f"compare_position={date_position}")
                page.goto(invalid_compare);ready("nursing-finding")
                expect(compare.get_by_role("heading",name="Comparison unavailable")).to_be_visible()
                expect(compare.get_by_role("button",name="Export two-row comparison")).to_have_count(0)
                expect(compare.get_by_text("Selected row CMS code",exact=False)).to_have_count(0)
                page.go_back();ready("nursing-finding")
                expect(compare.get_by_role("heading",name="Compare two retained findings")).to_be_visible()
                compare.get_by_role("link",name="Back to same-tag history",exact=True).click();ready("nursing-finding")
                expect(compare).to_have_count(0)
                expect(same.locator("tbody tr")).to_have_count(1)
                same.get_by_role("link",name=f"Open retained row {related_position}",exact=True).click();ready("nursing-finding")
                assert page.locator("#nursing-finding-record").get_by_text(related_row[0],exact=True).count()==1
                assert page.locator("#nursing-finding-provenance").get_by_text(str(related_position),exact=True).count()==1
                same.get_by_role("link",name="Back to the finding you started from",exact=True).click();ready("nursing-finding")
                assert page.locator("#nursing-finding-record").get_by_text(ny_obs["fire_citations"][date_position-1][0],exact=True).count()==1
                page.get_by_role("link",name="Back to facility date context",exact=True).click();ready("facility")
                expect(newest.locator('select[name=nursing_context_date]')).to_have_value(ny_date)
                if width==390:
                    # Real second page: F0600 has ten retained rows in Arizona provider 035250.
                    az_bytes=(ROOT/"web/cms-nursing-regulatory/shards/AZ-7.json").read_bytes()
                    assert hashlib.sha256(az_bytes).hexdigest()==regmanifest["shards"]["AZ-7"]["sha256"]
                    az_rows=json.loads(az_bytes)["records"]["035250"]["health_citations"]
                    az_same=[(i,row) for i,row in enumerate(az_rows,1) if row[2]=="F0600"]
                    assert len(az_same)==10 and az_same[-1][0]==26
                    az_route=BASE+"#nursing-finding?ccn=035250&state=AZ&family=health_citations&position=1&edition="+regmanifest["release"]+"&pack="+hashlib.sha256(regraw).hexdigest()
                    page.goto(az_route);ready("nursing-finding")
                    same.locator("summary").press("Enter")
                    expect(same.locator("tbody tr")).to_have_count(8)
                    same.get_by_role("link",name="Next same-tag records",exact=True).click();ready("nursing-finding")
                    expect(same.get_by_text("Same-tag history page 2 of 2",exact=True)).to_be_visible()
                    expect(same.locator("tbody tr")).to_have_count(1)
                    assert same.locator("tbody td").first.inner_text()==az_same[-1][1][0]
                    second_bookmark=page.url
                    same.get_by_role("link",name="Open retained row 26",exact=True).click();ready("nursing-finding")
                    assert page.locator("#nursing-finding-provenance").get_by_text("26",exact=True).count()==1
                    page.go_back();ready("nursing-finding");assert page.url==second_bookmark
                    expect(same.get_by_text("Same-tag history page 2 of 2",exact=True)).to_be_visible()
                    same.get_by_role("link",name="Previous same-tag records",exact=True).click();ready("nursing-finding")
                    expect(same.locator("tbody tr")).to_have_count(8)
                page.goto(ny_route+"&nursing_context_date="+ny_date+"&nursing_context_axis=health_citations:reported_correction_date");ready("facility")
                expect(newest.locator('select[name=nursing_context_axis]')).to_have_value("health_citations:reported_correction_date")
                assert newest.locator("#nursing-date-context-records").count()==0
                assert newest.get_by_role("button",name="Export selected date-context records",exact=True).is_disabled()
            page.goto(regurl);ready("facility")
            regsec.locator('select[name=regulatory_source]').select_option("health_citations")
            regdetail.get_by_role("button",name="Next",exact=True).click()
            assert regdetail.locator("tbody tr").first.locator("td").first.inner_text()==regobs["health_citations"][25][0]
            assert regdetail.locator("tbody tr").first.locator("td").nth(2).inner_text()==regobs["health_citations"][25][2]
            regdetail.get_by_role("button",name="Previous",exact=True).click()
            assert regdetail.locator("tbody tr").first.locator("td").nth(2).inner_text()==regobs["health_citations"][0][2]
            regsec.locator('input[name=regulatory_q]').fill(regobs["health_citations"][0][0])
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            filtered=[row for row in regobs["health_citations"] if any(regobs["health_citations"][0][0] in str(v) for v in row if v is not None)]
            assert regdetail.get_by_text(f"{len(filtered):,} matching regulatory source records of {len(regobs['health_citations']):,} for this provider.",exact=True).count()==1
            regsec.locator('input[name=regulatory_q]').fill("no-match-verified-fixture-XYZ")
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            assert regdetail.get_by_text("No records match the current filter.",exact=True).count()==1
            assert regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).is_disabled()
            assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            # Corrupt only this provider shard; retain the existing dossier and
            # display no invented regulatory data or compliance status.
            regpattern="**/web/cms-nursing-regulatory/shards/"+regshard+".json?*"
            page.route(regpattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("facility")
            assert page.locator("#nursing-regulatory-history[data-ready=error]").get_by_text("Verified individual regulatory records are unavailable.",exact=False).count()==1
            assert page.locator("#nursing-regulatory-history tbody tr").count()==0
            page.unroute(regpattern)
            # The preceding deliberate corruption is still rendered at the same hash.
            # Reload after removing the interception and require verified data recovery.
            page.reload();ready("facility")
            regsec.wait_for(timeout=30000)
            # Native citation detail uses immutable array position, never a fabricated CMS ID.
            for family in ("health_citations","fire_citations"):
                page.goto(regurl);ready("facility")
                regsec.locator('select[name=regulatory_source]').select_option(family)
                first=regobs[family][0]
                regdetail.locator("tbody tr").first.locator("td").nth(2).get_by_role("link").click()
                ready("nursing-finding")
                finding=page.locator("#nursing-finding-record")
                assert finding.get_by_text(first[2],exact=True).count()>=1
                assert finding.get_by_text(first[4] or "Not reported",exact=True).count()>=1
                assert page.locator("#nursing-finding-correction").get_by_role("heading",name="Reported correction evidence").count()==1
                assert page.locator("#nursing-finding-provenance").get_by_text("1",exact=True).count()==1
                assert page.get_by_text("not a CMS citation ID",exact=False).count()==1
                with page.expect_download() as dl:page.get_by_role("button",name="Export exact finding",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:one=list(csv.DictReader(f))
                assert len(one)==1 and one[0]["retained_pack_position"]=="1"
                assert one[0]["directory_ccn"]==regccn and one[0]["directory_state"]==regstate
                assert one[0]["source"]==family and one[0]["dataset_id"]==regmanifest["sources"][family]["dataset"]
                assert one[0]["pack_manifest_sha256"]=="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
                assert [one[0][k] for k in regmanifest["sources"][family]["fields"]]==[csv_value(v) for v in first]
                page.evaluate("window.scrollTo(0,0)");capture("nursing-finding-"+family)
                page.locator("#nursing-finding-correction").scroll_into_view_if_needed();capture("nursing-correction-"+family)
                page.get_by_role("link",name="Back to facility regulatory history").click();ready("facility")
                assert regsec.locator('select[name=regulatory_source]').input_value()==family
                assert regdetail.locator("tbody tr").first.locator("td").nth(2).inner_text()==first[2]
            invalid={"ccn":regccn,"state":regstate,"family":"health_citations","edition":"2026-10-28","pack":"509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948","position":len(regobs["health_citations"])+1}
            page.goto(BASE+"#nursing-finding?"+urlencode(invalid));ready("error")
            assert page.get_by_text("Exact retained nursing finding not found",exact=True).count()==1
            invalid.update(position=1,pack="0"*64)
            page.goto(BASE+"#nursing-finding?"+urlencode(invalid));ready("error")
            assert page.get_by_text("Nursing finding edition is unavailable",exact=False).count()==1
            # Exact nursing links are a one-row identity, not a last-parameter preference.
            # The independently reconciled AZ infrastructure exemplar is also a live fire citation.
            az_raw=(regroot/"shards/AZ-7.json").read_bytes()
            az_pin=regmanifest["shards"]["AZ-7"]
            assert len(az_raw)==az_pin["bytes"] and hashlib.sha256(az_raw).hexdigest()==az_pin["sha256"]
            az_pack=json.loads(az_raw)["records"]["035070"]["fire_citations"]
            assert az_pack is not None and az_pack[2][0]=="2024-03-28" and az_pack[2][2]=="K0521" and az_pack[0][2]=="K0324"
            az_identity={"ccn":"035070","state":"AZ","family":"fire_citations","edition":regmanifest["release"],"pack":hashlib.sha256(regraw).hexdigest(),"position":3}
            az_exact=BASE+"#nursing-finding?"+urlencode(az_identity)
            page.goto(az_exact);ready("nursing-finding")
            az_finding=page.locator("#nursing-finding-record")
            expect(az_finding.get_by_text("K0521",exact=True)).to_be_visible()
            page.reload();ready("nursing-finding")
            with page.expect_download() as az_csv:
                page.get_by_role("button",name="Export exact finding",exact=True).click()
            with open(az_csv.value.path(),newline="",encoding="utf-8") as csv_az:
                az_export=list(csv.DictReader(csv_az))
            assert len(az_export)==1 and az_export[0]["retained_pack_position"]=="3"
            assert [az_export[0][k] for k in regmanifest["sources"]["fire_citations"]["fields"]]==[csv_value(x) for x in az_pack[2]]
            for n,ambiguity in enumerate(("position=1","pos%69tion=1","position=3","state=AZ","related_from=1&related_from=2")):
                page.goto(az_exact+"&"+ambiguity);ready("error")
                expect(page.get_by_text("Invalid or ambiguous exact nursing finding link. No different record was substituted.",exact=True)).to_be_visible()
                assert page.locator("#nursing-finding-record").count()==0
                assert page.get_by_role("button",name="Export exact finding",exact=True).count()==0
                if n==0:
                    page.screenshot(path=str(OUT/f"{width}-nursing-finding-ambiguous.png"),animations="disabled")
                    page.go_back();ready("nursing-finding")
                    assert page.url==az_exact
                    expect(az_finding.get_by_text("K0521",exact=True)).to_be_visible()
                    page.go_forward();ready("error")
                    page.reload();ready("error")
                page.go_back();ready("nursing-finding")
                expect(az_finding.get_by_text("K0521",exact=True)).to_be_visible()
            # Unrelated analytics query fields are not acting as source selectors.
            page.goto(az_exact+"&utm_source=fixture&utm_source=another");ready("nursing-finding")
            expect(az_finding.get_by_text("K0521",exact=True)).to_be_visible()
            if b'out.id="nursing-finding-water-guidance"' in (ROOT/"product/product.js").read_bytes():
                water=page.locator("#nursing-finding-water-guidance")
                expect(water).to_have_count(0)
                ak_raw=(regroot/"shards/AK-0.json").read_bytes();ak_pin=regmanifest["shards"]["AK-0"]
                assert len(ak_raw)==ak_pin["bytes"] and hashlib.sha256(ak_raw).hexdigest()==ak_pin["sha256"]
                ak=json.loads(ak_raw)["records"]
                water_pin=hashlib.sha256(regraw).hexdigest()
                f880_routes=[
                    ("025018",4,"2025-11-21","F0880","on or after"),
                    ("025027",22,"2024-02-16","F0880","predates"),
                    ("025018",1,"2026-03-26","F0684",None),
                ]
                for fccn,fpos,fdate,ftag,phrase in f880_routes:
                    exact_row=ak[fccn]["health_citations"][fpos-1]
                    assert exact_row[0]==fdate and exact_row[2]==ftag
                    opts=dict(ccn=fccn,state="AK",family="health_citations",position=fpos,edition=regmanifest["release"],pack=water_pin)
                    page.goto(BASE+"#nursing-finding?"+urlencode(opts));ready("nursing-finding")
                    expect(page.locator("#nursing-finding-record").get_by_text(ftag,exact=True)).to_be_visible()
                    if phrase is None:
                        expect(water).to_have_count(0)
                        continue
                    expect(water).to_contain_text(phrase)
                    expect(water).to_contain_text("does not establish a water-system deficiency, a Legionella finding or an outbreak")
                    expect(water.locator("span[title]")).to_have_attribute("title","CMS Appendix PP F880 water guidance — https://www.cms.gov/Regulations-and-Guidance/Guidance/Manuals/Downloads/som107ap_pp_guidelines_ltcf.pdf#page=822")
                    expect(water.locator("a")).to_have_count(0)
                    assert water.evaluate("el => {const r=el.getBoundingClientRect(); return r.left>=0 && r.right<=innerWidth+1 && el.scrollWidth<=el.clientWidth+1}")
                    if width in (390,1440) and fpos==4:
                        water.screenshot(path=str(OUT/f"{width}-nursing-f880-water-guidance.png"),animations="disabled")
                        with page.expect_download() as fdl:
                            page.get_by_role("button",name="Export exact finding",exact=True).click()
                        with open(fdl.value.path(),newline="",encoding="utf-8") as source_export:
                            only,=list(csv.DictReader(source_export))
                        assert only["retained_pack_position"]==str(fpos)
                        assert [only[k] for k in regmanifest["sources"]["health_citations"]["fields"]]==[csv_value(x) for x in exact_row]
                page.go_back();ready("nursing-finding");expect(water).to_contain_text("predates")
            # Exact filtered second-page citation selection: independently read pinned
            # provider rows, not the displayed order or a synthetic citation identity.
            trace_shard=(regroot/"shards/DC-3.json").read_bytes()
            assert hashlib.sha256(trace_shard).hexdigest()==regmanifest["shards"]["DC-3"]["sha256"]
            trace_rows=json.loads(trace_shard)["records"]["095014"]["health_citations"]
            trace_query="source_reports_date_of_correction"
            trace_matches=[(i+1,row) for i,row in enumerate(trace_rows) if row[7]==trace_query]
            assert len(trace_rows)==51 and len(trace_matches)==43 and trace_matches[25][0]==32
            assert regdirectory["095014"]=="DC"
            trace_url=BASE+"#facility?"+urlencode({"source":"nursing","state":"DC","ccn":"095014","regulatory_source":"health_citations"})
            page.goto(trace_url);ready("facility");regsec.wait_for(timeout=30000)
            regsec.locator('input[name=regulatory_q]').fill(trace_query)
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            assert regdetail.get_by_text("43 matching regulatory source records of 51 for this provider.",exact=True).count()==1
            with page.expect_download() as dl:
                regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:trace_export=list(csv.DictReader(f))
            trace_fields=regmanifest["sources"]["health_citations"]["fields"]
            assert len(trace_export)==43
            for exported_row,(_,source_row) in zip(trace_export,trace_matches):
                assert exported_row["directory_ccn"]=="095014" and exported_row["directory_state"]=="DC"
                assert exported_row["source"]=="health_citations" and exported_row["dataset_id"]=="r5ix-sfxw"
                assert exported_row["release"]=="2026-10-28" and exported_row["association"]=="exact_ccn_state"
                assert [exported_row[k] for k in trace_fields]==[csv_value(v) for v in source_row]
            regdetail.get_by_role("button",name="Next",exact=True).click()
            assert regdetail.get_by_text("Page 2 of 2",exact=True).count()==1
            assert regdetail.locator("tbody tr").count()==18
            trace_position,trace_row=trace_matches[25]
            trace_link=regdetail.locator("tbody tr").first.locator("td").nth(2).get_by_role("link")
            assert trace_link.inner_text()==trace_row[2]
            regdetail.scroll_into_view_if_needed();capture("nursing-filtered-page-two")
            trace_link.click();ready("nursing-finding")
            assert page.locator("#nursing-finding-provenance").get_by_text(str(trace_position),exact=True).count()==1
            with page.expect_download() as dl:
                page.get_by_role("button",name="Export exact finding",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:trace_selected=list(csv.DictReader(f))
            assert len(trace_selected)==1 and trace_selected[0]["retained_pack_position"]=="32"
            assert trace_selected[0]["directory_ccn"]=="095014" and trace_selected[0]["directory_state"]=="DC"
            assert trace_selected[0]["source"]=="health_citations" and trace_selected[0]["dataset_id"]=="r5ix-sfxw"
            assert trace_selected[0]["pack_manifest_sha256"]=="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
            assert [trace_selected[0][k] for k in trace_fields]==[csv_value(v) for v in trace_row]
            page.get_by_role("link",name="Back to facility regulatory history").click();ready("facility");regsec.wait_for(timeout=30000)
            assert regsec.locator('select[name=regulatory_source]').input_value()=="health_citations"
            assert regsec.locator('input[name=regulatory_q]').input_value()==trace_query
            assert regdetail.get_by_text("Page 2 of 2",exact=True).count()==1
            assert regdetail.locator("tbody tr").count()==18
            assert regdetail.locator("tbody tr").first.locator("td").nth(2).inner_text()==trace_row[2]
            page.reload();ready("facility");regsec.wait_for(timeout=30000)
            assert regsec.locator('input[name=regulatory_q]').input_value()==trace_query
            assert regdetail.get_by_text("Page 2 of 2",exact=True).count()==1
            assert regdetail.locator("tbody tr").count()==18
            assert regdetail.locator("tbody tr").first.locator("td").nth(2).inner_text()==trace_row[2]
            regulatory_checks.append({"width":width,"source":"health_citations","fixture":"DC:095014","filtered_rows":43,"page":2,"retained_pack_position":32,"csv_parity":True,"return_reload":True})
            # Structured exact correction-evidence filter; no inferred correction.
            page.goto(trace_url);ready("facility");regsec.wait_for(timeout=30000)
            correction_filter=regsec.locator('select[name=regulatory_correction]')
            correction_filter.select_option(trace_query)
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            assert regdetail.get_by_text("43 matching regulatory source records of 51 for this provider.",exact=True).count()==1
            with page.expect_download() as dl:
                regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:structured_export=list(csv.DictReader(f))
            assert structured_export==trace_export
            regdetail.get_by_role("button",name="Next",exact=True).click()
            regdetail.locator("tbody tr").first.locator("td").nth(2).get_by_role("link").click();ready("nursing-finding")
            assert page.locator("#nursing-finding-provenance").get_by_text("32",exact=True).count()==1
            page.get_by_role("link",name="Back to facility regulatory history").click();ready("facility");regsec.wait_for(timeout=30000)
            assert correction_filter.input_value()==trace_query
            assert regdetail.get_by_text("Page 2 of 2",exact=True).count()==1
            page.reload();ready("facility");regsec.wait_for(timeout=30000)
            assert correction_filter.input_value()==trace_query
            assert regdetail.locator("tbody tr").count()==18
            for evidence,expected_count in [("source_reports_plan",6),("source_reports_past_noncompliance",2),("not_reported",0),("invalid",0)]:
                assert sum(row[7]==evidence for row in trace_rows)==expected_count if evidence not in ("not_reported","invalid") else not any(row[7] in (None,"") for row in trace_rows)
                correction_filter.select_option(evidence)
                regsec.get_by_role("button",name="Apply filters",exact=True).click()
                assert regdetail.get_by_text(f"{expected_count} matching regulatory source records of 51 for this provider.",exact=True).count()==1
                assert regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).is_disabled()==(expected_count==0)
            correction_filter.select_option(trace_query)
            regsec.locator('input[name=regulatory_q]').fill("no-match-structured-fixture")
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            assert regdetail.get_by_text("0 matching regulatory source records of 51 for this provider.",exact=True).count()==1
            regsec.locator('input[name=regulatory_q]').fill("")
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            correction_filter.scroll_into_view_if_needed();capture("nursing-structured-correction-controls")
            regsec.locator('select[name=regulatory_source]').select_option("survey_dates")
            assert correction_filter.count()==0
            regsec.locator('select[name=regulatory_source]').select_option("health_citations")
            assert correction_filter.input_value()==""
            assert regdetail.get_by_text("51 matching regulatory source records of 51 for this provider.",exact=True).count()==1
            regulatory_checks.append({"width":width,"source":"health_citations","fixture":"DC:095014","structured_correction":True,"csv_parity":True,"return_reload":True})
            # Visible selected wording mirrors native option text without changing accessible names.
            def selected_wording(control):
                helper=control.locator("xpath=..").locator(".nursing-selected-option")
                assert helper.count()==1 and helper.get_attribute("aria-hidden")=="true"
                assert helper.text_content()==control.locator("option:checked").text_content()
                assert helper.is_visible()==(width<=2200)
                if width<=2200:
                    assert helper.evaluate("""el => {const b=el.getBoundingClientRect(),p=el.parentElement.getBoundingClientRect();const range=document.createRange();range.selectNodeContents(el);return b.width>0&&b.height>0&&b.left>=p.left-1&&b.right<=p.right+1&&el.scrollWidth<=el.clientWidth+1&&[...range.getClientRects()].every(r=>r.left>=b.left-1&&r.right<=b.right+1&&r.top>=b.top-1&&r.bottom<=b.bottom+1)}""")
                assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
            # Structured citation dates and exact source severity; both families.
            for family,date,code,total,expected_positions in [
                ("health_citations","2025-08-29","D",51,[1,2]),
                ("fire_citations","2024-07-16","E",7,[1]),
            ]:
                source_rows=json.loads(trace_shard)["records"]["095014"][family]
                expected=[(i+1,row) for i,row in enumerate(source_rows) if row[0]==date and row[5]==code and row[7]==trace_query]
                assert len(source_rows)==total and [i for i,_ in expected]==expected_positions
                regsec.locator('select[name=regulatory_source]').select_option(family)
                date_from=regsec.locator('input[name=regulatory_from]')
                date_to=regsec.locator('input[name=regulatory_to]')
                severity_filter=regsec.locator('select[name=regulatory_severity]')
                date_from.fill(date);date_to.fill(date);severity_filter.select_option(code)
                correction_filter.select_option(trace_query)
                regsec.get_by_role("button",name="Apply filters",exact=True).click()
                assert regdetail.get_by_text(f"{len(expected)} matching regulatory source records of {total} for this provider.",exact=True).count()==1
                with page.expect_download() as dl:
                    regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:date_export=list(csv.DictReader(f))
                fields=regmanifest["sources"][family]["fields"]
                assert len(date_export)==len(expected)
                for exported,(_,row) in zip(date_export,expected):
                    assert exported["source"]==family and exported["directory_ccn"]=="095014" and exported["directory_state"]=="DC"
                    assert exported["dataset_id"]==regmanifest["sources"][family]["dataset"]
                    assert exported["release"]==regmanifest["release"] and exported["association"]=="exact_ccn_state"
                    assert [exported[k] for k in fields]==[csv_value(v) for v in row]
                family_control=regsec.get_by_role("combobox",name="Regulatory record type",exact=True)
                assert regsec.get_by_role("combobox",name="Reported correction evidence",exact=True).count()==1
                selected_wording(family_control);selected_wording(correction_filter)
                severity_filter.scroll_into_view_if_needed();capture("nursing-date-severity-"+family)
                regdetail.locator("tbody tr").first.locator("td").nth(2).get_by_role("link").click();ready("nursing-finding")
                with page.expect_download() as dl:
                    page.get_by_role("button",name="Export exact finding",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:selected=list(csv.DictReader(f))
                assert len(selected)==1 and selected[0]["retained_pack_position"]==str(expected[0][0])
                assert [selected[0][k] for k in fields]==[csv_value(v) for v in expected[0][1]]
                page.get_by_role("link",name="Back to facility regulatory history").click();ready("facility");regsec.wait_for(timeout=30000)
                for reload in (False,True):
                    if reload:page.reload();ready("facility");regsec.wait_for(timeout=30000)
                    assert date_from.input_value()==date and date_to.input_value()==date
                    assert severity_filter.input_value()==code and correction_filter.input_value()==trace_query
                    selected_wording(family_control);selected_wording(correction_filter)
                    assert regdetail.locator("tbody tr").count()==len(expected)
                for bad_from,bad_to in [("2025-02-30",date),("2099-01-01",date)]:
                    date_from.fill(bad_from);date_to.fill(bad_to)
                    regsec.get_by_role("button",name="Apply filters",exact=True).click()
                    assert regdetail.get_by_text("Invalid survey date range. Use valid YYYY-MM-DD dates in ascending order.",exact=True).count()==1
                    assert regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).is_disabled()
                date_from.fill("");date_to.fill("");severity_filter.select_option("not_reported")
                regsec.get_by_role("button",name="Apply filters",exact=True).click()
                assert regdetail.get_by_text(f"0 matching regulatory source records of {total} for this provider.",exact=True).count()==1
                regsec.locator('select[name=regulatory_source]').select_option("survey_dates")
                assert date_from.count()==date_to.count()==severity_filter.count()==0
                regulatory_checks.append({"width":width,"source":family,"fixture":"DC:095014","structured_date_severity":True,"positions":expected_positions,"csv_parity":True,"return_reload":True})
            # Standalone applied bookmark and history before opening a finding.
            from urllib.parse import parse_qs, urlsplit
            def regulatory_bookmark():
                return {k:v[0] for k,v in parse_qs(urlsplit(page.url).fragment.partition("?")[2]).items()}
            page.goto(trace_url);ready("facility");regsec.wait_for(timeout=30000)
            correction_filter.select_option(trace_query)
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            first_bookmark=page.url
            assert regulatory_bookmark()["regulatory_correction"]==trace_query
            assert regulatory_bookmark()["regulatory_page"]=="1"
            regdetail.get_by_role("button",name="Next",exact=True).click()
            second_bookmark=page.url
            assert regulatory_bookmark()["regulatory_page"]=="2" and first_bookmark!=second_bookmark
            page.reload();ready("facility");regsec.wait_for(timeout=30000)
            assert correction_filter.input_value()==trace_query and regdetail.locator("tbody tr").count()==18
            with page.expect_download() as dl:
                regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:bookmark_export=list(csv.DictReader(f))
            assert bookmark_export==trace_export
            assert "position=32" in regdetail.locator("tbody tr").first.locator("td").nth(2).get_by_role("link").get_attribute("href")
            page.go_back();expect(regdetail.get_by_text("Page 1 of 2",exact=True)).to_be_visible(timeout=30000)
            assert page.url==first_bookmark and regdetail.locator("tbody tr").count()==25
            page.go_forward();expect(regdetail.get_by_text("Page 2 of 2",exact=True)).to_be_visible(timeout=30000)
            assert page.url==second_bookmark and regdetail.locator("tbody tr").count()==18
            page.goto(trace_url);ready("facility");regsec.wait_for(timeout=30000)
            regsec.locator('select[name=regulatory_source]').select_option("fire_citations")
            regsec.locator('input[name=regulatory_from]').fill("2024-07-16")
            regsec.locator('input[name=regulatory_to]').fill("2024-07-16")
            regsec.locator('select[name=regulatory_severity]').select_option("E")
            correction_filter.select_option(trace_query)
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            fire_bookmark=page.url
            assert regulatory_bookmark()["regulatory_from"]=="2024-07-16" and regulatory_bookmark()["regulatory_to"]=="2024-07-16"
            assert regulatory_bookmark()["regulatory_severity"]=="E" and regulatory_bookmark()["regulatory_correction"]==trace_query
            page.reload();ready("facility");regsec.wait_for(timeout=30000)
            assert regdetail.locator("tbody tr").count()==1 and regsec.locator('select[name=regulatory_severity]').input_value()=="E"
            assert "position=1&" in regdetail.locator("tbody tr").first.locator("td").nth(2).get_by_role("link").get_attribute("href")
            regsec.locator('input[name=regulatory_from]').fill("2025-02-30")
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            assert regulatory_bookmark()["regulatory_from"]=="2025-02-30"
            page.reload();ready("facility");regsec.wait_for(timeout=30000)
            assert regdetail.get_by_text("Invalid survey date range. Use valid YYYY-MM-DD dates in ascending order.",exact=True).count()==1
            assert regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).is_disabled()
            regsec.locator('select[name=regulatory_source]').select_option("survey_dates")
            assert regulatory_bookmark()["regulatory_source"]=="survey_dates"
            assert not any(k in regulatory_bookmark() for k in ("regulatory_q","regulatory_correction","regulatory_from","regulatory_to","regulatory_severity"))
            page.reload();ready("facility");regsec.wait_for(timeout=30000)
            assert correction_filter.count()==0
            page.goto(fire_bookmark);ready("facility");regsec.wait_for(timeout=30000)
            assert regdetail.locator("tbody tr").count()==1
            regulatory_checks.append({"width":width,"source":"health_citations/fire_citations","fixture":"DC:095014","standalone_bookmark":True,"history":True,"csv_parity":True,"invalid_reset":True})
            family_control=regsec.get_by_role("combobox",name="Regulatory record type",exact=True)
            selected_wording(family_control);selected_wording(correction_filter)
            for evidence in ("source_reports_plan","source_reports_past_noncompliance","not_reported","invalid",trace_query):
                correction_filter.select_option(evidence);selected_wording(correction_filter)
            # Keyboard interaction remains with the native control; selection text follows it.
            correction_filter.focus();correction_filter.press("Home");selected_wording(correction_filter)
            correction_filter.select_option(trace_query);selected_wording(correction_filter)
            correction_filter.scroll_into_view_if_needed();capture("nursing-readable-selected-options")
            family_control.select_option("survey_dates");selected_wording(family_control);assert correction_filter.count()==0
            page.go_back();expect(correction_filter).to_be_visible(timeout=30000);selected_wording(family_control);selected_wording(correction_filter)
            assert correction_filter.input_value()==trace_query and regdetail.locator("tbody tr").count()==1
            regulatory_checks.append({"width":width,"source":"health_citations/fire_citations","fixture":"DC:095014","selected_option_wording":True,"native_semantics":True,"visible_helper":width<=2200,"history":True})
            # Scoped nursing result-table overflow, full-column access and keyboard navigation.
            for family,bookmark,expected_count in (("health_citations",second_bookmark,18),("fire_citations",fire_bookmark,1)):
                page.goto(bookmark);ready("facility");regsec.wait_for(timeout=30000)
                region=regdetail.get_by_role("region",name="Regulatory result table",exact=True)
                expect(region).to_be_visible(timeout=30000)
                assert region.get_attribute("tabindex")=="0"
                assert regsec.locator(".table-scroll").first.get_attribute("role") is None
                assert region.locator("tbody tr").count()==expected_count
                fields=regmanifest["sources"][family]["fields"]
                expected_headers=page.evaluate("(fields)=>fields.map(k=>nursingRegulatoryFields[k]||k)",fields)
                assert region.locator("thead th").all_text_contents()==expected_headers
                hint=regdetail.locator("#nursing-regulatory-scroll-hint")
                overflow=region.evaluate("el=>el.scrollWidth>el.clientWidth+1")
                if width==390:assert overflow
                if overflow:
                    expect(hint).to_be_visible()
                    expect(hint).to_have_text("Scroll horizontally to view all columns, or focus the table and use the left and right arrow keys.")
                    assert region.get_attribute("aria-describedby")=="nursing-regulatory-scroll-hint"
                    region.scroll_into_view_if_needed()
                    region.evaluate("el=>el.scrollLeft=0");region.focus()
                    assert region.evaluate("el=>document.activeElement===el")
                    assert region.evaluate("el=>el.scrollLeft===0")
                    page.keyboard.press("ArrowRight")
                    # Locator property assertions respect the existing CSP (no string eval).
                    expect(region).not_to_have_js_property("scrollLeft",0,timeout=30000)
                    assert region.evaluate("el=>el.scrollLeft>0"),(width,family,"ArrowRight did not scroll")
                    region.evaluate("el=>el.scrollLeft=el.scrollWidth")
                    assert region.evaluate("el=>{const r=el.getBoundingClientRect(),last=el.querySelector('thead th:last-child').getBoundingClientRect();return Math.abs(el.scrollWidth-el.clientWidth-el.scrollLeft)<=2&&last.right<=r.right+1}")
                    expect(hint).to_have_text("Scroll horizontally to view all columns, or focus the table and use the left and right arrow keys.")
                    capture("nursing-regulatory-table-end-"+family)
                    region.evaluate("el=>el.scrollLeft=0")
                else:
                    expect(hint).to_be_hidden()
                    assert region.get_attribute("aria-describedby") is None
                assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
                assert region.locator("tbody tr").first.locator("td").nth(2).get_by_role("link").get_attribute("href")
                with page.expect_download() as dl:
                    regdetail.get_by_role("button",name="Export matching regulatory records",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:table_export=list(csv.DictReader(f))
                if family=="health_citations":assert table_export==trace_export
                else:
                    assert len(table_export)==1 and [table_export[0][k] for k in fields]==[csv_value(v) for v in json.loads(trace_shard)["records"]["095014"][family][0]]
                region.scroll_into_view_if_needed();capture("nursing-regulatory-table-start-"+family)
                regulatory_checks.append({"width":width,"source":family,"fixture":"DC:095014","table_region":True,"overflow":overflow,"keyboard_scroll":overflow,"columns":len(fields),"csv_parity":True})
            regsec.locator('select[name=regulatory_severity]').select_option("not_reported")
            regsec.get_by_role("button",name="Apply filters",exact=True).click()
            assert regdetail.get_by_role("region",name="Regulatory result table",exact=True).count()==0
            assert regdetail.locator("#nursing-regulatory-scroll-hint").count()==0
            page.goto(fire_bookmark);ready("facility");regsec.wait_for(timeout=30000)
            # Synthetic values exercise the actual predicate without changing source records.
            assert page.evaluate("""() => {
                const row=(d,s)=>[d,null,null,null,null,s];
                const m=nursingCitationDateSeverityMatches;
                return m(row(null,null),"","","not_reported") &&
                    !m(row(null,"D"),"2024-01-01","","D") &&
                    !m(row("2024-02-30","D"),"2024-01-01","","D") &&
                    m(row("2024-02-29","Z"),"2024-02-29","2024-02-29","other") &&
                    !m(row("2024-02-29","D"),"","","invalid") &&
                    !m(row("2024-02-29","D"),"2024-03-01","2024-02-01","D");
            }""")
            # Reconcile the hospital dossier with real source-native rows and all CSV fields.
            qs,qc,qsh,qr=qcorfixture
            source=qr["directory_sources"][0]
            page.goto(BASE+"#facility?"+urlencode({"source":source,"state":qs,"ccn":qc}));ready("facility")
            hsec=page.locator("#hospital-qcor-history[data-ready=true]");hsec.wait_for(timeout=30000)
            hd=hsec.locator("#hospital-qcor-results")
            expected=qr["rows"]
            summary=page.locator("#client-facility-summary[data-ready=true]")
            for metric,kind in (("hospital-tag-rows","tag"),("hospital-memo-rows","memo")):
                assert summary.locator(f'[data-metric="{metric}"] strong').inner_text()==f"{sum(x[7]==kind for x in expected):,}"
            page.evaluate("window.scrollTo(0,0)")
            capture("client-hospital-summary")
            assert hd.locator("tbody tr").count()==25
            assert hd.locator("tbody tr").first.locator("td").first.inner_text()==str(expected[0][0])
            with page.expect_download() as dl:hd.get_by_role("button",name="Export matching hospital records").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
            assert len(exported)==len(expected)
            for row,original in zip(exported,expected):
                assert row["reported_ccn"]==qc and row["reported_state"]==qs and row["source_id"]=="FS-020"
                assert [row[k] for k in qcorfields]==[csv_value(v) for v in original]
            hd.scroll_into_view_if_needed();capture("hospital-qcor-all")

            # R07: reconcile the timeline against independent source-native rows.
            timeline=page.locator("#hospital-observation-timeline[data-ready=true]")
            timeline.wait_for(timeout=30000)
            timeline_results=timeline.locator("#hospital-timeline-results")
            def expected_timeline(state,ccn,source,bucket,hospital_record):
                pairs=[]
                if hospital_record and hospital_record["directory_sources"]==[source]:
                    pairs.extend(("hospital-qcor",str(x[0]),csv_value(x[2])) for x in hospital_record["rows"])
                if bucket in emmanifest["shards"]:
                    em_record=json.loads((emroot/"shards"/(bucket+".json")).read_bytes())["records"].get(ccn)
                    if em_record and em_record["directory_sources"]==[source]:
                        pairs.extend(("emtala-qcor",str(x[0]),csv_value(x[2])) for x in em_record["rows"])
                pairs.extend(("hpt-enforcement",str(x[0]),csv_value(x[8])) for x in hptstates.get(state,[]) if x[13]==[[source,state,ccn]])
                if source=="hospital":
                    pairs.extend(("cah-enriched",str(x[0]),csv_value(x[3])) for x in cahrows if x[1]==ccn and x[4]==state and x[12]=="one_exact_ccn_state_candidate" and x[13]==state)
                    pairs.extend(("cms-legal-notice",str(x[0]),x[1]) for x in (exact_hospital_notice_rows(state,ccn) or []))
                return sorted(pairs)
            def timeline_export():
                with page.expect_download() as dl:timeline_results.get_by_role("button",name="Export matching timeline observations").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:return list(csv.DictReader(file))
            timeline_expected=expected_timeline(qs,qc,source,qsh,qr)
            exported_timeline=timeline_export()
            assert sorted((x["source_key"],x["source_ordinal"],x["raw_date"]) for x in exported_timeline)==timeline_expected
            assert all(x["provider_source"]==source and x["reported_state"]==qs and x["provider_ccn"]==qc for x in exported_timeline)
            assert all("also in hospital QCOR" in x["overlap_scope"] for x in exported_timeline if x["source_key"]=="emtala-qcor")
            assert all("Prior reduced CAH edition excluded" in x["overlap_scope"] for x in exported_timeline if x["source_key"]=="cah-enriched")
            assert all(not x["qualified_date"] or len(x["qualified_date"])==10 for x in exported_timeline)
            timeline.locator('select[name=timeline_source]').select_option("hospital-qcor")
            timeline.get_by_role("button",name="Apply timeline filters").click()
            assert sorted((x["source_key"],x["source_ordinal"],x["raw_date"]) for x in timeline_export())==[x for x in timeline_expected if x[0]=="hospital-qcor"]
            timeline_results.scroll_into_view_if_needed();capture("hospital-timeline")
            if width in (390,1440):
                hist=page.context.new_page()
                try:
                    hist.goto(page.url)
                    ht=hist.locator("#hospital-observation-timeline[data-ready=true]")
                    expect(ht.locator('select[name=timeline_source]')).to_have_value("hospital-qcor",timeout=30000)
                    rr=ht.locator("#hospital-timeline-results")
                    first=rr.locator("tbody tr").first.locator("td").nth(3).get_by_role("link")
                    ordinal=first.inner_text()
                    assert ordinal in [x[1] for x in timeline_expected if x[0]=="hospital-qcor"]
                    with hist.expect_download() as before:
                        rr.get_by_role("button",name="Export matching timeline observations").click()
                    first.click()
                    expect(hist.locator("#hospital-finding-record")).to_have_count(1,timeout=30000)
                    assert f"ordinal={ordinal}" in hist.url
                    ret=hist.get_by_role("link",name="Back to filtered facility timeline",exact=True)
                    expect(ret).to_be_visible()
                    ret.scroll_into_view_if_needed()
                    hist.screenshot(path=str(OUT/f"{width}-hospital-finding-timeline-return.png"))
                    hist.go_back()
                    expect(ht.locator('select[name=timeline_source]')).to_have_value("hospital-qcor",timeout=30000)
                    hist.reload()
                    expect(ht.locator('select[name=timeline_source]')).to_have_value("hospital-qcor",timeout=30000)
                    assert first.inner_text()==ordinal
                    with hist.expect_download() as after:
                        rr.get_by_role("button",name="Export matching timeline observations").click()
                    assert before.value.path().read_bytes()==after.value.path().read_bytes()
                    first.click()
                    hist.get_by_role("link",name="Back to filtered facility timeline",exact=True).click()
                    expect(ht.locator('select[name=timeline_source]')).to_have_value("hospital-qcor",timeout=30000)
                    assert "timeline_focus=1" in hist.url
                    rr.get_by_role("button",name="Next",exact=True).click()
                    expect(rr.get_by_text("Page 2 of",exact=False)).to_be_visible()
                    second=first.inner_text()
                    assert second!=ordinal and "timeline_page=2" in hist.url
                    hist.reload()
                    expect(rr.get_by_text("Page 2 of",exact=False)).to_be_visible(timeout=30000)
                    assert first.inner_text()==second
                    rr.get_by_role("button",name="Previous",exact=True).click()
                    firstdate=rr.locator("tbody tr").first.locator("td").first.inner_text()
                    assert len(firstdate)==10
                    ht.locator('input[name=timeline_from]').fill(firstdate)
                    ht.locator('input[name=timeline_to]').fill(firstdate)
                    ht.get_by_role("button",name="Apply timeline filters").click()
                    assert "timeline_from="+firstdate in hist.url and "timeline_to="+firstdate in hist.url
                    hist.reload()
                    expect(ht.locator('input[name=timeline_from]')).to_have_value(firstdate,timeout=30000)
                    expect(ht.locator('input[name=timeline_to]')).to_have_value(firstdate)
                    assert first.inner_text()==ordinal
                    ht.locator("form").scroll_into_view_if_needed()
                    ht.locator("form").screenshot(path=str(OUT/f"{width}-hospital-timeline-restored-filters.png"))
                    hist.goto(hist.url.replace("timeline_source=hospital-qcor","timeline_source=unsupported"))
                    expect(rr.get_by_text("No supported timeline filter matches this link.",exact=False)).to_be_visible(timeout=30000)
                    expect(rr.get_by_role("button",name="Export matching timeline observations")).to_have_count(0)
                finally:
                    hist.close()
            timeline.locator('input[name=timeline_q]').fill("no-match-r07-fixture")
            timeline.get_by_role("button",name="Apply timeline filters").click()
            assert timeline_results.get_by_role("button",name="Export matching timeline observations").is_disabled()

            hd.get_by_role("button",name="Next",exact=True).click()
            assert hd.locator("tbody tr").first.locator("td").first.inner_text()==str(expected[25][0])
            hsec.locator('select[name=qcor_kind]').select_option("tag")
            hsec.get_by_role("button",name="Apply hospital filters").click()
            tagged=[v for v in expected if v[7]=="tag"]
            assert hd.get_by_text(f"{len(tagged):,} matching QCOR source rows of {len(expected):,}.",exact=True).count()==1
            hd.scroll_into_view_if_needed();capture("hospital-qcor-tags")
            hsec.locator('input[name=qcor_q]').fill("unmatched-test-string-482")
            hsec.get_by_role("button",name="Apply hospital filters").click()
            assert hd.get_by_role("button",name="Export matching hospital records").is_disabled()
            for qstate,qccn,qbucket,qrecord in (unmatched_qcor,ambiguous_qcor):
                page.goto(BASE+"#hospital-regulatory?"+urlencode({"state":qstate,"ccn":qccn}));ready("hospital-regulatory")
                # A hash-only transition can still have the previous route's ready marker.
                # Wait for the requested identity and the exact section to settle, then assert rows.
                qsec=page.locator("#hospital-qcor-history")
                try:
                    expect(page.get_by_role("searchbox",name="Reported CCN",exact=True)).to_have_value(qccn,timeout=30000)
                    expect(page.get_by_role("searchbox",name="Reported state (two letters)",exact=True)).to_have_value(qstate,timeout=30000)
                    expect(qsec).to_have_attribute("data-ready","true",timeout=30000)
                    expected_ordinals=[str(row[0]) for row in qrecord["rows"][:25]]
                    assert qsec.locator("#hospital-qcor-results tbody tr td:first-child").all_text_contents()==expected_ordinals
                except Exception:
                    try:
                        print("QCOR_EXACT_ROUTE_FAILURE",json.dumps({
                            "width":width,"state":qstate,"ccn":qccn,
                            "section_state":qsec.get_attribute("data-ready",timeout=1000),
                            "section_rows":qsec.locator("#hospital-qcor-results tbody tr").count(),
                            "expected_rows":min(25,len(qrecord["rows"])),
                            "requests":[item for item in readiness_failures if "/web/cms-qcor-hospital/" in item.get("path","")][-12:]}),flush=True)
                    except Exception as diagnostic_error:
                        print("QCOR_EXACT_ROUTE_DIAGNOSTIC_UNAVAILABLE",str(diagnostic_error),flush=True)
                    raise
                assert qsec.get_by_text("No exact directory candidate; source-native record only" if not qrecord["directory_sources"] else "Multiple exact CCN and state directory candidates; unresolved",exact=True).count()==1
                if qrecord["directory_sources"]:
                    page.goto(BASE+"#facility?"+urlencode({"source":qrecord["directory_sources"][0],"state":qstate,"ccn":qccn}));ready("facility")
                    assert page.locator("#hospital-qcor-history #hospital-qcor-results").count()==0
                    assert page.get_by_role("link",name="Inspect separate QCOR source record").count()==1
            page.goto(BASE+"#facility?"+urlencode({"source":source,"state":qs,"ccn":qc}));ready("facility")
            pattern="**/web/cms-qcor-hospital/shards/"+qsh+".json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("facility")
            assert page.locator("#hospital-qcor-history[data-ready=error]").count()==1
            assert page.locator("#hospital-qcor-history tbody tr").count()==0
            timeline=page.locator("#hospital-observation-timeline[data-ready=true]")
            timeline.wait_for(timeout=30000)
            assert timeline.locator("tbody tr").filter(has_text="Hospital QCOR").filter(has_text="Unavailable").count()==1
            assert timeline.locator("#hospital-timeline-results .facts div").filter(has_text="Hospital QCOR").get_by_text("Unavailable",exact=True).count()==1
            page.unroute(pattern)
            # Read an exact QCOR finding and its source-scoped event through native links.
            page.goto(BASE+"#hospital-regulatory?"+urlencode({"state":qs,"ccn":qc,"kind":"tag"}));ready("hospital-regulatory")
            hsrc=page.locator("#hospital-qcor-results")
            selected=next(x for x in expected if x[7]=="tag")
            selected_ordinal=str(selected[0])
            hsrc.locator("tbody tr").first.get_by_role("link",name=selected_ordinal,exact=True).click()
            ready("hospital-finding")
            finding=page.locator("#hospital-finding-record")
            for label,value in (("CMS certification number (CCN)",qc),("Reported state",qs),("Source row",selected_ordinal),("Survey event ID",selected[1]),("Survey date",selected[2]),("Reported tag",selected[4])):
                assert finding.locator(".facts div").filter(has=page.get_by_text(label,exact=True)).locator("dd").inner_text()==str(value)
            assert page.get_by_text("This is the publisher's generic tag description",exact=False).count()==1
            assert page.get_by_text("Inspection narrative, plan of correction",exact=False).count()==1
            group=[x for x in expected if x[1]==selected[1] and x[2]==selected[2]]
            event=page.locator("#hospital-finding-event")
            assert event.locator("tbody tr").count()==min(25,len(group))
            with page.expect_download() as dl:event.get_by_role("button",name="Export exact survey-key records").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:event_rows=list(csv.DictReader(file))
            assert len(event_rows)==len(group)
            assert [[r[k] for k in qcorfields] for r in event_rows]==[[csv_value(v) for v in x] for x in group]
            capture("hospital-finding-detail")
            event.scroll_into_view_if_needed();capture("hospital-finding-event")
            page.get_by_role("link",name="Back to matching QCOR records",exact=True).click();ready("hospital-regulatory")
            if width in (390,1440):
                page.get_by_role("link",name="Group by reported survey key",exact=True).click();ready("hospital-regulatory")
                assert "qcor_view=survey" in page.url and "kind=tag" in page.url
                region=page.get_by_role("region",name="Reported QCOR survey-key groups",exact=True)
                expect(region).to_be_visible()
                with page.expect_download() as dl:page.get_by_role("button",name="Export matching QCOR survey-key groups (CSV)",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:by_key=list(csv.DictReader(f))
                assert by_key and len({(r["reported_survey_event_id"],r["reported_survey_date"]) for r in by_key})==len(by_key)
                assert all(r["reported_ccn"]==qc and r["reported_state"]==qs and int(r["matching_tag_rows"])>0 and int(r["matching_memo_rows"])==0 for r in by_key)
                expected_keys={}
                for x in expected:
                    if x[7]=="tag":
                        key=(x[1],x[2]);count,least=expected_keys.get(key,(0,x[0]))
                        expected_keys[key]=(count+1,min(least,x[0]))
                assert {(r["reported_survey_event_id"],r["reported_survey_date"]):(int(r["matching_tag_rows"]),int(r["representative_matching_source_ordinal"])) for r in by_key}==expected_keys
                group_link=region.get_by_role("link").first
                assert group_link.evaluate("""link => {
                    const frame=link.closest('.table-scroll');
                    if(!frame||link.closest('td')?.cellIndex!==0||frame.scrollLeft!==0)return false;
                    const a=link.getBoundingClientRect(),f=frame.getBoundingClientRect();
                    return a.left>=f.left&&a.right<=f.right+1;
                }"""), "primary survey-key link is visible before horizontal scrolling"
                capture("hospital-qcor-reported-survey-keys")
                group_link.click();ready("hospital-finding")
                expect(page.locator("#hospital-finding-event")).to_contain_text("Exact reported CCN, state, event ID and survey date")
                page.get_by_role("link",name="Back to matching survey keys",exact=True).click();ready("hospital-regulatory")
                assert "qcor_view=survey" in page.url and "kind=tag" in page.url
                # Browser Back and reload must preserve a filter applied after the grouped page opened.
                before_search=page.url
                qcor_query=page.locator('input[name=qcor_q]')
                qcor_query.fill(selected[2])
                page.get_by_role("button",name="Apply hospital filters",exact=True).click()
                filtered_url=page.url
                assert filtered_url!=before_search and "q="+selected[2] in filtered_url, filtered_url
                narrowed=page.get_by_role("region",name="Reported QCOR survey-key groups",exact=True)
                search_keys={(x[1],x[2]) for x in expected if x[7]=="tag" and any(v is not None and selected[2] in str(v).lower() for v in x)}
                assert narrowed.locator("tbody tr").count()==min(25,len(search_keys))
                narrowed.get_by_role("link").first.click();ready("hospital-finding")
                page.go_back();ready("hospital-regulatory")
                assert page.url==filtered_url
                expect(qcor_query).to_have_value(selected[2])
                page.reload();ready("hospital-regulatory")
                assert page.url==filtered_url
                expect(qcor_query).to_have_value(selected[2])
                qcor_query.fill("")
                page.get_by_role("button",name="Apply hospital filters",exact=True).click()
                assert "q=" not in page.url and "kind=tag" in page.url
                page.get_by_role("link",name="Show individual QCOR source rows",exact=True).click();ready("hospital-regulatory")

            assert page.locator('select[name=qcor_kind]').input_value()=="tag"
            assert page.locator("#hospital-qcor-results tbody tr").first.locator("td").first.inner_text()==selected_ordinal
            for qstate,qccn,qbucket,qrecord in (unmatched_qcor,ambiguous_qcor):
                ordinal=qrecord["rows"][0][0]
                page.goto(BASE+"#hospital-finding?"+urlencode({"state":qstate,"ccn":qccn,"ordinal":ordinal}));ready("hospital-finding")
                assert page.get_by_role("link",name="directory candidate",exact=False).count()==0
                assert page.locator("#hospital-finding-record").get_by_text("unresolved" if qrecord["directory_sources"] else "source-native record only",exact=False).count()==1
            page.goto(BASE+"#hospital-finding?"+urlencode({"state":qs,"ccn":qc,"ordinal":99999999}));ready("error")
            assert page.get_by_text("No unique finding at this source ordinal and provider key",exact=True).count()==1
            hospital_qcor_checks.append({"width":width,"source_rows":len(expected),"csv_parity":True,"unmatched_and_ambiguous":True,"corrupt_shard_rejected":True,"finding_detail_and_survey_key_export":True})
            if water_guidance_cases:
                water_guidance_checks.append(verify_hospital_water_guidance(page,width,BASE,water_guidance_cases,qcorfields,OUT))
                if b'out.id="hospital-earlier-water-history"' in (ROOT/"product/product.js").read_bytes():
                    water_guidance_checks[-1]["earlier_water_history"]=verify_hospital_earlier_water(page,width,BASE,qcorroot,qcormanifest,qcorfields,OUT)
            if b'hospital-earlier-tag-history' in (ROOT/"product/product.js").read_bytes():
                hospital_qcor_checks[-1]["earlier_matching_tag"]=verify_hospital_earlier_tag(page,width,BASE,qcorroot,qcormanifest,qcorfields,OUT)
            if WOODHULL_CARD_PRESENT:
                woodhull_procurement_checks.append(verify_woodhull_procurement(page,width,BASE,OUT))
            # Native EMTALA uses the separately retained exact source pack, not a
            # count added to the already-overlapping hospital findings.
            es,ec,esh,er=emfixtures["pagination"];ef=er["directory_sources"][0];expected_em=er["rows"]
            page.goto(BASE+"#facility?"+urlencode({"source":ef,"state":es,"ccn":ec}));ready("facility")
            emsec=page.locator("#emtala-qcor-history[data-ready=true]");ed=emsec.locator("#emtala-qcor-results")
            assert ed.locator("tbody tr").count()==25
            assert ed.locator("tbody tr").first.locator("td").first.inner_text()==str(expected_em[0][0])
            assert emsec.get_by_text("Exact hospital finding-key overlap rows",exact=True).count()==1
            assert emsec.get_by_text("Do not add these observations to hospital findings",exact=False).count()==1
            with page.expect_download() as dl:ed.get_by_role("button",name="Export matching EMTALA records").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
            assert len(exported)==len(expected_em)
            for row,original in zip(exported,expected_em):
                assert row["source_key"]=="cms-qcor-emtala" and row["reported_ccn"]==ec and row["reported_state"]==es and row["hospital_exact_finding_key_overlap"]=="yes"
                assert [row[k] for k in emmanifest["source"]["fields"]]==[csv_value(v) for v in original]
            ed.scroll_into_view_if_needed();capture("emtala-dossier")
            em_event,em_date=expected_em[0][1:3]
            em_group=sorted((r for r in expected_em if r[1:3]==[em_event,em_date]),key=lambda r:r[0])
            em_exact={"ccn":ec,"state":es,"event":em_event,"date":em_date,"edition":emmanifest["source"]["source_sha256"]}
            em_exact_hash="#emtala-regulatory?"+urlencode(em_exact)
            em_link=ed.locator("tbody tr").first.get_by_role("link",name=em_event,exact=True)
            assert em_link.get_attribute("href")==em_exact_hash
            em_link.click();ready("emtala-regulatory")
            em_event_panel=page.locator("#emtala-qcor-history[data-ready=exact-event]")
            expect(em_event_panel.locator("#emtala-exact-event-findings tbody tr")).to_have_count(len(em_group))
            assert em_event_panel.get_by_text("Do not count them twice",exact=False).count()==1
            with page.expect_download() as dl:
                em_event_panel.get_by_role("button",name="Export exact EMTALA event (CSV)",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:
                em_out=list(csv.DictReader(file))
            assert len(em_out)==len(em_group)
            assert all(r["reported_ccn"]==ec and r["reported_state"]==es and r["source_sha256"]==em_exact["edition"] and r["hospital_exact_finding_key_overlap"]=="yes" for r in em_out)
            assert [[r[k] for k in emmanifest["source"]["fields"]] for r in em_out]==[[csv_value(v) for v in row] for row in em_group]
            compact_finding_list=em_event_panel.get_by_role("list",name="Exact retained EMTALA finding rows")
            exact_table=em_event_panel.locator("#emtala-exact-event-findings")
            compact=width<=800
            assert compact_finding_list.is_visible() is compact
            assert exact_table.is_visible() is (not compact)
            if compact:
                cards=compact_finding_list.get_by_role("listitem").all()
                assert len(cards)==len(em_group)
                for card,source_row in zip(cards,em_group):
                    expected=["Not reported" if v is None or v=="" else str(v) for v in source_row]
                    assert card.get_by_role("heading",name="Tag "+expected[4],exact=True).is_visible()
                    assert card.get_by_text(expected[5],exact=True).first.is_visible()
                    assert card.locator("dd").all_text_contents()==[expected[j] for j in (0,3,6,7,8)]
                    assert card.evaluate("node => node.scrollWidth <= node.clientWidth + 1")
                cards[0].scroll_into_view_if_needed()
                capture("emtala-exact-readable-finding")
            em_event_panel.scroll_into_view_if_needed();capture("emtala-exact-event")
            page.reload();ready("emtala-regulatory");em_event_panel.wait_for()
            if width in (390,1440):
                page.goto(BASE+"#emtala-regulatory?"+urlencode({**em_exact,"date":"1900-01-01"}));ready("emtala-regulatory")
                expect(page.locator("#emtala-qcor-history[data-ready=missing-event]")).to_be_visible()
                assert page.get_by_role("button",name="Export exact EMTALA event (CSV)",exact=True).count()==0
                page.goto(BASE+"#emtala-regulatory?"+urlencode({**em_exact,"edition":"0"*64}));ready("error")
                assert page.get_by_text("Invalid or stale exact EMTALA event link",exact=False).count()==1
                page.goto(BASE+em_exact_hash+"&event="+em_event);ready("error")
                assert page.get_by_text("Invalid exact EMTALA event link",exact=False).count()==1
                reused={**em_exact,"ccn":"050492","state":"CA","event":"5BRF11","date":"2021-11-17"}
                page.goto(BASE+"#emtala-regulatory?"+urlencode(reused));ready("emtala-regulatory")
                expect(page.locator("#emtala-exact-event-findings tbody tr")).to_have_count(2)
                page.goto(BASE+"#emtala-regulatory?"+urlencode({**reused,"date":"2018-07-26"}));ready("emtala-regulatory")
                expect(page.locator("#emtala-qcor-history[data-ready=missing-event]")).to_be_visible()
                page.goto(BASE+"#emtala-regulatory?"+urlencode({**reused,"ccn":"280032","state":"NE","date":"2018-07-26"}));ready("emtala-regulatory")
                expect(page.locator("#emtala-exact-event-findings tbody tr")).to_have_count(4)
                page.goto(BASE+"#facility?"+urlencode({"source":ef,"state":es,"ccn":ec}));ready("facility")
            else:
                page.go_back();ready("facility")
            timeline=page.locator("#hospital-observation-timeline[data-ready=true]")
            timeline_results=timeline.locator("#hospital-timeline-results")
            timeline.locator('select[name=timeline_source]').select_option("emtala-qcor")
            timeline.get_by_role("button",name="Apply timeline filters").click()
            em_timeline=timeline_export()
            assert sorted(int(x["source_ordinal"]) for x in em_timeline)==sorted(x[0] for x in expected_em)
            assert all(x["source_key"]=="emtala-qcor" and x["overlap_scope"]=="Exact structured finding key also in hospital QCOR" for x in em_timeline)
            # Timeline routes directly to the exact source group rather than a broad lookup.
            top_em=em_timeline[0]
            timeline_context=page.url
            exact_from_timeline=dict(ccn=ec,state=es,event=top_em["source_reference"],date=top_em["qualified_date"],edition=em_exact["edition"])
            event_path="#emtala-regulatory?"+urlencode(exact_from_timeline)
            target=timeline_results.locator("tbody tr").first.get_by_role("link",name="EMTALA QCOR",exact=True)
            assert target.get_attribute("href")==event_path
            target.click();ready("emtala-regulatory")
            expect(page.locator("#emtala-qcor-history[data-ready=exact-event]")).to_be_visible()
            page.go_back();ready("facility")
            assert page.url==timeline_context
            expect(page.locator("#hospital-observation-timeline select[name=timeline_source]")).to_have_value("emtala-qcor")
            ed.get_by_role("button",name="Next",exact=True).click()
            assert ed.locator("tbody tr").first.locator("td").first.inner_text()==str(expected_em[25][0])
            emsec.locator('input[name=emtala_q]').fill("no-such-emtala-fixture-482")
            emsec.get_by_role("button",name="Apply EMTALA filters").click()
            assert ed.get_by_role("button",name="Export matching EMTALA records").is_disabled()
            emsec.get_by_role("link",name="Search EMTALA source records").click();ready("emtala-regulatory")
            assert page.locator("#emtala-qcor-results tbody tr").count()==25
            page.go_back();ready("facility")
            for mode in ("unmatched","ambiguous"):
                st,cc,sh,rec=emfixtures[mode]
                page.goto(BASE+"#emtala-regulatory?"+urlencode({"state":st,"ccn":cc}));ready("emtala-regulatory")
                emsec=page.locator("#emtala-qcor-history[data-ready=true]")
                assert emsec.locator("#emtala-qcor-results tbody tr").count()==min(25,len(rec["rows"]))
                assert emsec.get_by_text("No exact directory candidate; source-native record only" if mode=="unmatched" else "Multiple exact CCN and state directory candidates; unresolved",exact=True).count()==1
                emsec.scroll_into_view_if_needed();capture("emtala-"+mode)
                if mode=="ambiguous":
                    page.goto(BASE+"#facility?"+urlencode({"source":rec["directory_sources"][0],"state":st,"ccn":cc}));ready("facility")
                    assert page.locator("#emtala-qcor-history #emtala-qcor-results").count()==0
                    assert page.locator("#emtala-qcor-history").get_by_text("EMTALA directory association is ambiguous or unresolved",exact=False).count()==1
            st,cc,sh,rec=emfixtures["missing"]
            page.goto(BASE+"#emtala-regulatory?"+urlencode({"state":st,"ccn":cc}));ready("emtala-regulatory")
            emsec=page.locator("#emtala-qcor-history[data-ready=true]")
            emsec.locator('select[name=emtala_type]').select_option("missing")
            emsec.get_by_role("button",name="Apply EMTALA filters").click()
            missing=[row for row in rec["rows"] if row[3]==""]
            ed=emsec.locator("#emtala-qcor-results")
            assert ed.locator("tbody tr").count()==min(25,len(missing))
            assert ed.locator("tbody tr").first.locator("td").nth(3).inner_text()=="Not reported"
            with page.expect_download() as dl:ed.get_by_role("button",name="Export matching EMTALA records").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
            assert len(exported)==len(missing) and all(row["survey_type"]=="" for row in exported)
            for row,original in zip(exported,missing):
                assert [row[k] for k in emmanifest["source"]["fields"]]==[csv_value(v) for v in original]
            ed.scroll_into_view_if_needed();capture("emtala-missing")
            pattern="**/web/cms-qcor-emtala/shards/"+sh+".json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("emtala-regulatory")
            assert page.locator("#emtala-qcor-history[data-ready=error]").count()==1
            assert page.locator("#emtala-qcor-results").count()==0
            page.unroute(pattern)
            page.goto(BASE+"#emtala-regulatory?"+urlencode({"state":st,"ccn":"ZZZZZZ"}));ready("emtala-regulatory")
            assert page.locator("#emtala-qcor-history").get_by_text("No matching EMTALA observations",exact=False).count()==1
            emtala_checks.append({"width":width,"csv_parity":True,"overlap_key_checked":True,"pagination":True,"missing_filter_and_csv":True,"unmatched_and_ambiguous":True,"corrupt_shard_rejected":True,"empty_state":True,"back_navigation":True,"narrow_finding_cards":width<=800})
            # HPT source-native state/case research, candidate-only dossier and
            # raw date/whitespace parity, from the exact qualified source rows.
            st,single=hptfixtures["single"];family,state,ccn=single[13][0]
            expected_hpt=[r for r in hptstates[st] if r[13]==[[family,state,ccn]]]
            page.goto(BASE+"#facility?"+urlencode({"source":family,"state":state,"ccn":ccn}));ready("facility")
            hsec=page.locator("#hpt-enforcement-history[data-ready=true]");hd=hsec.locator("#hpt-enforcement-results")
            assert hd.locator("tbody tr").count()==min(25,len(expected_hpt))
            assert hd.locator("tbody tr").first.locator("td").first.inner_text()==str(expected_hpt[0][0])
            with page.expect_download() as dl:hd.get_by_role("button",name="Export matching enforcement actions").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
            assert len(exported)==len(expected_hpt)
            for row,original in zip(exported,expected_hpt):
                assert row["source_id"]=="FS-169" and row["source_sha256"]==hptmanifest["source"]["source_sha256"]
                assert [row[k] for k in hptmanifest["source"]["fields"][:-1]]==[csv_value(v) for v in original[:-1]]
                assert json.loads(row["directory_candidates"])==original[-1]
            hd.scroll_into_view_if_needed();capture("hpt-dossier")
            timeline=page.locator("#hospital-observation-timeline[data-ready=true]")
            timeline_results=timeline.locator("#hospital-timeline-results")
            timeline.locator('select[name=timeline_source]').select_option("hpt-enforcement")
            timeline.get_by_role("button",name="Apply timeline filters").click()
            expected_by_ordinal={x[0]:x for x in expected_hpt}
            hpt_timeline=timeline_export()
            assert {int(x["source_ordinal"]) for x in hpt_timeline}==set(expected_by_ordinal)
            for x in hpt_timeline:
                original=expected_by_ordinal[int(x["source_ordinal"])]
                assert x["raw_date"]==csv_value(original[8]) and x["qualified_date"]==csv_value(original[10])
            timeline.locator('select[name=timeline_dates]').select_option("unknown")
            timeline.get_by_role("button",name="Apply timeline filters").click()
            unknown=[x for x in expected_hpt if x[10] is None]
            if unknown:
                assert sorted(int(x["source_ordinal"]) for x in timeline_export())==sorted(x[0] for x in unknown)
            else:
                assert timeline_results.get_by_role("button",name="Export matching timeline observations").is_disabled()
            hsec.get_by_role("link",name="Search all jurisdiction enforcement actions").click();ready("hpt-enforcement")
            hsec=page.locator("#hpt-enforcement-history[data-ready=true]");hd=hsec.locator("#hpt-enforcement-results")
            assert hd.locator("tbody tr").count()==25
            hd.get_by_role("button",name="Next",exact=True).click()
            assert hd.locator("tbody tr").first.locator("td").first.inner_text()==str(hptstates[st][25][0])
            hsec.locator('input[name=hpt_q]').fill("no-such-hpt-fixture-482")
            hsec.get_by_role("button",name="Apply enforcement filters").click()
            assert hd.get_by_role("button",name="Export matching enforcement actions").is_disabled()
            for mode in ("multiple","none","date","whitespace"):
                st,rec=hptfixtures[mode];case=rec[2]
                rows=[r for r in hptstates[st] if r[2]==case]
                page.goto(BASE+"#hpt-enforcement?"+urlencode({"state":st,"case":case}))
                # Wait for the requested form values using Playwright's locator
                # assertions. Do not inject wait_for_function/eval: ordinary
                # production's existing CSP explicitly rejects that mechanism.
                lookup=page.locator("main form.filterbar").first
                try:
                    expect(lookup.locator('select[name=state]')).to_have_value(st,timeout=30000)
                    expect(lookup.locator('input[name=case]')).to_have_value(case,timeout=30000)
                    ready("hpt-enforcement")
                    hsec=page.locator("#hpt-enforcement-history[data-ready=true]")
                    hsec.wait_for(timeout=30000)
                    hd=hsec.locator("#hpt-enforcement-results")
                except Exception:
                    capture("hpt-"+mode+"-route-settlement-failure")
                    print("HPT_LOCATOR_SETTLEMENT_FAILURE "+json.dumps({"width":width,"mode":mode,"state":st,"case":case,"url":page.url}),flush=True)
                    raise
                actual_count=hd.locator("tbody tr").count()
                expected_count=min(25,len(rows))
                print("HPT_LOCATOR_SETTLED "+json.dumps({"width":width,"mode":mode,"state":st,"case":case,"expected_rows":expected_count,"actual_rows":actual_count}),flush=True)
                if actual_count!=expected_count:capture("hpt-"+mode+"-row-mismatch")
                assert actual_count==expected_count,(width,mode,st,case,expected_count,actual_count)
                if mode=="date":
                    hsec.locator('select[name=hpt_date]').select_option("ambiguous")
                    hsec.get_by_role("button",name="Apply enforcement filters").click()
                    rows=[r for r in rows if r[11]=="ambiguous"]
                    assert hd.get_by_text("Not normalized",exact=True).count()==min(25,len(rows))
                with page.expect_download() as dl:hd.get_by_role("button",name="Export matching enforcement actions").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
                assert len(exported)==len(rows)
                for row,original in zip(exported,rows):
                    assert [row[k] for k in hptmanifest["source"]["fields"][:-1]]==[csv_value(v) for v in original[:-1]]
                    assert json.loads(row["directory_candidates"])==original[-1]
                hd.scroll_into_view_if_needed();capture("hpt-"+mode)
                if mode=="multiple":
                    family,state,ccn=rec[13][0]
                    page.goto(BASE+"#facility?"+urlencode({"source":family,"state":state,"ccn":ccn}));ready("facility")
                    hsec=page.locator("#hpt-enforcement-history[data-ready=true]")
                    assert hsec.get_by_text("Unresolved multi-candidate rows excluded from dossier",exact=True).count()==1
                    expected=[r for r in hptstates[st] if r[13]==[[family,state,ccn]]]
                    assert hsec.locator("#hpt-enforcement-results tbody tr").count()==min(25,len(expected))
            st,rec=hptfixtures["date"]
            page.goto(BASE+"#hpt-enforcement?"+urlencode({"state":st,"case":rec[2]}));ready("hpt-enforcement")
            pattern="**/web/cms-hpt-enforcement/shards/"+st+".json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("hpt-enforcement")
            assert page.locator("#hpt-enforcement-history[data-ready=error]").count()==1
            assert page.locator("#hpt-enforcement-results").count()==0
            page.unroute(pattern)
            hpt_checks.append({"width":width,"csv_parity":True,"single_candidate_dossier":True,"multi_excluded":True,"source_native_cases":True,"date_ambiguity":True,"raw_name_whitespace":True,"pagination":True,"corrupt_shard_rejected":True})
            # A provider only gets the exact notice when both admitted editions agree on its directory key.
            provider_url=BASE+"#facility?source=hospital&state=AL&ccn=010138"
            page.goto(provider_url);ready("facility")
            provider_cmp=page.locator("#hospital-dossier-cmp-links[data-ready=true]")
            expect(provider_cmp.locator("tbody tr")).to_have_count(1,timeout=20000)
            provider_notice=provider_cmp.get_by_role("link",name="Open CMP notice reference 22.1",exact=True)
            expect(provider_notice).to_have_attribute("href","#cmp-notice?"+urlencode({"row":22,"ref":1,"edition":json.loads(cmp_raw)["source_sha256"]}))
            expect(provider_cmp.get_by_role("link",name="Action row 5767",exact=True)).to_have_attribute("href",cmp_exact[5767])
            with page.expect_download() as dl:
                provider_cmp.get_by_role("button",name="Export linked provider CMP references (CSV)",exact=True).click()
            assert dl.value.suggested_filename=="facilitysignal-provider-cmp-AL-010138.csv"
            with open(dl.value.path(),newline="",encoding="utf-8") as file:
                provider_cmp_rows=list(csv.DictReader(file))
            assert len(provider_cmp_rows)==1 and provider_cmp_rows[0]["source_ordinal"]=="22" and provider_cmp_rows[0]["reference_ordinal"]=="1"
            assert json.loads(provider_cmp_rows[0]["indirect_directory_candidate"])==["hospital","AL","010138"]
            provider_notice.press("Enter");ready("cmp-notice")
            expect(page.locator("#cmp-exact-reference").get_by_role("heading",name="Hill Hospital of Sumter County",exact=True)).to_be_visible()
            page.go_back(wait_until="domcontentloaded")
            expect(provider_notice).to_be_visible()
            provider_cmp.scroll_into_view_if_needed()
            capture("hpt-dossier-linked-cmp")
            if width==390:
                assert provider_notice.evaluate("""a=>{
                    const box=a.closest('.table-scroll'),b=box.getBoundingClientRect(),x=a.getBoundingClientRect()
                    return box.scrollLeft===0 && x.left>=b.left && x.right<=b.right
                }""")
                provider_pattern="**/web/cms-cmp-notice-index/shards/notices.json?*"
                page.route(provider_pattern,lambda route:route.fulfill(status=200,body="{}"))
                page.reload(wait_until="domcontentloaded");ready("facility")
                provider_unavailable=page.locator("#hospital-dossier-cmp-links[data-ready=unavailable]")
                expect(provider_unavailable.get_by_text("The notice index could not be verified.",exact=False)).to_be_visible()
                expect(provider_unavailable.get_by_role("link")).to_have_count(0)
                expect(provider_unavailable.get_by_role("button")).to_have_count(0)
                expect(page.locator("#hpt-enforcement-results tbody tr")).to_have_count(4)
                page.unroute(provider_pattern)
            # A case connects each retained CMP Notice action to only its exact verified counterpart.
            page.goto(BASE+"#hpt-enforcement?state=AL&case=1388");ready("hpt-enforcement")
            case_cmp=page.locator("#hpt-case-cmp-evidence[data-ready=true]")
            case_cmp.wait_for(timeout=20000)
            expect(page.locator("#hpt-enforcement-results tbody tr")).to_have_count(4)
            expect(case_cmp.locator("tbody tr")).to_have_count(1)
            expect(case_cmp.get_by_role("link",name="Action row 5767",exact=True)).to_have_attribute("href",cmp_exact[5767])
            case_notice=case_cmp.get_by_role("link",name="Open CMP notice reference 22.1",exact=True)
            expect(case_notice).to_have_attribute("href","#cmp-notice?"+urlencode({"row":22,"ref":1,"edition":json.loads(cmp_raw)["source_sha256"]}))
            with page.expect_download() as dl:
                case_cmp.get_by_role("button",name="Export linked CMS notice references (CSV)",exact=True).click()
            assert dl.value.suggested_filename=="facilitysignal-hpt-case-AL-1388-linked-cmp.csv"
            with open(dl.value.path(),newline="",encoding="utf-8") as file:case_cmp_rows=list(csv.DictReader(file))
            assert len(case_cmp_rows)==1 and case_cmp_rows[0]["source_ordinal"]=="22" and case_cmp_rows[0]["reference_ordinal"]=="1"
            case_cmp.scroll_into_view_if_needed()
            if width==390:
                assert case_notice.evaluate("""a=>{
                    const box=a.closest('.table-scroll'), b=box.getBoundingClientRect(), x=a.getBoundingClientRect()
                    return box.scrollLeft===0 && x.left>=b.left && x.right<=b.right
                }""")
            capture("hpt-case-linked-cmp")
            case_notice.press("Enter");ready("cmp-notice")
            expect(page.locator("#cmp-exact-reference").get_by_role("heading",name="Hill Hospital of Sumter County",exact=True)).to_be_visible()
            page.go_back(wait_until="domcontentloaded")
            expect(case_notice).to_be_visible()
            # Applying list filters does not change the immutable action URL or exact-case evidence.
            hsec=page.locator("#hpt-enforcement-history[data-ready=true]")
            actions=hsec.locator("#hpt-enforcement-results")
            selected_type=hsec.locator('select[name=hpt_action]')
            selected_date=hsec.locator('select[name=hpt_date]')
            selected_q=hsec.locator('input[name=hpt_q]')
            selected_type.select_option("CMP Notice")
            selected_date.select_option("mdy_only")
            selected_q.fill("Hill Hospital")
            hsec.get_by_role("button",name="Apply enforcement filters").press("Enter")
            case_filter="#hpt-enforcement?"+urlencode({"state":"AL","case":1388,"action":"CMP Notice","q":"Hill Hospital","date":"mdy_only"})
            assert page.url.endswith(case_filter)
            expect(actions.locator("tbody tr")).to_have_count(1)
            act=actions.get_by_role("link",name="Open CMS action row 5767",exact=True)
            expect(act).to_have_attribute("href",cmp_exact[5767])
            act.press("Enter")
            expect(actions.get_by_text("CMS action row 5767 · CMP Notice",exact=True)).to_be_visible()
            page.go_back(wait_until="domcontentloaded")
            expect(selected_type).to_have_value("CMP Notice")
            expect(selected_date).to_have_value("mdy_only")
            expect(selected_q).to_have_value("Hill Hospital")
            expect(actions.locator("tbody tr")).to_have_count(1)
            expect(case_notice).to_be_visible()
            page.go_forward(wait_until="domcontentloaded")
            expect(actions.get_by_text("CMS action row 5767 · CMP Notice",exact=True)).to_be_visible()
            page.go_back(wait_until="domcontentloaded")
            page.reload(wait_until="domcontentloaded")
            expect(selected_q).to_have_value("Hill Hospital")
            expect(actions.locator("tbody tr")).to_have_count(1)
            with page.expect_download() as dl:
                actions.get_by_role("button",name="Export matching enforcement actions").press("Enter")
            assert dl.value.suggested_filename=="facilitysignal-hpt-AL.csv"
            with open(dl.value.path(),newline="",encoding="utf-8") as file:filtered_actions=list(csv.DictReader(file))
            assert [x["source_ordinal"] for x in filtered_actions]==["5767"]
            hpt_checks[-1]["filtered_action_history"]=True
            case_notice.scroll_into_view_if_needed();capture("hpt-case-filtered-return")
            missing_state,missing_case=next((st,row[2]) for st,rows in hptstates.items() for row in rows
                if row[9]=="CMP Notice" and all(x[0] not in cmp_exact for x in rows if x[2]==row[2] and x[9]=="CMP Notice"))
            page.goto(BASE+"#hpt-enforcement?"+urlencode({"state":missing_state,"case":missing_case}));ready("hpt-enforcement")
            unlinked=page.locator("#hpt-case-cmp-evidence[data-ready=true]")
            expect(unlinked.get_by_text("No verified exact reference",exact=True).first).to_be_visible()
            expect(unlinked.get_by_role("link",name="Open CMP notice reference",exact=False)).to_have_count(0)
            expect(unlinked.get_by_role("button",name="Export linked CMS notice references (CSV)",exact=True)).to_have_count(0)
            page.goto(BASE+"#hpt-enforcement?state=AL&case=1388");ready("hpt-enforcement")
            corruption="**/web/cms-cmp-notice-index/shards/notices.json?*"
            page.route(corruption,lambda route:route.fulfill(status=200,body="{}"))
            page.reload(wait_until="domcontentloaded");ready("hpt-enforcement")
            unavailable_case=page.locator("#hpt-case-cmp-evidence[data-ready=unavailable]")
            expect(unavailable_case.get_by_text("The retained notice index could not be verified.",exact=False)).to_be_visible()
            expect(page.locator("#hpt-enforcement-results tbody tr")).to_have_count(4)
            expect(unavailable_case.get_by_role("button")).to_have_count(0)
            page.unroute(corruption)
            # Separate historical CMP index, exact source references and candidate-only dossier.
            page.goto(BASE+"#cmp-notice");ready("cmp-notice")
            cmp=page.locator("#cmp-notice-history[data-ready=true]")
            cd=cmp.locator("#cmp-notice-results")
            assert cd.locator("tbody tr").count()==29
            assert cd.get_by_text("Document reference unresolved",exact=True).count()==2
            assert cd.get_by_text("No exact action candidate",exact=True).count()==12
            with page.expect_download() as dl:cd.get_by_role("button",name="Export matching notice references",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
            assert len(exported)==29
            cmp_broad_export=exported
            assert case_cmp_rows==[row for row in cmp_broad_export if row["source_ordinal"]=="22" and row["reference_ordinal"]=="1"]
            for row,(raw,j,ref) in zip(exported,cmp_refs):
                assert row["source_id"]=="FS-169" and int(row["source_ordinal"])==raw[0] and int(row["reference_ordinal"])==j
                assert row["reported_hospital_label"]==raw[1] and row["effective_date"]==raw[2] and int(row["under_review_marker"])==raw[3]
                assert row["action_date"]==ref[0] and row["reference_state"]==ref[1] and json.loads(row["hpt_action_candidate_ordinals"])==ref[2] and json.loads(row["indirect_directory_candidate"])==ref[3]
            cd.scroll_into_view_if_needed();capture("cmp-notice-lookup")
            action_links=cd.locator("td:nth-child(8) a")
            expect(action_links).to_have_count(17)
            assert dict(zip(action_links.all_text_contents(),action_links.evaluate_all("(xs)=>xs.map(a=>a.getAttribute('href'))")))=={"Action row "+str(o):href for o,href in cmp_exact.items()}
            notice_action=cd.get_by_role("link",name="Action row 5753",exact=True)
            if width==390:
                notice_action.scroll_into_view_if_needed()
                expect(notice_action).to_be_in_viewport(ratio=0.7)
                assert notice_action.evaluate("a=>a.closest('.table-scroll').scrollLeft")>0
                capture("cmp-notice-exact-mobile-link")
            notice_action.press("Enter");ready("hpt-enforcement")
            hpt_exact_result=page.locator("#hpt-enforcement-results")
            exact_result_rows=hpt_exact_result.locator("tbody tr")
            expect(exact_result_rows).to_have_count(1)
            expect(exact_result_rows.locator("td").nth(0)).to_have_text("5753")
            expect(exact_result_rows.locator("td").nth(8)).to_have_text("2023-04-19")
            expect(hpt_exact_result.get_by_text("CMS action row 5753 · CMP Notice",exact=True)).to_be_visible()
            expect(hpt_exact_result.get_by_text("Qualified action date: 2023-04-19",exact=True)).to_be_visible()
            page.evaluate("history.back()")
            expect(notice_action).to_have_attribute("href",cmp_exact[5753])
            page.evaluate("history.forward()")
            expect(exact_result_rows.locator("td").nth(0)).to_have_text("5753")
            page.evaluate("history.back()")
            expect(notice_action).to_be_visible()
            notice_action.click();ready("hpt-enforcement")
            reciprocal=page.locator("#hpt-cmp-exact-reference")
            related=reciprocal.get_by_role("link",name="Open CMP notice reference 4.1",exact=True)
            expected_ref="#cmp-notice?"+urlencode({"row":4,"ref":1,"edition":json.loads(cmp_raw)["source_sha256"]})
            expect(related).to_have_attribute("href",expected_ref)
            reciprocal.scroll_into_view_if_needed();capture("cmp-hpt-roundtrip")
            related.click();ready("cmp-notice")
            notice_exact=page.locator("#cmp-exact-reference")
            expect(notice_exact.get_by_role("heading",name="Kell West Regional Hospital",exact=True)).to_be_visible()
            direct_action=notice_exact.get_by_role("link",name="Open historical CMS action row 5753",exact=True)
            expect(direct_action).to_have_attribute("href",cmp_exact[5753])
            direct_action.click();ready("hpt-enforcement")
            expect(exact_result_rows.locator("td").nth(0)).to_have_text("5753")
            page.go_back(wait_until="domcontentloaded");ready("cmp-notice")
            expect(direct_action).to_have_attribute("href",cmp_exact[5753])
            page.goto(BASE+"#cmp-notice");ready("cmp-notice")
            cmp.locator('select[name=cmp_link]').select_option("none")
            cmp.get_by_role("button",name="Apply notice filters").click()
            assert cd.locator("tbody tr").count()==12
            cmp.locator('input[name=cmp_q]').fill("no-such-fixture-829")
            cmp.get_by_role("button",name="Apply notice filters").click()
            assert cd.locator("tbody tr").count()==0 and cd.get_by_role("button",name="Export matching notice references").is_disabled()
            family,state,ccn=cmp_candidate
            page.goto(BASE+"#facility?"+urlencode({"source":family,"state":state,"ccn":ccn,"return":"#cmp-notice"}));ready("facility")
            cmp=page.locator("#cmp-notice-history[data-ready=true]")
            assert cmp.locator("tbody tr").count()==1
            cmp.scroll_into_view_if_needed();capture("cmp-notice-dossier")
            cmp.locator("#cmp-notice-results .table-scroll").scroll_into_view_if_needed();capture("cmp-notice-dossier-result")
            assert cmp.get_by_role("link",name="Search all historical notice references",exact=True).count()==1
            # Keep the qualified notice-list scope across exact navigation, browser history, reload and CSV.
            page.goto(BASE+"#cmp-notice");ready("cmp-notice")
            cmp=page.locator("#cmp-notice-history[data-ready=true]")
            cd=cmp.locator("#cmp-notice-results")
            cmp.locator('input[name=cmp_q]').fill("Hill Hospital")
            cmp.locator('select[name=cmp_year]').select_option("2025")
            cmp.locator('select[name=cmp_link]').select_option("single")
            cmp.get_by_role("button",name="Apply notice filters").click()
            scope={"q":"Hill Hospital","year":"2025","association":"single"}
            scoped="#cmp-notice?"+urlencode(scope)
            assert page.url.endswith(scoped)
            expect(cd.locator("tbody tr")).to_have_count(1)
            hill=cd.get_by_role("link",name="Open exact reference 22.1",exact=True)
            scoped_ref="#cmp-notice?"+urlencode({"row":22,"ref":1,"edition":json.loads(cmp_raw)["source_sha256"],**scope})
            expect(hill).to_have_attribute("href",scoped_ref)
            hill.press("Enter")
            exact_screen=page.locator("#cmp-exact-reference")
            expect(exact_screen.get_by_role("heading",name="Hill Hospital of Sumter County",exact=True)).to_be_visible()
            page.go_back(wait_until="domcontentloaded")
            expect(cd.locator("tbody tr")).to_have_count(1)
            expect(cmp.locator('input[name=cmp_q]')).to_have_value("Hill Hospital")
            page.go_forward(wait_until="domcontentloaded")
            expect(exact_screen).to_be_visible()
            page.reload(wait_until="domcontentloaded")
            hop=exact_screen.get_by_role("link",name="Open historical CMS action row 5767",exact=True)
            unscoped_hpt_href=cmp_exact[5767]
            scoped_hpt=unscoped_hpt_href+"&"+urlencode({"notice":scoped_ref})
            expect(hop).to_have_attribute("href",scoped_hpt)
            hop.press("Enter")
            ready("hpt-enforcement")
            reciprocal=page.locator("#hpt-cmp-exact-reference")
            scoped_back=reciprocal.get_by_role("link",name="Return to CMP notice reference 22.1",exact=True)
            expect(scoped_back).to_have_attribute("href",scoped_ref)
            page.reload(wait_until="domcontentloaded")
            expect(scoped_back).to_have_attribute("href",scoped_ref)
            scoped_back.scroll_into_view_if_needed();capture("cmp-hpt-scoped-return")
            # Malformed or cross-reference context cannot replace the real association.
            bad_note=scoped_ref.replace("row=22", "row=4")
            for rejected in [bad_note,scoped_ref+"&q=duplicate","https://example.invalid/"]:
                page.goto(BASE+unscoped_hpt_href+"&"+urlencode({"notice":rejected}))
                ready("hpt-enforcement")
                expect(scoped_back).to_have_count(0)
                ordinary=reciprocal.get_by_role("link",name="Open CMP notice reference 22.1",exact=True)
                expect(ordinary).to_have_attribute("href",scoped_ref.split("&q=",1)[0])
            page.goto(BASE+scoped_hpt);ready("hpt-enforcement")
            scoped_back.click();ready("cmp-notice")
            expect(exact_screen).to_be_visible()
            return_to_scope=page.get_by_role("link",name="Return to filtered historical CMP references",exact=True)
            expect(return_to_scope).to_have_attribute("href",scoped)
            return_to_scope.click()
            expect(cmp.locator('select[name=cmp_year]')).to_have_value("2025")
            expect(cmp.locator('select[name=cmp_link]')).to_have_value("single")
            with page.expect_download() as dl:
                cd.get_by_role("button",name="Export matching notice references",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file: scoped_rows=list(csv.DictReader(file))
            assert scoped_rows==[row for row in cmp_broad_export if row["source_ordinal"]=="22" and row["reference_ordinal"]=="1"]
            cd.scroll_into_view_if_needed();capture("cmp-notice-filtered-return")
            page.goto(BASE+scoped_ref+"&q=duplicate");ready("cmp-notice")
            expect(page.get_by_role("heading",name="Exact CMP reference unavailable",exact=True)).to_be_visible()
            page.goto(BASE+"#facility?"+urlencode({"source":family,"state":state,"ccn":ccn,"return":"#cmp-notice"}));ready("facility")
            cmp=page.locator("#cmp-notice-history[data-ready=true]")
            # Exact reference links retain the source edition and the two independent action dates.
            cmp.get_by_role("link",name="Open exact reference 22.1",exact=True).click()
            ready("cmp-notice")
            exact_cmp=page.locator("#cmp-exact-reference")
            exact_cmp.wait_for(timeout=20000)
            assert exact_cmp.get_by_role("link",name="Open indirect directory candidate",exact=True).count()==1
            page.go_back(wait_until="domcontentloaded");ready("facility")
            page.locator("#cmp-notice-history[data-ready=true]").wait_for(timeout=20000)
            page.goto(BASE+"#cmp-notice");ready("cmp-notice")
            cmp=page.locator("#cmp-notice-history[data-ready=true]");cmp.wait_for(timeout=20000)
            ref_pin=json.loads(cmp_raw)["source_sha256"]
            ref2="#cmp-notice?"+urlencode({"row":28,"ref":2,"edition":ref_pin})
            ref1="#cmp-notice?"+urlencode({"row":28,"ref":1,"edition":ref_pin})
            ref_link=cmp.get_by_role("link",name="Open exact reference 28.2",exact=True)
            assert ref_link.get_attribute("href")==ref2
            ref_link.click()
            exact_cmp.wait_for(timeout=20000)
            assert exact_cmp.get_by_text("2026-06-03",exact=True).count()==1
            assert exact_cmp.get_by_text("No exact action candidate",exact=True).count()==1
            expect(exact_cmp.get_by_role("link",name="Open historical CMS action row",exact=False)).to_have_count(0)
            assert exact_cmp.get_by_role("link",name="Open indirect directory candidate",exact=True).count()==0
            with page.expect_download() as dl:
                exact_cmp.get_by_role("button",name="Export this exact notice reference",exact=True).click()
            assert dl.value.suggested_filename=="facilitysignal-cmp-notice-28-2.csv"
            with open(dl.value.path(),newline="",encoding="utf-8") as file: one=list(csv.DictReader(file))
            assert one==[row for row in cmp_broad_export if row["source_ordinal"]=="28" and row["reference_ordinal"]=="2"]
            exact_cmp.scroll_into_view_if_needed();capture("cmp-notice-exact-reference-28-2")
            exact_cmp.get_by_role("link",name="Other reference: 2026-02-04",exact=True).click()
            exact_cmp.get_by_text("2026-02-04",exact=True).wait_for(timeout=20000)
            assert page.url.endswith(ref1)
            page.go_back(wait_until="domcontentloaded");page.reload(wait_until="domcontentloaded");ready("cmp-notice")
            exact_cmp.get_by_text("2026-06-03",exact=True).wait_for(timeout=20000)
            wrong=[ref2.replace(ref_pin,"0"*64),ref2.replace("row=28","row=9"),ref2+"&ref=1"]
            for invalid in wrong:
                page.goto(BASE+invalid);ready("cmp-notice")
                refused=page.locator("#cmp-notice-history[data-ready=error]")
                refused.get_by_role("heading",name="Exact CMP reference unavailable",exact=True).wait_for(timeout=20000)
                assert page.locator("#cmp-exact-reference,#cmp-notice-results").count()==0
                assert refused.get_by_role("button",name="Export this exact notice reference",exact=True).count()==0
            page.goto(BASE+"#cmp-notice");ready("cmp-notice")
            pattern="**/web/cms-cmp-notice-index/shards/notices.json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("cmp-notice")
            assert page.locator("#cmp-notice-history[data-ready=error]").count()==1
            assert page.locator("#cmp-notice-results").count()==0
            page.unroute(pattern)
            cmp_checks.append({"width":width,"source_index_rows":28,"action_references":29,"filtered_return_parity":True,"linked_case_parity":True,"dossier_notice_parity":True,"dossier_notice_unavailable_390":width==390,"csv_parity":True,"candidate_dossier":True,"unmatched_filter":True,"empty_filter":True,"corrupt_shard_rejected":True,"exact_reference":True,"separate_sibling":True,"back_reload":True,"exact_refused":True})
            # A source pointer from the actual dated hospital brief selects just its historical row.
            brief_hash="#hospital-brief?"+urlencode({"source":"hospital","state":"AL","ccn":"014014"})
            page.goto(BASE+brief_hash);ready("hospital-brief")
            hpt_brief_pointer=page.get_by_role("row",name="Most recent qualified historical action date",exact=False).get_by_role("link")
            expect(hpt_brief_pointer).to_have_attribute("href",hpt_brief_exact)
            hpt_brief_pointer.press("Enter");ready("hpt-enforcement")
            expect(exact_result_rows).to_have_count(1)
            expect(exact_result_rows.locator("td").nth(0)).to_have_text("9158")
            expect(exact_result_rows.locator("td").nth(8)).to_have_text("2026-06-23")
            with page.expect_download() as dl:hpt_exact_result.get_by_role("button",name="Export matching enforcement actions").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as fh:exact_csv=list(csv.DictReader(fh))
            assert len(exact_csv)==1 and exact_csv[0]["source_id"]=="FS-169" and exact_csv[0]["source_sha256"]==hpt_exact_edition
            assert [exact_csv[0][k] for k in hptmanifest["source"]["fields"][:-1]]==[csv_value(v) for v in hpt_brief_action[:-1]]
            assert json.loads(exact_csv[0]["directory_candidates"])==hpt_brief_action[-1]
            hpt_exact_result.scroll_into_view_if_needed()
            expect(hpt_exact_result.get_by_text("CMS action row 9158 · Closure Notice",exact=True)).to_be_in_viewport(ratio=0.95)
            expect(hpt_exact_result.get_by_text("Qualified action date: 2026-06-23",exact=True)).to_be_in_viewport(ratio=0.95)
            capture("hpt-exact-action")
            page.reload();ready("hpt-enforcement")
            expect(exact_result_rows.locator("td").nth(0)).to_have_text("9158")
            page.get_by_role("link",name="View all actions for this investigation").click()
            expect(exact_result_rows).to_have_count(3)
            assert exact_result_rows.locator("td:first-child").all_text_contents()==[str(r[0]) for r in hpt_brief_case]
            assert hpt_exact_result.get_by_text("Qualified action date: 2026-06-23",exact=True).count()==0
            undated_action=next(r for r in hpt_brief_case if r[0]==2806)
            assert undated_action[7:12]==["Warning Notice","2/4/2026","Warning Notice",None,"ambiguous"]
            page.goto(BASE+exact_hpt("AL",undated_action));ready("hpt-enforcement")
            expect(exact_result_rows).to_have_count(1)
            expect(hpt_exact_result.get_by_text("CMS action row 2806 · Warning Notice",exact=True)).to_be_visible()
            expect(hpt_exact_result.get_by_text("No qualified action date. Reported: 2/4/2026",exact=True)).to_be_visible()
            expect(exact_result_rows.locator("td").nth(8)).to_have_text("Not normalized")
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":"AL","ccn":"014014","timeline_source":"hpt-enforcement"}));ready("facility")
            expect(page.locator("#hospital-timeline-results a[href='"+hpt_brief_exact+"']")).to_be_visible()
            wrong_links=(hpt_brief_exact.replace("case=6938","case=6937"),hpt_brief_exact.replace(hpt_exact_edition,"0"*64),hpt_brief_exact+"&ordinal=9158")
            for href in wrong_links:
                page.goto(BASE+href)
                expect(page.get_by_text("No broader lookup was substituted.",exact=False)).to_be_visible()
                assert exact_result_rows.count()==0
                assert page.get_by_role("button",name="Export matching enforcement actions").count()==0
            hpt_exact_checks.append({"width":width,"notice_exact_links":17,"notice_original_no_match":12,"notice_history_roundtrip":True,
                                     "brief_exact_row":9158,"exact_csv_rows":1,"unchanged_broad_case_count":3,
                                     "timeline_exact_link":True,"wrong_link_no_broad_fallback":len(wrong_links)})
            # Ten source-specific QCOR namespaces; no fabricated state or tag detail.
            for sid,(ecc,esh,erec) in extfixtures.items():
                esrc=extmanifest["sources"][sid]
                page.goto(BASE+"#additional-regulatory?"+urlencode({"sid":sid,"ccn":ecc}));ready("additional-regulatory")
                esec=page.locator("#extension-qcor-history[data-ready=true]")
                ed=esec.locator("#extension-qcor-results")
                assert ed.locator("tbody tr").count()==min(25,len(erec["rows"]))
                assert ed.locator("tbody tr").first.locator("td").first.inner_text()==str(erec["rows"][0][0])
                with page.expect_download() as dl:ed.get_by_role("button",name="Export matching additional QCOR records").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
                assert len(exported)==len(erec["rows"])
                for row,original in zip(exported,erec["rows"]):
                    assert row["source_id"]==sid and row["source_ccn"]==ecc and row["source_state"]==""
                    assert [row[k] for k in esrc["fields"]]==[csv_value(v) for v in original]
                ed.scroll_into_view_if_needed();capture("extension-qcor-"+sid)
                if sid=="FS-023":
                    assert page.get_by_role("link",name="Research structured CAH surveys",exact=True).count()==1
                elif erec["directory_candidates"]:
                    family,st=erec["directory_candidates"][0]
                    page.goto(BASE+"#facility?"+urlencode({"source":family,"state":st,"ccn":ecc}));ready("facility")
                    esec=page.locator("#extension-qcor-history[data-ready=true]")
                    assert esec.get_by_text("One same-family CCN-only candidate; original source state unavailable",exact=True).count()==1
                    assert esec.locator("#extension-qcor-results tbody tr").count()==min(25,len(erec["rows"]))
                extension_qcor_checks.append({"width":width,"source_id":sid,"rows":len(erec["rows"]),"csv_parity":True,"source_state_not_inferred":True})
            # Exact group navigation cannot substitute the same event/date at another CCN.
            icevent,icdate="HWLQ11","2025-07-30"
            for iccn,expected_size in (("10G087",3),("45H307",1)):
                bucket="FS-031-"+str(sum(iccn.encode("ascii"))%32).zfill(2)
                ib=(ROOT/"web/cms-qcor-extension/shards"/(bucket+".json")).read_bytes()
                assert hashlib.sha256(ib).hexdigest()==extmanifest["shards"][bucket]["sha256"]
                original=[r for r in json.loads(ib)["records"][iccn]["rows"] if r[1:3]==[icevent,icdate]]
                assert len(original)==expected_size
                q={"sid":"FS-031","ccn":iccn}
                icbase=BASE+"#additional-regulatory?"+urlencode(q)
                page.goto(icbase);ready("additional-regulatory")
                psec=page.locator("#extension-qcor-history[data-ready=true]")
                psec.locator('input[name=ext_q]').fill(icevent)
                psec.get_by_role("button",name="Apply QCOR filters").click()
                psec.get_by_role("link",name="Open reported ICF-IID event "+icevent+" for "+icdate,exact=True).first.press("Enter")
                ready("additional-regulatory")
                exact=page.locator("#extension-qcor-history[data-ready=true]")
                expect(exact.get_by_role("heading",name="Exact historical ICF-IID survey group")).to_be_visible()
                assert exact.locator("tbody tr").count()==expected_size
                group_table=exact.locator(".icf-exact-rows .table-scroll")
                # Read DOM before the role assertion, to distinguish a missing wrapper, hidden header, and a broken accessible name.
                sizing=exact.evaluate("""sec=>{
                  const box=sec.querySelector('.icf-exact-rows .table-scroll');
                  return {script:[...document.scripts].map(s=>s.getAttribute('src')).find(s=>s?.startsWith("product.js")),
                    width:document.documentElement.clientWidth, box:box&&[box.clientWidth,box.scrollWidth],
                    headers:box?[...box.querySelectorAll('thead th')].map(th=>[th.textContent,th.scope,getComputedStyle(th).display]):[]};
                }""")
                print("ICF_EXACT_TABLE_LAYOUT "+json.dumps({"requested_width":width,"source_id":iccn,**sizing}),flush=True)
                if width in (390,1440) and iccn=="10G087":
                    page.screenshot(path=str(OUT/f"{width}-icf-exact-survey-layout-diagnostic.png"),full_page=True)
                assert sizing["script"]=="product.js?v="+HASHES["product.js"][:16],sizing
                assert sizing["box"] and len(sizing["headers"])==4 and all(h[1]=="col" for h in sizing["headers"]),sizing
                visible=[h[0] for h in sizing["headers"] if h[2]!="none"]
                expected_headers=["Source row","Retained row kind"] if width<=550 else ["Source row","Survey event ID","Survey date","Retained row kind"]
                assert visible==expected_headers,sizing
                accessible=group_table.get_by_role("table",name="Retained survey rows",exact=True)
                for header in expected_headers:
                    expect(accessible.get_by_role("columnheader",name=header,exact=True)).to_be_visible()
                if width<=550:
                    assert sizing["box"][1] <= sizing["box"][0]+1,sizing
                    expect(exact.locator(".facts").get_by_text(icdate,exact=True)).to_be_visible()
                    expect(exact.locator(".facts").get_by_text(icevent,exact=True)).to_be_visible()
                assert "/product/#additional-regulatory?" in page.url
                with page.expect_download() as dl:
                    exact.get_by_role("button",name="Export this exact ICF-IID survey group",exact=True).click()
                assert dl.value.suggested_filename==f"facilitysignal-FS-031-{iccn}-{icdate}-row-{original[0][0]}-survey.csv"
                with open(dl.value.path(),newline="",encoding="utf-8") as file:icexport=list(csv.DictReader(file))
                assert [list(r) for r in icexport]==[["source_id","source_sha256","source_capture","source_ccn","source_state","directory_association",*extmanifest["sources"]["FS-031"]["fields"]]]*expected_size
                assert all([r["source_id"],r["source_sha256"],r["source_ccn"],r["source_state"]]==["FS-031",extmanifest["sources"]["FS-031"]["source_sha256"],iccn,""] for r in icexport)
                assert [[r[f] for f in extmanifest["sources"]["FS-031"]["fields"]] for r in icexport]==[list(map(str,r)) for r in original]
                if iccn=="10G087":
                    page.reload();ready("additional-regulatory")
                    assert page.locator("#extension-qcor-history tbody tr").count()==3
                    if width in (390,1440):
                        exact.scroll_into_view_if_needed();capture("icf-reduced-exact-group")
                    exact.get_by_role("link",name="Back to retained ICF-IID source records",exact=True).click()
                    ready("additional-regulatory")
                    expect(page.locator("#extension-qcor-results")).to_be_visible()
                    page.go_back();ready("additional-regulatory")
                    expect(page.get_by_role("heading",name="Exact historical ICF-IID survey group")).to_be_visible()
            valid={"sid":"FS-031","ccn":"10G087","event":icevent,"date":icdate,"edition":extmanifest["sources"]["FS-031"]["source_sha256"]}
            url=BASE+"#additional-regulatory?"+urlencode(valid)
            # An original ordinal within the exact provider/event/date/edition is shareable on its own.
            page.goto(url);ready("additional-regulatory")
            group=page.locator("#extension-qcor-history[data-ready=true]")
            if width in (390,1440):
                with page.expect_download() as link_download:
                    group.get_by_role("button",name="Export ICF-IID group with source links",exact=True).click()
                with open(link_download.value.path(),newline="",encoding="utf-8") as file:
                    linked_export=list(csv.DictReader(file))
                public_product="https://jeremyhennessy.github.io/FacilitySignal/product/"
                assert link_download.value.suggested_filename=="facilitysignal-FS-031-10G087-2025-07-30-row-61928-linked-survey.csv"
                assert [int(r["source_ordinal"]) for r in linked_export]==[61928,61929,61930]
                assert [r["row_kind"] for r in linked_export]==["memo","nonmemo_tag","nonmemo_tag"]
                assert all(r["source_state"]=="" and r["exact_group_url"]==public_product+"#additional-regulatory?"+urlencode(valid) for r in linked_export)
                for exported_row in linked_export:
                    row=exported_row["source_ordinal"]
                    actual=group.get_by_role("link",name=f"Open ICF-IID source observation {row}",exact=True).get_attribute("href")
                    assert exported_row["exact_observation_url"]==public_product+actual
                # Round-trip the exported exact row in the QA runtime without leaving this environment.
                exported_href=urlsplit(linked_export[-1]["exact_observation_url"]).fragment
                page.goto(BASE+"#"+exported_href);ready("additional-regulatory")
                expect(page.locator("#extension-qcor-history tbody tr")).to_have_count(1)
                expect(page.locator("#extension-qcor-history tbody tr")).to_contain_text("61930")
                page.go_back();ready("additional-regulatory")
                expect(group.get_by_role("heading",name="Exact historical ICF-IID survey group")).to_be_visible()
                group.scroll_into_view_if_needed();capture("icf-reduced-linked-export")
            first=group.get_by_role("link",name="Open ICF-IID source observation 61928",exact=True)
            expect(first).to_have_attribute("href","#additional-regulatory?"+urlencode({**valid,"observation":"61928"}))
            first.press("Enter");ready("additional-regulatory")
            obs=page.locator("#extension-qcor-history[data-ready=true]")
            expect(obs.get_by_role("heading",name="Exact historical ICF-IID observation",exact=True)).to_be_visible()
            expect(obs.get_by_role("table",name="Retained survey rows",exact=True).locator("tbody tr")).to_have_count(1)
            expect(obs.locator("tbody tr")).to_contain_text("Memo (not a deficiency citation)")
            with page.expect_download() as row_download:
                obs.get_by_role("button",name="Export this exact ICF-IID observation",exact=True).click()
            assert row_download.value.suggested_filename=="facilitysignal-FS-031-10G087-2025-07-30-row-61928-observation.csv"
            with open(row_download.value.path(),newline="",encoding="utf-8") as file:
                exact_csv=list(csv.DictReader(file))
            assert len(exact_csv)==1 and [exact_csv[0][f] for f in
                ["source_id","source_sha256","source_capture","source_ccn","source_state","directory_association",*extmanifest["sources"]["FS-031"]["fields"]]]==[
                "FS-031",valid["edition"],extmanifest["sources"]["FS-031"]["source_capture"],"10G087","",
                "No applicable directory family; source-native only","61928",icevent,icdate,"memo"]
            page.go_back();ready("additional-regulatory")
            expect(group.get_by_role("heading",name="Exact historical ICF-IID survey group",exact=True)).to_be_visible()
            page.go_forward();ready("additional-regulatory")
            expect(obs.locator("tbody tr")).to_have_count(1)
            if width in (390,1440):
                page.goto(BASE+"?utm_source=chatgpt#additional-regulatory?"+urlencode({**valid,"observation":"61928"}));ready("additional-regulatory")
                page.reload();ready("additional-regulatory")
                expect(obs.get_by_role("heading",name="Exact historical ICF-IID observation",exact=True)).to_be_visible()
                box=obs.locator(".icf-exact-rows .table-scroll")
                if width==390: assert box.evaluate("(el)=>el.scrollWidth<=el.clientWidth+1")
                obs.scroll_into_view_if_needed();capture("icf-reduced-exact-observation")
                obs.get_by_role("link",name="Back to this exact survey group",exact=True).click();ready("additional-regulatory")
                expect(group.locator("tbody tr")).to_have_count(3)
            invalid_ordinal_cases=[
              ({**valid,"ccn":"45H307","observation":"61928"},"No other record was substituted."),
              ({**valid,"observation":"2"},"No other record was substituted."),
              ({**valid,"observation":"061928"},"No substitute record was opened."),
              ({**valid,"observation":"61928","edition":"0"*64},"No substitute record was opened."),
              ({**valid,"observation":"61928","state":"NY"},"No substitute record was opened."),
            ]
            for bad,notice in invalid_ordinal_cases:
                page.goto(BASE+"#additional-regulatory?"+urlencode(bad));ready("additional-regulatory")
                expect(page.get_by_text(notice,exact=False)).to_be_visible()
                assert page.get_by_role("button",name="Export this exact ICF-IID observation",exact=True).count()==0
            page.goto(url+"&observation=61928&observation=61929");ready("additional-regulatory")
            expect(page.get_by_text("No substitute record was opened.",exact=False)).to_be_visible()
            assert page.locator("#extension-qcor-results").count()==0
            page.goto(url+"&event="+icevent);ready("additional-regulatory")
            expect(page.get_by_text("No substitute record was opened.",exact=False)).to_be_visible()
            assert not page.get_by_role("button",name="Export this exact ICF-IID survey group").count()
            page.goto(BASE+"#additional-regulatory?"+urlencode({**valid,"date":"2025-07-29"}));ready("additional-regulatory")
            expect(page.get_by_text("No other record was substituted.",exact=False)).to_be_visible()
            assert not page.get_by_role("button",name="Export this exact ICF-IID survey group").count()
            # Exact contiguous source ordinals disambiguate two event downloads at the same CCN/date.
            if width in (390,1440):
                for same_event,first_row,count in (("ILEK11",44,2),("ILEK21",46,5)):
                    loc={**valid,"ccn":"01G011","event":same_event,"date":"2023-07-13"}
                    page.goto(BASE+"#additional-regulatory?"+urlencode(loc));ready("additional-regulatory")
                    other=page.locator("#extension-qcor-history[data-ready=true]")
                    expect(other.get_by_role("heading",name="Exact historical ICF-IID survey group")).to_be_visible()
                    with page.expect_download() as event_download:
                        other.get_by_role("button",name="Export this exact ICF-IID survey group").click()
                    assert event_download.value.suggested_filename==f"facilitysignal-FS-031-01G011-2023-07-13-row-{first_row}-survey.csv"
                    with open(event_download.value.path(),newline="",encoding="utf-8") as file:
                        event_rows=list(csv.DictReader(file))
                    assert [(x["source_ordinal"],x["survey_event_id"]) for x in event_rows]==[(str(r),same_event) for r in range(first_row,first_row+count)]
            next(x for x in reversed(extension_qcor_checks) if x["width"]==width and x["source_id"]=="FS-031").update(exact_group_checked=True,exact_group_visible_columns=2 if width<=550 else 4,exact_group_mobile_no_scroll=width<=550)
            ecc,esh,erec=extfixtures["FS-032"]
            page.goto(BASE+"#additional-regulatory?"+urlencode({"sid":"FS-032","ccn":ecc}));ready("additional-regulatory")
            pattern="**/web/cms-qcor-extension/shards/"+esh+".json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("additional-regulatory")
            assert page.locator("#extension-qcor-history[data-ready=error]").count()==1
            assert page.locator("#extension-qcor-history tbody tr").count()==0
            page.unroute(pattern)
            # Exact historical ASC source evidence, not cross-program identity or a broad-date lookup.
            page.goto(BASE+ase_broad);ready("additional-regulatory")
            directory_rows=page.locator("#extension-qcor-results tbody tr")
            assert directory_rows.count()==16
            shown=page.locator("#extension-qcor-results").get_by_role("link",name=asc_event_name,exact=True)
            expect(shown).to_have_count(5)
            expect(shown.first).to_have_attribute("href",ase_exact)
            shown.first.press("Enter");ready("additional-regulatory")
            ase_panel=page.locator("#asc-survey-event[data-ready=true]")
            ase_table=ase_panel.locator("#asc-survey-event-rows")
            expect(ase_table.locator("tbody tr")).to_have_count(5)
            assert ase_table.locator("td:first-child").all_text_contents()==[str(r[0]) for r in ase_expected]
            assert ase_table.locator("td:nth-child(2)").all_text_contents()==[asc_event_name]*5
            assert ase_table.locator("td:nth-child(3)").all_text_contents()==[asc_event_date]*5
            assert ase_panel.get_by_text("No applicable directory family; source-native only",exact=True).count()==1
            assert ase_panel.locator("a[href^='#facility']").count()==0
            with page.expect_download() as dl:
                ase_panel.get_by_role("button",name="Export this exact ASC survey event",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as fh:ase_export=list(csv.DictReader(fh))
            assert len(ase_export)==5
            for export,original in zip(ase_export,ase_expected):
                assert export["source_ccn"]==asc_event_ccn and not export["source_state"] and export["source_sha256"]==asc_event_edition
                assert [export[k] for k in extmanifest["sources"]["FS-025"]["fields"]]==[csv_value(v) for v in original]
            ase_table.scroll_into_view_if_needed();capture("extension-asc-exact-survey-event")
            page.reload();ready("additional-regulatory")
            expect(ase_table.locator("tbody tr")).to_have_count(5)
            page.evaluate("history.back()")
            expect(directory_rows).to_have_count(16)
            page.evaluate("history.forward()")
            expect(ase_table.locator("tbody tr")).to_have_count(5)
            ase_panel.get_by_role("link",name="Return to ASC source records",exact=True).click()
            expect(directory_rows).to_have_count(16)
            page.locator("#extension-qcor-results").get_by_role("link",name=asc_event_other,exact=True).first.click()
            expect(ase_table.locator("tbody tr")).to_have_count(7)
            assert ase_table.locator("td:first-child").all_text_contents()==[str(r[0]) for r in ase_other]
            for bad in (ase_exact.replace(asc_event_edition,"0"*64),ase_exact.replace(asc_event_date,"2026-02-12"),
                        ase_exact+"&asc_event="+asc_event_name,ase_exact.replace(asc_event_ccn,"01C9999999")):
                page.goto(BASE+bad);ready("additional-regulatory")
                expect(page.locator("#asc-survey-event[data-ready=invalid]")).to_be_visible()
                assert page.locator("#asc-survey-event-rows").count()==0
                assert page.get_by_role("button",name="Export this exact ASC survey event",exact=True).count()==0
            asc_event_checks.append({"width":width,"exact_rows":5,"same_date_sibling_rows":7,"broad_rows":16,"exact_csv":True,"invalid_ref_controls":4,"source_only":True,"history_and_reload":True})
            # Reconcile native certification records and all seven dossier categories.
            for registry,(key,shard,rec) in certfixtures.items():
                page.goto(BASE+"#certification-registry?"+urlencode({"registry":registry,"key":key}));ready("certification-registry")
                sec=page.locator("#certification-history[data-ready=true]")
                detail=sec.locator("#certification-results")
                assert detail.locator(".table-scroll").first.locator("tbody tr").count()==13
                assert detail.locator(".table-scroll").first.locator("tbody tr").first.locator("td").nth(1).inner_text()==str(rec["record"][0])
                with page.expect_download() as dl:detail.get_by_role("button",name="Export exact registry record",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
                assert len(exported)==1
                row=exported[0]
                assert row["registry"]==registry and row["source_identifier"]==key
                assert row["source_period"]=="2026-07-01/2026-09-30"
                assert [row[f] for f in certmanifest["sources"][registry]["fields"]]==[csv_value(v) for v in rec["record"]]
                if registry=="clia":assert detail.get_by_text("CLIA source identifier only; not joined to the facility directory",exact=True).count()==1
                if registry=="iqies":
                    assert rec["record"][-1]=="ambiguous" and rec["record"][-2] is None
                    assert detail.get_by_text("ambiguous",exact=True).count()==1
                detail.scroll_into_view_if_needed();capture("certification-"+registry)
                certification_checks.append({"width":width,"registry":registry,"csv_parity":True})
            for family,(registry,key,st,shard,rec) in certdirs.items():
                page.goto(BASE+"#facility?"+urlencode({"source":family,"state":st,"ccn":key}));ready("facility")
                sec=page.locator("#certification-history[data-ready=true]")
                assert sec.get_by_text("One exact same-state and provider-type directory candidate; not a confirmed property",exact=True).count()==1
                assert sec.locator("#certification-results .table-scroll").first.locator("tbody tr").count()==13
                with page.expect_download() as dl:sec.get_by_role("button",name="Export candidate associations",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
                assert len(exported)==1
                assert [exported[0][f] for f in certmanifest["pair_fields"]]==[csv_value(v) for v in rec["directory_candidates"][0]]
                sec.scroll_into_view_if_needed();capture("certification-dossier-"+family)
                certification_checks.append({"width":width,"directory_source":family,"association_csv_parity":True})
            key,shard,rec=certfixtures["iqies"]
            page.goto(BASE+"#certification-registry?"+urlencode({"registry":"iqies","key":key}));ready("certification-registry")
            pattern="**/web/cms-certification/shards/"+shard+".json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("certification-registry")
            assert page.locator("#certification-history[data-ready=error]").count()==1
            assert page.locator("#certification-results").count()==0
            page.unroute(pattern)

            page.goto(BASE+"#public-notices");ready("public-notices")
            pn=page.locator("#public-notice-history[data-ready=true]")
            pd=pn.locator("#public-notice-results")
            assert pd.get_by_text("382 matching historical notice observations.",exact=True).count()==1
            assert pd.locator("tbody tr").count()==25
            with page.expect_download() as dl:pd.get_by_role("button",name="Export matching legal notices",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
            assert len(exported)==382
            for row,raw in zip(exported,pnrows):
                assert row["source_id"]=="FS-181" and row["source_sha256"]==pnmanifest["source"]["source_sha256"]
                assert [row[f] for f in pnmanifest["source"]["fields"][:7]]==[csv_value(v) for v in raw[:7]]
                assert json.loads(row["registry_candidate"])==raw[7] and json.loads(row["directory_candidate"])==raw[8]
            pd.locator(".table-scroll").scroll_into_view_if_needed();capture("public-notice-lookup")
            pd.get_by_role("button",name="Next",exact=True).click()
            assert pd.locator("tbody tr").first.locator("td").first.inner_text()==str(pnrows[25][0])
            pn.locator('select[name=pn_link]').select_option("clia_registry_candidate")
            pn.get_by_role("button",name="Apply legal notice filters").click()
            assert pd.get_by_text("145 matching historical notice observations.",exact=True).count()==1
            assert pd.get_by_text("No qualified directory candidate",exact=True).count()==25
            pn.locator('input[name=pn_q]').fill("no-such-notice-829")
            pn.get_by_role("button",name="Apply legal notice filters").click()
            assert pd.locator("tbody tr").count()==0 and pd.get_by_role("button",name="Export matching legal notices",exact=True).is_disabled()
            family,state,ccn=pncandidate
            page.goto(BASE+"#facility?"+urlencode({"source":family,"state":state,"ccn":ccn,"return":"#public-notices"}));ready("facility")
            pn=page.locator("#public-notice-history[data-ready=true]")
            expected=[x for x in pnrows if x[8]==pncandidate]
            assert pn.locator("#public-notice-results tbody tr").count()==min(25,len(expected))
            pn.locator("#public-notice-results .table-scroll").scroll_into_view_if_needed();capture("public-notice-dossier-result")
            assert pn.get_by_role("link",name="Search all historical legal notices",exact=True).count()==1
            retained=expected[0]
            exact_notice="#public-notices?row="+str(retained[0])
            pn.get_by_role("link",name="Open CMS notice row "+str(retained[0]),exact=True).press("Enter");ready("public-notices")
            assert page.url.endswith(exact_notice)
            pn=page.locator("#public-notice-history[data-ready=true]")
            pd=pn.locator("#public-notice-results")
            assert pd.locator("tbody tr").count()==1
            assert pd.locator("tbody tr td").nth(0).inner_text()==str(retained[0])
            assert pd.locator("tbody tr td").nth(1).inner_text()==retained[1]
            assert pn.get_by_role("link",name="View all historical legal notices",exact=True).count()==1
            with page.expect_download() as dl:pd.get_by_role("button",name="Export matching legal notices",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:one=list(csv.DictReader(file))
            assert len(one)==1 and one[0]["source_ordinal"]==str(retained[0])
            assert json.loads(one[0]["directory_candidate"])==retained[8]
            pd.locator("tbody tr td").nth(7).get_by_role("link").click();ready("facility")
            page.get_by_role("link",name="Back to research",exact=True).click();ready("public-notices")
            assert page.url.endswith(exact_notice)
            capture("exact-cms-public-notice-row")
            page.go_back();ready("facility")
            for malformed in ("0","0382","383",str(retained[0])+"&row=1",str(retained[0])+"&state=ZZ"):
                page.goto(BASE+"#public-notices?row="+malformed);ready("public-notices")
                assert page.locator("#public-notice-history[data-ready=invalid]").count()==1
                assert page.locator("#public-notice-results").count()==0
            unlinked=next(x for x in pnrows if x[8] is None)
            page.goto(BASE+"#public-notices?row="+str(unlinked[0]));ready("public-notices")
            assert page.locator("#public-notice-results").get_by_text("No qualified directory candidate",exact=True).count()==1
            page.goto(BASE+"#public-notices");ready("public-notices")
            pattern="**/web/cms-public-certification-notices/shards/notices.json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("public-notices")
            assert page.locator("#public-notice-history[data-ready=error]").count()==1
            assert page.locator("#public-notice-results").count()==0
            page.unroute(pattern)
            clia_notice_bridge=None
            if width in (390,1440):
                nc=pnmanifest["source"]["source_sha256"]
                notice=lambda row,st,ed=nc: "#public-notices?"+urlencode({"row":row,"state":st,"edition":ed})
                cpath=notice(181,"AK")
                page.goto(BASE+"#public-notices");page.reload();ready("public-notices")
                pn=page.locator("#public-notice-history[data-ready=true]")
                pn.locator('input[name=pn_q]').fill("181")
                pn.get_by_role("button",name="Apply legal notice filters").click()
                a=pn.get_by_role("link",name="Open CMS notice row 181",exact=True)
                assert a.get_attribute("href")==cpath
                a.press("Enter");ready("public-notices")
                assert page.url==BASE+cpath
                assert page.locator("#public-notice-results tbody tr").count()==1
                review=page.locator("#clia-notice-surveys[data-ready=true]")
                asource=json.loads((ROOT/"web/cms-qcor-clia/manifest.json").read_text())
                raw=json.loads((ROOT/"web/cms-qcor-clia/shards/AK.json").read_text())["rows"]
                expected={}
                for x in raw:
                    if x[1]=="02D1087950" and x[6]=="AK" and x[8:10]==["clia_registry_candidate",12189]:
                        expected[x[2],x[3]]=expected.get((x[2],x[3]),0)+1
                assert len(expected)==7 and expected["ZP0S11","2026-10-02"]==2
                assert review.locator("tbody tr").count()==len(expected)
                assert review.get_by_text("a particular survey",exact=False).count()==1
                review.locator(".table-scroll").scroll_into_view_if_needed();capture("clia-notice-bridge")
                with page.expect_download() as dl:review.get_by_role("button",name="Export historical laboratory survey groups",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:rows=list(csv.DictReader(file))
                assert len(rows)==len(expected)
                assert {(x["survey_event"],x["reported_survey_date"]):int(x["retained_group_observations"]) for x in rows}==expected
                for x in rows:
                    assert (x["notice_source_id"],x["notice_source_sha256"],x["notice_source_ordinal"],x["registry_source_ordinal"],x["reported_state"],x["clia_identifier"],x["survey_source_key"])==("FS-181",nc,"181","12189","AK","02D1087950","cms-qcor-clia-2567")
                    assert x["registry_source_sha256"]==asource["source"]["registry_source_sha256"] and x["survey_source_sha256"]==asource["source"]["source_sha256"]
                event=review.get_by_role("link",name="Open ZP0S11 · 2026-10-02",exact=True)
                assert event.get_attribute("href")==next(x["evidence_path"] for x in rows if x["survey_event"]=="ZP0S11")
                event.press("Enter");ready("clia-regulatory")
                assert page.locator("#clia-results tbody tr").count()==2
                page.go_back();ready("public-notices")
                assert page.url==BASE+cpath and review.locator("tbody tr").count()==7
                page.reload();ready("public-notices");assert review.locator("tbody tr").count()==7
                reg=review.get_by_role("link",name="Open exact historical laboratory registry record",exact=True)
                exact_registry={"registry":"clia","key":"02D1087950","edition":asource["source"]["registry_source_sha256"],"ordinal":"12189","state":"AK"}
                reg_path="#certification-registry?"+urlencode(exact_registry)
                assert reg.get_attribute("href")==reg_path
                reg.press("Enter");ready("certification-registry")
                registry=page.locator("#certification-history[data-ready=true]")
                registry.wait_for()
                assert page.url==BASE+reg_path and registry.count()==1
                assert registry.get_by_role("link",name="Return to exact reported CLIA survey group",exact=True).count()==0
                page.reload();ready("certification-registry");registry.wait_for()
                page.go_back();ready("public-notices");assert page.url==BASE+cpath
                for altered in (dict(exact_registry,ordinal="12190"),dict(exact_registry,state="LA"),dict(exact_registry,edition="0"*64)):
                    bad_url=BASE+"#certification-registry?"+urlencode(altered)
                    page.goto(bad_url);page.reload();ready("certification-registry")
                    page.locator("#certification-history[data-ready=invalid]").wait_for()
                    assert page.url==bad_url
                page.goto(BASE+notice(132,"AZ"));ready("public-notices")
                assert page.locator("#public-notice-results tbody tr").count()==1
                assert page.locator("#clia-notice-surveys[data-ready=not_found]").count()==1
                page.locator("#clia-notice-surveys").scroll_into_view_if_needed();capture("clia-notice-no-match")
                for loc in (notice(181,"LA"),notice(181,"AK","0"*64),cpath+"&row=181"):
                    page.goto(BASE+loc);ready("public-notices")
                    assert page.locator("#public-notice-history[data-ready=invalid]").count()==1
                    assert page.locator("#clia-notice-surveys").count()==0
                pat="**/web/cms-qcor-clia/shards/AK.json?*"
                page.route(pat,lambda route:route.fulfill(status=200,body="{}"))
                page.goto(BASE+cpath);page.reload();ready("public-notices")
                assert page.locator("#public-notice-results tbody tr").count()==1
                assert page.locator("#clia-notice-surveys[data-ready=error]").count()==1
                page.unroute(pat)
                clia_notice_bridge={"notice":181,"registry_ordinal":12189,"groups":7,"group_rows":2,"no_match_notice":132,
                    "exact_group_csv":True,"history_and_reload":True,"preserves_original_notice_when_source_unavailable":True,
                    "wrong_scope_refused":True,"standalone_registry_pin":True}
            clia_registry_chronology=None
            if width in (390,1440):
                ed=asource["source"]["registry_source_sha256"]
                registry_route=lambda key,st,ordinal: "#certification-registry?"+urlencode({"registry":"clia","key":key,"edition":ed,"ordinal":ordinal,"state":st})
                notices_panel=page.locator("#clia-registry-notices")
                for key,st,ord_ in (("45D2105383","TX",606952),("33D2042099","NY",422016),("03D2303585","AZ",28021)):
                    full=registry_route(key,st,ord_)
                    page.goto(BASE+full);ready("certification-registry")
                    page.locator("#clia-registry-notices[data-ready=true]").wait_for()
                    expected=sorted([x for x in pnrows if x[7]==["clia",ord_,key,st] and x[8] is None and x[6]=="clia_registry_candidate"],key=lambda x:x[0])
                    expected.sort(key=lambda x:x[1],reverse=True)
                    assert len(expected)==(1 if st=="AZ" else 2)
                    a=notices_panel.locator("tbody a")
                    assert a.all_text_contents()==["Open CMS notice row "+str(x[0]) for x in expected]
                    assert page.locator("#certification-history").get_by_role("link",name="Return to exact reported CLIA survey group",exact=True).count()==0
                    with page.expect_download() as dl:notices_panel.get_by_role("button",name="Export historical laboratory notices",exact=True).click()
                    with open(dl.value.path(),newline="",encoding="utf-8") as file:nout=list(csv.DictReader(file))
                    assert len(nout)==len(expected)
                    for raw,export in zip(expected,nout,strict=True):
                        assert list(export.values())==["FS-181",nc,str(raw[0]),raw[1],raw[2],raw[3],raw[4],raw[6],ed,"2026-07-01/2026-09-30",str(ord_),key,notice(raw[0],st)]
                    if st=="TX":
                        dates=notices_panel.locator("tbody time")
                        assert dates.all_text_contents()==["2025-11-25","2025-11-25"]
                        if width==390:
                            assert notices_panel.locator(".table-scroll").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
                        dates.first.scroll_into_view_if_needed();capture("clia-registry-notice-chronology")
                        assert [x[0] for x in expected]==[239,240] and expected[0][1]==expected[1][1] and expected[0][4]!=expected[1][4]
                        a.first.press("Enter");ready("public-notices")
                        assert page.url==BASE+notice(239,st) and page.locator("#public-notice-results tbody tr").count()==1
                        page.go_back();ready("certification-registry")
                        page.locator("#clia-registry-notices[data-ready=true]").wait_for()
                        page.reload();ready("certification-registry")
                        page.locator("#clia-registry-notices[data-ready=true]").wait_for()
                        assert notices_panel.locator("tbody tr").count()==2
                empty=registry_route("02D1002124","AK",11988)
                page.goto(BASE+empty);ready("certification-registry")
                page.locator("#clia-registry-notices[data-ready=not_found]").wait_for()
                assert notices_panel.get_by_role("button").count()==0
                notices_panel.scroll_into_view_if_needed();capture("clia-registry-no-notice")
                bad=registry_route("45D2105383","TX",606953)
                page.goto(BASE+bad);ready("certification-registry")
                page.locator("#certification-history[data-ready=invalid]").wait_for();assert notices_panel.count()==0
                nroute="**/web/cms-public-certification-notices/shards/notices.json?*"
                page.route(nroute,lambda r:r.fulfill(status=200,body="{}"))
                page.goto(BASE+registry_route("45D2105383","TX",606952));page.reload();ready("certification-registry")
                page.locator("#clia-registry-notices[data-ready=error]").wait_for()
                assert page.locator("#certification-history[data-ready=true]").count()==1 and notices_panel.get_by_role("button").count()==0
                page.unroute(nroute)
                clia_registry_chronology={"same_date_rows":[239,240],"different_date_rows":[22,128],"no_survey_notice":132,"no_notice_registry_ordinal":11988,
                    "exact_csv_all_fields":True,"wrong_ordinal_refused":True,"independent_notice_failure":True,"history_and_reload":True}
            public_notice_checks.append({"width":width,"csv_parity":True,"candidate_dossier":True,"clia_separate":True,"pagination":True,"empty_and_corrupt_rejected":True,"clia_notice_bridge":clia_notice_bridge,"clia_registry_chronology":clia_registry_chronology})
            if width in (390,768,1024,1440):
                nrkey="facilitysignal.public.portfolio.v1"
                nrprev=page.evaluate("k=>localStorage.getItem(k)",nrkey)
                selected_notices=[
                    {"source":"hospital","state":"CA","ccn":"051331","name":"Saved hospital notice fixture","release":"2026-11-12"},
                    {"source":"home-health","state":"TX","ccn":"748081","name":"Saved home health notice fixture","release":"2026-10-21"},
                    {"source":"hospice","state":"CA","ccn":"B31794","name":"Saved hospice notice fixture","release":"2026-11-20"},
                    {"source":"nursing","state":"NY","ccn":"335148","name":"Saved nursing no-match fixture","release":"2026-10-28"},
                ]
                expected_notice={r["ccn"]:[x for x in pnrows if x[8]==[r["source"],r["state"],r["ccn"]]] for r in selected_notices}
                assert {k:[x[0] for x in a] for k,a in expected_notice.items()}=={"051331":[204,210,244],"748081":[42,51],"B31794":[64,65],"335148":[]}
                page.evaluate("([k,rows])=>localStorage.setItem(k,JSON.stringify(rows))",[nrkey,selected_notices])
                scid="|".join(":".join(r[k] for k in ("source","state","ccn")) for r in selected_notices)
                nrcmp=BASE+"#compare?"+urlencode({"records":scid})
                page.goto(nrcmp);ready("compare")
                page.get_by_role("link",name="Review historical CMS notices",exact=True).press("Enter");ready("compare")
                nrurl=page.url;review=page.locator("#saved-notice-review[data-ready=true]");review.wait_for()
                assert review.locator(".saved-notice-card[data-state=qualified]").count()==3
                assert review.locator(".saved-notice-card[data-state=no_match]").count()==1
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                with page.expect_download() as dl:review.get_by_role("button",name="Export historical notice review",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:nrexport=list(csv.DictReader(f))
                assert len(nrexport)==8 and {r["directory_ccn"] for r in nrexport}==set(expected_notice)
                for cc,items in expected_notice.items():
                    mapped=[r for r in nrexport if r["directory_ccn"]==cc]
                    assert all(r["source_id"]=="FS-181" and r["source_sha256"]==pnmanifest["source"]["source_sha256"] for r in mapped)
                    if items:
                        assert [(r["evidence_status"],r["matched_notice_rows"],r["source_row"],r["reported_notice_date"],r["reported_action"],r["registry_source_row"]) for r in mapped]==[("qualified",str(len(items)),str(x[0]),x[1],x[4],str(x[7][1])) for x in items]
                    else:assert [(r["evidence_status"],r["matched_notice_rows"],r["source_row"],r["evidence_path"]) for r in mapped]==[("no_match","0","","")]
                review.scroll_into_view_if_needed();capture("saved-historical-notice-review")
                nrtarget=next(r["evidence_path"] for r in nrexport if r["source_row"]=="204")
                assert "notice_return=" not in nrtarget and "edition="+pnmanifest["source"]["source_sha256"] in nrtarget
                saved_notice_link=review.locator(f'a[href^="{nrtarget}&notice_return="]')
                nr_context_path=saved_notice_link.get_attribute("href")
                saved_notice_link.press("Enter");ready("public-notices")
                assert page.url==BASE+nr_context_path and page.locator("#public-notice-results tbody tr").count()==1
                page.locator("#public-notice-results").scroll_into_view_if_needed();capture("saved-historical-notice-exact-row")
                back_to_notice=page.get_by_role("link",name="Back to saved notice review",exact=True)
                assert back_to_notice.get_attribute("href")==nrurl.removeprefix(BASE)
                back_to_notice.press("Enter");ready("compare");assert page.url==nrurl;review.wait_for()
                review.scroll_into_view_if_needed();capture("saved-historical-notice-return")
                page.go_back();ready("public-notices");assert page.url==BASE+nr_context_path
                page.go_back();ready("compare");assert page.url==nrurl;review.wait_for()
                if width==1440:
                    page.goto(BASE+nrtarget);ready("public-notices")
                    assert page.locator("#public-notice-results tbody tr").count()==1 and back_to_notice.count()==0
                    page.goto(BASE+nrtarget.replace(pnmanifest["source"]["source_sha256"],"0"*64));ready("public-notices")
                    assert page.locator("#public-notice-history[data-ready=invalid]").count()==1
                    assert page.locator("#public-notice-results").count()==0
                    page.goto(BASE+nrtarget+"&"+urlencode({"notice_return":"https://example.invalid/"}));ready("public-notices")
                    assert page.locator("#public-notice-results tbody tr").count()==1 and back_to_notice.count()==0
                    page.goto(nrurl);ready("compare");review.wait_for()
                assert page.evaluate("k=>JSON.parse(localStorage.getItem(k))",nrkey)==selected_notices
                review.get_by_role("link",name="Back to saved-record comparison",exact=True).press("Enter")
                ready("compare");assert page.url==nrcmp
                page.evaluate("([k,v])=>v===null?localStorage.removeItem(k):localStorage.setItem(k,v)",[nrkey,nrprev])
                saved_notice_checks.append({"width":width,"source_rows":[42,51,64,65,204,210,244],"no_matched_record":"335148","same_day_rows_preserved":True,"rescission_kept_separate":True,"exact_row_return":True,"portable_edition_bound_csv":True})
            page.goto(BASE+"#opo-regulatory");ready("opo-regulatory")
            op=page.locator("#opo-history[data-ready=true]");od=op.locator("#opo-results")
            assert od.get_by_text("917 matching historical OPO observations.",exact=True).count()==1
            assert od.locator("tbody tr").count()==25
            with page.expect_download() as dl:od.get_by_role("button",name="Export matching OPO observations",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:exported=list(csv.DictReader(file))
            assert len(exported)==917
            for row,raw in zip(exported,oporows):
                assert row["source_id"]=="FS-021" and row["source_sha256"]==opomanifest["source"]["source_sha256"]
                assert [row[f] for f in opomanifest["source"]["fields"]]==[csv_value(v) for v in raw]
            op.locator("form").scroll_into_view_if_needed();capture("opo-filters")
            od.locator(".table-scroll").scroll_into_view_if_needed();capture("opo-lookup")
            od.get_by_role("button",name="Next",exact=True).click()
            assert od.locator("tbody tr").first.locator("td").first.inner_text()==str(oporows[25][0])
            op.locator("select[name=opo_kind]").select_option("nonmemo_tag")
            op.get_by_role("button",name="Apply OPO filters").click()
            assert od.get_by_text("575 matching historical OPO observations.",exact=True).count()==1
            op.locator("select[name=opo_kind]").select_option("all")
            sample=oporows[0]
            op.locator("select[name=opo_state]").select_option(sample[6])
            op.locator("input[name=opo_from]").fill(sample[3])
            op.locator("input[name=opo_to]").fill(sample[3])
            op.get_by_role("button",name="Apply OPO filters").click()
            dated=[x for x in oporows if x[6]==sample[6] and x[3]==sample[3]]
            assert od.locator("tbody tr").count()==min(25,len(dated))
            with page.expect_download() as dl:od.get_by_role("button",name="Export matching OPO observations",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f: dated_csv=list(csv.DictReader(f))
            assert [int(x["source_ordinal"]) for x in dated_csv]==[x[0] for x in dated]
            op.locator("input[name=opo_to]").fill("1900-01-01")
            op.get_by_role("button",name="Apply OPO filters").click()
            assert od.get_by_text("Start date must not follow end date.",exact=True).count()==1
            assert od.get_by_role("button",name="Export matching OPO observations",exact=True).count()==0
            op.locator("select[name=opo_state]").select_option("all")
            op.locator("input[name=opo_from]").fill("")
            op.locator("input[name=opo_to]").fill("")
            op.locator("input[name=opo_q]").fill(opokey)
            op.get_by_role("button",name="Apply OPO filters").click()
            assert od.locator("tbody tr").count()==min(25,len(opoexpected))
            with page.expect_download() as dl:od.get_by_role("button",name="Export matching OPO observations",exact=True).click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:subset=list(csv.DictReader(file))
            assert [int(x["source_ordinal"]) for x in subset]==[x[0] for x in opoexpected]
            od.get_by_role("link",name=opokey,exact=True).first.click();ready("certification-registry")
            op=page.locator("#opo-history[data-ready=true]");od=op.locator("#opo-results")
            assert od.locator("tbody tr").count()==min(25,len(opoexpected))
            assert op.get_by_role("link",name="Search all historical OPO observations",exact=True).count()==1
            od.locator(".table-scroll").scroll_into_view_if_needed();capture("opo-registry-dossier")
            op.get_by_role("link",name="Search all historical OPO observations",exact=True).click();ready("opo-regulatory")
            op=page.locator("#opo-history[data-ready=true]");od=op.locator("#opo-results")
            op.locator("input[name=opo_q]").fill("no-such-opo-829")
            op.get_by_role("button",name="Apply OPO filters").click()
            assert od.locator("tbody tr").count()==0 and od.get_by_role("button",name="Export matching OPO observations",exact=True).is_disabled()
            if width in (390,1440):
                exact_opo_public={"state":"HI","ccn":"12P001","event":"233731-H1","date":"2026-07-01","edition":opomanifest["source"]["source_sha256"]}
                exact_opo_url=BASE+"#opo-regulatory?"+urlencode(exact_opo_public)
                exact_opo_rows=[x for x in oporows if (x[6],x[1],x[2],x[3])==("HI","12P001","233731-H1","2026-07-01")]
                assert [x[0] for x in exact_opo_rows]==[4,5,6]
                page.goto(BASE+"#opo-regulatory?"+urlencode({"state":"HI","ccn":"12P001"}));ready("opo-regulatory")
                page.locator("#opo-results").get_by_role("link",name="Open reported OPO survey 233731-H1 dated 2026-07-01",exact=True).first.press("Enter")
                ready("opo-regulatory");assert page.url==exact_opo_url
                exact_opo=page.locator("#opo-history[data-ready=true]")
                assert exact_opo.get_by_role("heading",name="Exact reported OPO survey",exact=True).count()==1
                assert exact_opo.locator("#opo-results tbody td:first-child").all_text_contents()==["4","5","6"]
                assert exact_opo.get_by_text("Memo (not a deficiency citation)",exact=True).count()==2
                assert exact_opo.get_by_text("Non-memo deficiency tag",exact=True).count()==1
                assert exact_opo.locator("form").count()==0
                with page.expect_download() as dl:exact_opo.get_by_role("button",name="Export matching OPO observations",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:
                    reader=csv.reader(f)
                    assert next(reader)==["source_id","source_sha256","source_capture",*opomanifest["source"]["fields"]]
                    assert list(reader)==[["FS-021",exact_opo_public["edition"],opomanifest["source"]["source_capture"],*[csv_value(v) for v in x]] for x in exact_opo_rows]
                exact_opo.locator("#opo-results .table-scroll").scroll_into_view_if_needed();capture("opo-exact-reported-survey")
                exact_opo.get_by_role("link",name="Open historical iQIES registry candidate",exact=True).press("Enter");ready("certification-registry")
                linked=page.locator("#opo-history[data-ready=true]")
                assert linked.get_by_role("link",name="Open a recent OPO survey group",exact=True).count()==1
                linked.get_by_role("link",name="Back to exact OPO survey",exact=True).press("Enter");ready("opo-regulatory")
                assert page.url==exact_opo_url
                page.go_back();ready("certification-registry");page.go_forward();ready("opo-regulatory")
                assert page.url==exact_opo_url

                # Fresh browser-local pointer; exact source membership must be rechecked before opening.
                sk="facilitysignal.product.qualified-opo-surveys.v1"
                prior_bookmark=page.evaluate("k=>localStorage.getItem(k)",sk)
                page.evaluate("k=>localStorage.removeItem(k)",sk)
                exact_opo=page.locator("#opo-history[data-ready=true]")
                save_opo=exact_opo.get_by_role("button",name="Save exact OPO survey",exact=True)
                save_opo.press("Enter")
                assert exact_opo.get_by_role("status").inner_text()=="Saved in this browser."
                save_opo.press("Enter")
                assert exact_opo.get_by_role("status").inner_text()=="Already saved in this browser."
                assert page.evaluate("k=>JSON.parse(localStorage.getItem(k))",sk)==[exact_opo_public]
                exact_opo.get_by_role("link",name="View saved OPO surveys",exact=True).press("Enter")
                ready("portfolio")
                saved_opo=page.locator("#portfolio-opo-evidence")
                saved_opo.get_by_role("link",name="Open exact survey 233731-H1",exact=True).wait_for()
                assert saved_opo.locator("tbody tr").count()==1
                bookmark_scroll=saved_opo.get_by_role("region",name="Saved exact OPO surveys",exact=True)
                assert bookmark_scroll.get_attribute("tabindex")=="0"
                if width==390:
                    assert bookmark_scroll.evaluate("(el)=>el.scrollWidth>el.clientWidth && el.getBoundingClientRect().right<=390")
                capture("saved-exact-opo-survey")
                page.reload();ready("portfolio")
                saved_opo.get_by_role("link",name="Open exact survey 233731-H1",exact=True).press("Enter");ready("opo-regulatory")
                assert page.url==exact_opo_url and page.locator("#opo-results tbody td:first-child").all_text_contents()==["4","5","6"]
                page.go_back();ready("portfolio")
                saved_opo.get_by_role("button",name="Remove saved OPO survey 233731-H1 for 12P001",exact=True).press("Enter")
                saved_opo.get_by_text("No exact OPO surveys saved in this browser.",exact=True).wait_for()
                assert page.evaluate("k=>localStorage.getItem(k)",sk)=="[]"
                page.evaluate("([k,v])=>localStorage.setItem(k,v)",[sk,'[{"ccn":"12P001"}]'])
                page.reload();ready("portfolio")
                assert saved_opo.get_by_text("Saved OPO surveys could not be verified. Nothing was changed.",exact=True).count()==1
                assert saved_opo.get_by_role("link",name="Open exact survey 233731-H1",exact=True).count()==0
                assert page.evaluate("k=>localStorage.getItem(k)",sk)=='[{"ccn":"12P001"}]'
                page.evaluate("([k,v])=>v===null?localStorage.removeItem(k):localStorage.setItem(k,v)",[sk,prior_bookmark])
                for malformed in (exact_opo_url+"&event=OTHER",BASE+"#opo-regulatory?"+urlencode({**exact_opo_public,"edition":"0"*64}),BASE+"#opo-regulatory?"+urlencode({**exact_opo_public,"date":"2026-07-02"})):
                    page.goto(malformed);ready("opo-regulatory")
                    assert page.locator("#opo-history[data-ready=invalid]").count()==1
                    assert page.locator("#opo-results").count()==0
                    assert page.get_by_role("button",name="Save exact OPO survey",exact=True).count()==0
                wrong_return=BASE+"#certification-registry?"+urlencode({"registry":"iqies","key":"12P001","return":"#opo-regulatory?"+urlencode({**exact_opo_public,"state":"FL"})})
                page.goto(wrong_return);ready("certification-registry")
                assert page.locator("#opo-history[data-ready=true]").get_by_role("link",name="Back to exact OPO survey",exact=True).count()==0
                page.goto(BASE+"#opo-regulatory");ready("opo-regulatory")
            pattern="**/web/cms-qcor-opo/shards/observations.json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("opo-regulatory")
            assert page.locator("#opo-history[data-ready=error]").count()==1 and page.locator("#opo-results").count()==0
            page.unroute(pattern)
            opo_checks.append({"width":width,"all_row_csv_parity":True,"exact_group_csv_and_registry_return":width in (390,1440),"filtered_export":True,"registry_dossier":True,"pagination":True,"state_date_export":True,"invalid_date_rejected":True,"empty_and_corrupt_rejected":True})



            # CLIA: exact state scope, all retained fields, unmatched and mismatch
            # preservation, registry candidate and failure-closed shard behavior.
            page.goto(BASE+"#clia-regulatory");ready("clia-regulatory")
            clsec=page.locator("#clia-history[data-ready=true]")
            assert clsec.locator("tbody tr").count()==56
            clsec.get_by_role("link",name="AK",exact=True).click();ready("clia-regulatory")
            clsec=page.locator("#clia-history[data-ready=true]");cldetail=clsec.locator("#clia-results")
            assert cldetail.locator("tbody tr").count()==25
            assert cldetail.locator("tbody tr").first.locator("td").first.inner_text()==str(cliarows["AK"][0][0])
            cldetail.get_by_role("button",name="Next",exact=True).click()
            assert cldetail.locator("tbody tr").first.locator("td").first.inner_text()==str(cliarows["AK"][25][0])
            cldetail.get_by_role("button",name="Previous",exact=True).click()
            def clia_export_matches(expected):
                with page.expect_download() as dl:
                    page.locator("#clia-results").get_by_role("button",name="Export matching CLIA observations",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:actual=list(csv.DictReader(f))
                assert len(actual)==len(expected)
                assert [[r[k] for k in cliam["source"]["fields"]] for r in actual]==[[csv_value(v) for v in x] for x in expected]
                assert all(r["source_sha256"]==cliam["source"]["source_sha256"] for r in actual)
            clia_export_matches(cliarows["AK"])
            page.evaluate("window.scrollTo(0,0)");capture("clia-state")
            clsec.locator('input[name=q]').fill(cliaknown[1])
            clsec.get_by_role("button",name="Search CLIA surveys").click();ready("clia-regulatory")
            expected=[x for x in cliarows["AK"] if x[1]==cliaknown[1]]
            clia_export_matches(expected)
            cldetail=page.locator("#clia-results")
            cldetail.get_by_role("link",name=cliaknown[1],exact=True).first.click();ready("certification-registry")
            assert page.locator("#certification-history[data-ready=true]").count()==1
            clsec=page.locator("#clia-history[data-ready=true]")
            assert clsec.locator("#clia-results tbody tr").count()==min(25,len(expected))
            clia_export_matches(expected)
            clsec.scroll_into_view_if_needed();capture("clia-registry-dossier")
            if width==390 and not args.live:
                # Exercise real source verification and explicit recovery with no fault requests to production.
                registry_bookmark=page.url
                reg_bucket="clia-"+str(sum(map(ord,cliaknown[1]))%128).zfill(3)
                pattern="**/web/cms-certification/shards/"+reg_bucket+".json?*"
                checked=ctx.new_page()
                try:
                    fail_calls=[]
                    def fail_registry(route):
                        fail_calls.append("shard")
                        route.fulfill(status=503,body="fixture")
                    checked.route(pattern,fail_registry)
                    checked.goto(registry_bookmark)
                    checked.locator("#certification-history[data-ready=error]").wait_for(timeout=30000)
                    assert fail_calls==["shard"], "No automatic registry retry"
                    assert checked.get_by_role("button",name="Export exact registry record",exact=True).count()==0
                    checked.unroute(pattern,fail_registry)
                    checked.get_by_role("button",name="Retry registry verification",exact=True).click()
                    checked.locator("#certification-history[data-ready=true]").wait_for(timeout=30000)
                    assert checked.url==registry_bookmark
                    with checked.expect_download() as reg_recovery_dl:
                        checked.get_by_role("button",name="Export exact registry record",exact=True).click()
                    with open(reg_recovery_dl.value.path(),newline="",encoding="utf-8") as f:
                        recovered=list(csv.DictReader(f))
                    assert len(recovered)==1
                    assert (recovered[0]["registry"],recovered[0]["source_identifier"],
                            recovered[0]["source_ordinal"],recovered[0]["reported_state"])==(
                                "clia",cliaknown[1],str(cliaknown[9]),"AK")
                    assert checked.get_by_role("button",name="Retry registry verification",exact=True).count()==0
                    checked.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
                    checked.reload()
                    checked.locator("#certification-history[data-ready=error]").wait_for(timeout=30000)
                    assert checked.get_by_role("button",name="Retry registry verification",exact=True).count()==0
                    assert checked.get_by_role("button",name="Export exact registry record",exact=True).count()==0
                finally:
                    checked.close()
            clsec.get_by_role("link",name="Search source CLIA observations",exact=True).click();ready("clia-regulatory")
            assert page.locator('#clia-history input[name=q]').input_value()==cliaknown[1]
            for sample in (cliaunmatched,cliamismatch):
                page.goto(BASE+"#clia-regulatory?"+urlencode({"state":sample[6],"q":str(sample[0]),"association":sample[8]}));ready("clia-regulatory")
                cldetail=page.locator("#clia-results")
                assert cldetail.locator("tbody tr").count()==1
                assert cldetail.locator("tbody tr a[href^='#certification-registry']").count()==0
                assert cldetail.locator("tbody tr a[href^='#clia-regulatory?']").count()==1
                clia_export_matches([sample])
            exact_group_checked=False
            exact_group_contract=None
            if width in (390,1440):
                # This event label is reused in two states. Exact detail must
                # retain the LA laboratory/date only, including its memo.
                group_state,group_clia,group_event,group_date="LA","19D0463291","KUEJ11","2019-01-11"
                group_rows=[x for x in cliarows[group_state] if (x[1],x[2],x[3])==(group_clia,group_event,group_date)]
                collisions=[x for x in cliarows["MO"] if x[2]==group_event]
                assert len(group_rows)==47 and sum(x[5]=="memo" for x in group_rows)==1
                assert len(collisions)==1 and (collisions[0][1],collisions[0][3])==("26D2124373","2021-05-26")
                listing=BASE+"#clia-regulatory?"+urlencode({"state":group_state,"q":str(group_rows[0][0])})
                page.goto(listing);ready("clia-regulatory")
                event_link=page.get_by_role("link",name="Open reported CLIA survey "+group_event+" dated "+group_date,exact=True)
                event_link.click();ready("clia-regulatory")
                exact_url=page.url
                assert page.get_by_role("heading",name="Exact reported CLIA survey group",exact=True).count()==1
                assert page.locator("#clia-results tbody tr").count()==25
                page.locator("#clia-results").get_by_role("button",name="Next",exact=True).click()
                assert page.locator("#clia-results tbody tr").count()==22
                assert page.locator("#clia-results tbody tr").last.locator("td").first.inner_text()==str(group_rows[-1][0])
                clia_export_matches(group_rows)
                page.locator("#clia-history h2").scroll_into_view_if_needed();capture("clia-exact-reported-group")
                export_button=page.locator("#clia-results").get_by_role("button",name="Export matching CLIA observations",exact=True)
                export_button.evaluate("(e) => e.scrollIntoView({block:'center'})")
                painted=page.locator("#clia-results tbody tr").first.locator("td").first
                assert painted.inner_text()==str(group_rows[25][0])
                assert painted.evaluate("""e => {
                    const r=e.getBoundingClientRect(), action=document.querySelector('#clia-results button');
                    const a=action.getBoundingClientRect();
                    const hit=document.elementFromPoint(a.left+a.width/2,a.top+a.height/2);
                    return r.left>=0&&r.top>=0&&r.bottom<=innerHeight&&r.width>0
                        &&a.left>=0&&a.top>=0&&a.right<=innerWidth&&a.bottom<=innerHeight
                        &&(hit===action||action.contains(hit));
                }""")
                capture("clia-exact-reported-rows")
                page.go_back();ready("clia-regulatory")
                assert page.url==listing and page.locator("#clia-results tbody tr").count()==1
                page.go_forward();ready("clia-regulatory")
                assert page.url==exact_url and page.get_by_role("heading",name="Exact reported CLIA survey group",exact=True).count()==1
                page.reload();ready("clia-regulatory")
                assert page.url==exact_url and page.locator("#clia-results tbody tr").count()==25
                linked=page.locator("#clia-exact-registry-link[data-ready=true]")
                linked.wait_for()
                assert linked.get_by_role("heading",name="Related historical CLIA registry evidence",level=3,exact=True).count()==1
                linked.get_by_role("link",name="Open matched historical CLIA record",exact=True).click()
                ready("certification-registry")
                exact_reg=page.url
                assert "ordinal=274628" in exact_reg and "state=LA" in exact_reg and certmanifest["sources"]["clia"]["source_sha256"] in exact_reg
                reg=page.locator("#certification-history[data-ready=true]")
                with page.expect_download() as dl:
                    reg.get_by_role("button",name="Export exact registry record",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:
                    reg_export=list(csv.DictReader(f))
                assert len(reg_export)==1 and reg_export[0]["source_identifier"]==group_clia and reg_export[0]["source_ordinal"]=="274628" and reg_export[0]["reported_state"]=="LA"
                page.reload();ready("certification-registry")
                reg.get_by_role("link",name="Return to exact reported CLIA survey group",exact=True).click()
                ready("clia-regulatory")
                assert page.url==exact_url and page.locator("#clia-results tbody tr").count()==25
                page.go_back();ready("certification-registry");assert page.url==exact_reg
                for bad in (exact_reg+"&ordinal=274628",exact_reg.replace("ordinal=274628","ordinal=274629"),
                            exact_reg.replace(certmanifest["sources"]["clia"]["source_sha256"],"0"*64),
                            exact_reg.replace(group_event,"NOEXACT123")):
                    page.goto(bad);ready("certification-registry")
                    assert page.locator("#certification-history[data-ready=invalid]").count()==1
                    assert page.get_by_role("button",name="Export exact registry record",exact=True).count()==0
                page.goto(exact_url);ready("clia-regulatory")
                for bad in (exact_url+"&date="+group_date,exact_url.replace(cliam["source"]["source_sha256"],"0"*64),exact_url.replace("state=LA","state=MO")):
                    page.goto(bad);ready("clia-regulatory")
                    assert page.locator("#clia-history[data-ready=invalid]").count()==1
                    assert page.locator("#clia-results").count()==0
                page.goto(exact_url);ready("clia-regulatory")
                empty_prior=page.locator("#clia-earlier-tags")
                expect(empty_prior.get_by_text("No strictly earlier matching tags in the retained observations. This is not evidence of compliance.",exact=True)).to_be_visible()
                assert empty_prior.get_by_role("button",name="Export earlier matching CLIA tags",exact=True).count()==0
                earlier_anchor={"state":"AK","clia":"02D0663791","event":"WFWY11","date":"2021-11-07","edition":cliam["source"]["source_sha256"]}
                earlier_url=BASE+"#clia-regulatory?"+urlencode(earlier_anchor)
                page.goto(earlier_url);ready("clia-regulatory")
                old=page.locator("#clia-earlier-tags")
                old.locator("summary").click()
                expect(old.get_by_text("Reported tag D2016",exact=True)).to_have_count(2)
                assert old.evaluate("(el)=>el.scrollWidth <= el.clientWidth")
                old.get_by_role("heading",name="Earlier matching CLIA tags",exact=True).scroll_into_view_if_needed()
                capture("clia-earlier-matching-tags")
                with page.expect_download() as dl:
                    old.get_by_role("button",name="Export earlier matching CLIA tags",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:
                    got=list(csv.DictReader(f))
                assert [(x["source_ordinal"],x["reported_clia_id"],x["survey_event"],x["survey_date"],x["deficiency_tag"],x["anchor_survey_date"]) for x in got]==[
                    ("4856","02D0663791","UE8311","2020-09-09","D2016","2021-11-07"),
                    ("4859","02D0663791","3FWM11","2018-05-22","D2016","2021-11-07"),
                ]
                assert all(x["source_sha256"]==earlier_anchor["edition"] and x["row_kind"]=="nonmemo_tag" and x["reported_state"]=="AK" for x in got)
                old.get_by_role("link",name="Open earlier survey UE8311 dated 2020-09-09, source row 4856",exact=True).click()
                ready("clia-regulatory")
                exact_prior_url=BASE+"#clia-regulatory?"+urlencode({**earlier_anchor,"event":"UE8311","date":"2020-09-09","source_row":4856})
                assert page.url==exact_prior_url and page.locator("#clia-results tbody").get_by_text("4856",exact=True).count()==1
                page.go_back();ready("clia-regulatory")
                assert page.url==earlier_url
                # The longest retained history must be fully navigable without
                # requiring a spreadsheet or silently omitting older evidence.
                large={**earlier_anchor,"state":"LA","clia":"19D0461975","event":"6P0Y11","date":"2024-10-11"}
                large_url=BASE+"#clia-regulatory?"+urlencode(large)
                anchor_tags={x[4] for x in cliarows["LA"] if (x[1],x[2],x[3])==(large["clia"],large["event"],large["date"]) and x[5]=="nonmemo_tag" and x[4]}
                expected=[x for x in cliarows["LA"] if x[1]==large["clia"] and x[3]<large["date"] and x[5]=="nonmemo_tag"
                          and x[4] in anchor_tags and x[6]=="LA" and x[7]=="qualified_postal_code" and x[2]]
                expected.sort(key=lambda x:x[0])
                expected.sort(key=lambda x:x[3],reverse=True)
                assert len(expected)==51
                page.goto(large_url);ready("clia-regulatory")
                history=page.locator("#clia-earlier-tags")
                history.locator("summary").press("Enter")
                read_more=history.get_by_role("button",name="Show older matching observations",exact=True)
                links=history.get_by_role("link",name=re.compile(r"^Open earlier survey "))
                expect(links).to_have_count(12)
                for shown in (24,36,48,51):
                    read_more.press("Enter")
                    expect(links).to_have_count(shown)
                    expect(history.get_by_role("status")).to_have_text(f"Showing {shown} of 51 matching observations.")
                    expect(links.nth(shown-((shown-1)%12+1))).to_be_focused()
                assert read_more.count()==0 and history.evaluate("(el)=>el.scrollWidth <= el.clientWidth")
                assert [x.rsplit(" ",1)[-1] for x in links.evaluate_all("(ls)=>ls.map(a=>a.getAttribute('aria-label'))")]==[str(x[0]) for x in expected]
                capture("clia-older-history-last-batch")
                with page.expect_download() as large_dl:
                    history.get_by_role("button",name="Export earlier matching CLIA tags",exact=True).click()
                with open(large_dl.value.path(),newline="",encoding="utf-8") as f:
                    all_earlier=list(csv.DictReader(f))
                assert [(x["source_ordinal"],x["survey_event"],x["survey_date"],x["deficiency_tag"]) for x in all_earlier]==[(str(x[0]),x[2],x[3],x[4]) for x in expected]
                assert all(x["source_sha256"]==large["edition"] and x["reported_state"]=="LA" and x["anchor_survey_event"]==large["event"] for x in all_earlier)
                last=expected[-1]
                page.evaluate("history.replaceState({...history.state,cliaUnrelatedTest:'preserved'}, '')")
                exact_last=BASE+"#clia-regulatory?"+urlencode({**large,"event":last[2],"date":last[3],"source_row":last[0]})
                links.last.press("Enter");ready("clia-regulatory")
                assert page.url==exact_last
                observation=page.locator("#clia-exact-source-observation")
                observation_heading=observation.get_by_role("heading",name="Requested CLIA source observation",exact=True)
                expect(observation_heading).to_be_focused()
                expect(observation_heading).to_be_in_viewport(ratio=1)
                assert observation.evaluate("(el)=>Boolean(el.compareDocumentPosition(document.querySelector(\'#clia-history\')) & Node.DOCUMENT_POSITION_FOLLOWING)")
                expect(observation).to_contain_text(str(last[0]))
                expect(observation).to_contain_text(last[4])
                expect(observation).to_contain_text(last[2])
                expect(page.get_by_role("button",name="Export matching CLIA observations",exact=True)).to_be_enabled()
                capture("clia-exact-requested-source-observation")
                page.go_back();ready("clia-regulatory")
                assert page.url==large_url
                expect(history.locator("details")).to_have_attribute("open","")
                expect(links).to_have_count(51)
                expect(links.last).to_be_focused()
                assert page.evaluate("history.state.cliaUnrelatedTest")=="preserved"
                capture("clia-older-history-restored-back")
                page.go_forward();ready("clia-regulatory")
                assert page.url==exact_last
                assert not page.evaluate("Boolean(history.state?.facilitySignalCliaEarlierTags?.open)")
                expect(observation).to_contain_text(str(last[0]))
                expect(observation_heading).to_be_focused()
                expect(observation_heading).to_be_in_viewport(ratio=1)
                page.reload();ready("clia-regulatory")
                expect(observation_heading).to_be_focused()
                expect(observation_heading).to_be_in_viewport(ratio=1)
                expect(observation).to_contain_text(str(last[0]))
                page.go_back();ready("clia-regulatory")
                assert page.url==large_url
                expect(links).to_have_count(51)
                expect(links.last).to_be_focused()
                exact_group_checked=True
                exact_group_contract={"state":group_state,"clia":group_clia,"event":group_event,"reported_date":group_date,
                    "edition":cliam["source"]["source_sha256"],"export_ordinals":[x[0] for x in group_rows],
                    "memo_rows":sum(x[5]=="memo" for x in group_rows),"page_row_counts":[25,22],
                    "excluded_other_state":"MO","history_and_reload":True,"invalid_key_refusal":True,"visible_rows_and_export":True,
                    "exact_registry_round_trip":True,"registry_source_ordinal":274628,"older_tag_browser_row_counts":[12,24,36,48,51],"older_tag_back_forward_preserved":True,
                    "direct_source_observation":last[0],"source_observation_survives_reload":True,"requested_heading_focused_in_viewport":True}
                page.goto(exact_last.replace("source_row="+str(last[0]),"source_row="+str(last[0])+"&source_row="+str(last[0])))
                expect(page.locator("#clia-history[data-ready=invalid]")).to_be_visible()
                expect(observation).to_have_count(0)
                # The anchor ordinal is real, but belongs to another event/date.
                page.goto(exact_last.replace("source_row="+str(last[0]),"source_row="+str(next(x[0] for x in cliarows["LA"] if (x[1],x[2],x[3])==(large["clia"],large["event"],large["date"])))))
                expect(page.locator("#clia-history[data-ready=invalid]")).to_be_visible()
                expect(observation).to_have_count(0)
            page.goto(BASE+"#clia-regulatory?"+urlencode({"state":"AK","q":"no-such-clia-829"}));ready("clia-regulatory")
            assert page.locator("#clia-results tbody tr").count()==0
            assert page.get_by_role("button",name="Export matching CLIA observations").is_disabled()
            page.goto(BASE+"#clia-regulatory?"+urlencode({"state":"AK","from":"2026-01-01","to":"2025-01-01"}));ready("clia-regulatory")
            assert page.get_by_text("Start date must not follow end date.",exact=True).count()==1
            if width==1440:
                page.goto(BASE+"#clia-regulatory?"+urlencode({"state":"all","q":cliaknown[1]}));ready("clia-regulatory")
                clia_export_matches([x for x in cliaall if x[1]==cliaknown[1]])
                capture("clia-national-search")
            pattern="**/web/cms-qcor-clia/shards/AK.json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.goto(BASE+"#clia-regulatory?state=AK");page.reload();ready("clia-regulatory")
            assert page.locator("#clia-history[data-ready=error]").count()==1
            assert page.locator("#clia-results").count()==0
            page.unroute(pattern)
            clia_checks.append({"width":width,"exact_state_csv":True,"pagination":True,"registry_candidate":True,"unmatched_and_mismatch":True,"invalid_date_empty_corrupt":True,"national_search":width==1440,"exact_reported_group":exact_group_checked,"exact_group_contract":exact_group_contract})

            # CAH enrichment: source-native state/date/type/tag scopes and historical candidate dossier.
            st=cahknown[4];state_rows=cahsort([x for x in cahrows if x[4]==st])
            page.goto(BASE+"#cah-regulatory");ready("cah-regulatory")
            sec=page.locator("#cah-history[data-ready=true]")
            sec.locator("select[name=state]").select_option(st)
            sec.get_by_role("button",name="Apply CAH filters").click();ready("cah-regulatory")
            sec=page.locator("#cah-history[data-ready=true]");detail=sec.locator("#cah-results")
            assert detail.get_by_text(f"{len(state_rows):,} matching historical CAH observations.",exact=True).count()==1
            assert detail.locator("tbody tr").count()==min(25,len(state_rows))
            assert detail.locator("tbody tr").first.locator("td").first.inner_text()==str(state_rows[0][0])
            with page.expect_download() as dl:detail.get_by_role("button",name="Export matching CAH observations").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:exported=list(csv.DictReader(f))
            assert len(exported)==len(state_rows)
            for row,raw in zip(exported,state_rows):
                assert row["source_id"]=="FS-023" and row["source_sha256"]==cahmanifest["source"]["source_sha256"] and row["prior_reduced_source_sha256"]==cahmanifest["source"]["prior_reduced_source_sha256"]
                assert [row[k] for k in cahmanifest["source"]["fields"]]==[csv_value(v) for v in raw]
            sec.locator("form").scroll_into_view_if_needed();capture("cah-filters")
            detail.locator(".table-scroll").scroll_into_view_if_needed();capture("cah-lookup")
            if len(state_rows)>25:
                detail.get_by_role("button",name="Next",exact=True).click()
                assert detail.locator("tbody tr").first.locator("td").first.inner_text()==str(state_rows[25][0])
            sec.locator("select[name=type]").select_option("complaint")
            sec.locator("select[name=kind]").select_option("nonmemo_tag")
            sec.locator("input[name=from]").fill(cahknown[3]);sec.locator("input[name=to]").fill(cahknown[3])
            sec.locator("input[name=q]").fill(cahknown[8])
            sec.get_by_role("button",name="Apply CAH filters").click();ready("cah-regulatory")
            detail=page.locator("#cah-results")
            expected=cahsort([x for x in state_rows if x[6]=="complaint" and x[11]=="nonmemo_tag" and x[3]==cahknown[3] and x[8]==cahknown[8]])
            assert len(expected)>0
            assert detail.locator("tbody tr").count()==min(25,len(expected))
            with page.expect_download() as dl:detail.get_by_role("button",name="Export matching CAH observations").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:filtered=list(csv.DictReader(f))
            assert [int(x["source_ordinal"]) for x in filtered]==[x[0] for x in expected]
            page.goto(BASE+"#cah-regulatory?"+urlencode({"state":st,"ccn":cahknown[1]}));ready("cah-regulatory")
            detail=page.locator("#cah-results")
            detail.get_by_role("link",name=cahknown[1],exact=True).first.click();ready("facility")
            sec=page.locator("#cah-history[data-ready=true]");detail=sec.locator("#cah-results")
            expected=cahsort([x for x in state_rows if x[1]==cahknown[1] and x[12]=="one_exact_ccn_state_candidate"])
            assert detail.locator("tbody tr").count()==min(25,len(expected))
            assert page.locator("#extension-qcor-history").count()==0
            assert sec.get_by_role("link",name="Prior reduced CAH edition",exact=True).count()==1
            detail.locator(".table-scroll").scroll_into_view_if_needed();capture("cah-dossier")
            with page.expect_download() as dl:detail.get_by_role("button",name="Export matching CAH observations").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as f:dossier=list(csv.DictReader(f))
            assert [int(x["source_ordinal"]) for x in dossier]==[x[0] for x in expected]
            timeline=page.locator("#hospital-observation-timeline[data-ready=true]")
            timeline_results=timeline.locator("#hospital-timeline-results")
            timeline.locator('select[name=timeline_source]').select_option("cah-enriched")
            timeline.get_by_role("button",name="Apply timeline filters").click()
            caht=timeline_export()
            assert sorted(int(x["source_ordinal"]) for x in caht)==sorted(x[0] for x in expected)
            assert all(x["source_key"]=="cah-enriched" and "Prior reduced CAH edition excluded" in x["overlap_scope"] for x in caht)
            timeline.locator('input[name=timeline_from]').fill(cahknown[3])
            timeline.locator('input[name=timeline_to]').fill(cahknown[3])
            timeline.get_by_role("button",name="Apply timeline filters").click()
            assert sorted(int(x["source_ordinal"]) for x in timeline_export())==sorted(x[0] for x in expected if x[3]==cahknown[3])
            page.get_by_role("link",name="Back to research",exact=True).click();ready("cah-regulatory")
            page.goto(BASE+"#cah-regulatory?"+urlencode({"state":cahunmatched[4],"q":str(cahunmatched[0]),"association":"no_ccn_candidate"}));ready("cah-regulatory")
            detail=page.locator("#cah-results")
            assert detail.locator("tbody tr").count()==1 and detail.locator("tbody a[href^='#facility']").count()==0
            assert detail.get_by_text("No directory CCN candidate",exact=True).count()==1
            page.goto(BASE+"#cah-regulatory?"+urlencode({"state":cahunknown[4],"q":str(cahunknown[0]),"type":"unqualified_literal"}));ready("cah-regulatory")
            detail=page.locator("#cah-results");assert detail.locator("tbody tr").count()==1
            assert detail.get_by_text("Withheld unqualified type",exact=True).count()==1
            page.goto(BASE+"#cah-regulatory?"+urlencode({"state":st,"q":"NO-SUCH-CAH"}));ready("cah-regulatory")
            assert page.locator("#cah-results tbody tr").count()==0 and page.locator("#cah-results").get_by_role("button",name="Export matching CAH observations").is_disabled()
            page.goto(BASE+"#cah-regulatory?"+urlencode({"state":st,"from":"2025-01-01","to":"2024-01-01"}));ready("cah-regulatory")
            assert page.locator("#cah-results").get_by_text("Enter a valid survey date range.",exact=True).count()==1
            if width==1440:
                page.goto(BASE+"#cah-regulatory?run=1");ready("cah-regulatory")
                assert page.locator("#cah-results").get_by_text("56,226 matching historical CAH observations.",exact=True).count()==1
                with page.expect_download() as dl:page.locator("#cah-results").get_by_role("button",name="Export matching CAH observations").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as f:national=list(csv.DictReader(f))
                assert [int(x["source_ordinal"]) for x in national]==[x[0] for x in cahsort(cahrows)]
                capture("cah-national")
            if width in (390,1440):
                cahexact=dict(state="AK",ccn="021301",event="PBIS21",date="2021-11-23",edition=cahmanifest["source"]["source_sha256"])
                exact_url=BASE+"#cah-regulatory?"+urlencode(cahexact)
                expected_exact=[x for x in cahrows if (x[4],x[1],x[2],x[3])==("AK","021301","PBIS21","2021-11-23")]
                assert [x[0] for x in expected_exact]==list(range(238,248))
                page.goto(BASE+"#cah-regulatory?"+urlencode({"state":"AK","q":"PBIS21"}));ready("cah-regulatory")
                page.locator("#cah-results").get_by_role("link",name="Open reported CAH survey PBIS21 dated 2021-11-23",exact=True).first.press("Enter")
                ready("cah-regulatory");assert page.url==exact_url
                exact_cah=page.locator("#cah-history[data-ready=true]")
                assert exact_cah.get_by_role("heading",name="Exact reported CAH survey",exact=True).count()==1
                assert exact_cah.locator("#cah-results tbody td:first-child").all_text_contents()==[str(x[0]) for x in expected_exact]
                assert exact_cah.locator("#cah-results tbody").get_by_text("Memo (not a citation)",exact=True).count()==1
                with page.expect_download() as dlg:exact_cah.get_by_role("button",name="Export matching CAH observations",exact=True).click()
                with open(dlg.value.path(),newline="",encoding="utf-8") as f:
                    reader=csv.reader(f)
                    assert next(reader)==["source_id","source_sha256","source_capture","prior_reduced_source_sha256",*cahmanifest["source"]["fields"]]
                    assert list(reader)==[["FS-023",cahexact["edition"],cahmanifest["source"]["source_capture"],cahmanifest["source"]["prior_reduced_source_sha256"],*["" if v is None else str(v) for v in x]] for x in expected_exact]
                exact_cah.locator("#cah-results .table-scroll").scroll_into_view_if_needed();capture("cah-exact-reported-survey")
                exact_cah.get_by_role("link",name="Open linked hospital dossier",exact=True).press("Enter");ready("facility")
                assert page.locator("#cah-history[data-ready=true]").get_by_role("link",name="Open a recent CAH survey group",exact=True).count()==1
                page.get_by_role("link",name="Back to research",exact=True).press("Enter");ready("cah-regulatory");assert page.url==exact_url
                page.go_back();ready("facility");page.go_forward();ready("cah-regulatory");assert page.url==exact_url
                unmatched_exact={**cahexact,"ccn":"021303","event":"XLL011","date":"2018-09-19"}
                page.goto(BASE+"#cah-regulatory?"+urlencode(unmatched_exact));ready("cah-regulatory")
                assert page.locator("#cah-history[data-ready=true]").get_by_role("heading",name="Exact reported CAH survey",exact=True).count()==1
                assert page.locator("#cah-history").get_by_role("link",name="Open linked hospital dossier",exact=True).count()==0
                assert page.locator("#cah-results tbody a[href^='#facility']").count()==0
                for bad in (exact_url+"&event=duplicate",BASE+"#cah-regulatory?"+urlencode({**cahexact,"edition":cahmanifest["source"]["prior_reduced_source_sha256"]}),BASE+"#cah-regulatory?"+urlencode({**cahexact,"date":"2021-11-24"})):
                    page.goto(bad);ready("cah-regulatory")
                    assert page.locator("#cah-history[data-ready=invalid]").count()==1
                    assert page.locator("#cah-results").count()==0
            repeat_anchor=dict(state="AZ",ccn="031300",event="T30011",date="2025-04-30",edition=cahmanifest["source"]["source_sha256"])
            repeat_url=BASE+"#cah-regulatory?"+urlencode(repeat_anchor)
            page.goto(repeat_url);ready("cah-regulatory")
            repeat=page.locator("#cah-earlier-tag-history")
            page.evaluate("history.replaceState({...history.state,otherFacilitySignalState:'preserved'}, '')")
            previous_entries=page.evaluate("history.length")
            repeat.get_by_label("Tag and tag type in this survey group").select_option(label="C0962 · standard")
            assert page.url==repeat_url and page.evaluate("history.length")==previous_entries
            assert page.evaluate("history.state.otherFacilitySignalState")=="preserved"
            assert repeat.locator("tbody a").all_text_contents()==["STNE11","93JH11","QAEB11"]
            history_viewport=repeat.locator(".table-scroll").evaluate("(el) => ({inner: el.clientWidth, content: el.scrollWidth, page: document.documentElement.scrollWidth})")
            assert 0 < history_viewport["inner"] <= width and history_viewport["page"] <= width + 1, history_viewport
            if width==390:
                assert history_viewport["content"] > history_viewport["inner"], history_viewport
            earlier=[x for x in cahrows if (x[4],x[1],x[8],x[9],x[11])==("AZ","031300","C0962","standard","nonmemo_tag") and x[3] < repeat_anchor["date"]]
            earlier.sort(key=lambda x:x[2]);earlier.sort(key=lambda x:x[3],reverse=True)
            assert [x[0] for x in earlier]==[740,751,767]
            assert [(x[2],x[3]) for x in earlier]==[("STNE11","2023-02-03"),("93JH11","2022-01-11"),("QAEB11","2022-01-11")]
            assert repeat.locator("tbody a").evaluate_all("(links) => links.map(a => a.href)")==[
                BASE+"#cah-regulatory?"+urlencode({**repeat_anchor,"event":x[2],"date":x[3]}) for x in earlier]
            with page.expect_download() as dh:repeat.get_by_role("button",name="Export earlier matching CAH rows",exact=True).click()
            with open(dh.value.path(),newline="",encoding="utf-8") as f:
                reader=csv.reader(f)
                assert next(reader)==["source_id","source_sha256","source_capture","anchor_event","anchor_reported_date",*cahmanifest["source"]["fields"]]
                assert list(reader)==[["FS-023",repeat_anchor["edition"],cahmanifest["source"]["source_capture"],"T30011","2025-04-30",*["" if v is None else str(v) for v in x]] for x in earlier]
            repeat.locator(".table-scroll").scroll_into_view_if_needed();capture("cah-earlier-tag-history")
            repeat.get_by_role("link",name="STNE11",exact=True).press("Enter");ready("cah-regulatory")
            assert page.url==BASE+"#cah-regulatory?"+urlencode({**repeat_anchor,"event":"STNE11","date":"2023-02-03"})
            page.go_back();ready("cah-regulatory");assert page.url==repeat_url
            assert repeat.locator("select option:checked").inner_text()=="C0962 · standard"
            assert repeat.locator("tbody a").all_text_contents()==["STNE11","93JH11","QAEB11"]
            page.go_forward();ready("cah-regulatory")
            assert page.url==BASE+"#cah-regulatory?"+urlencode({**repeat_anchor,"event":"STNE11","date":"2023-02-03"})
            page.go_back();ready("cah-regulatory");assert page.url==repeat_url
            assert repeat.locator("select option:checked").inner_text()=="C0962 · standard"
            page.reload();ready("cah-regulatory")
            assert page.url==repeat_url and repeat.locator("select option:checked").inner_text()=="C0962 · standard"
            with page.expect_download() as returned:repeat.get_by_role("button",name="Export earlier matching CAH rows",exact=True).click()
            assert Path(returned.value.path()).read_bytes()==Path(dh.value.path()).read_bytes()
            page.goto(BASE+"#cah-regulatory?"+urlencode({**repeat_anchor,"event":"93JH11","date":"2022-01-11"}));ready("cah-regulatory")
            assert repeat.locator("select option:checked").inner_text()=="E0007 · standard"
            assert page.url!=repeat_url
            page.goto(repeat_url);ready("cah-regulatory")
            repeat.get_by_label("Tag and tag type in this survey group").select_option(label="C0884 · standard")
            page.reload();ready("cah-regulatory")
            assert repeat.locator("select option:checked").inner_text()=="C0884 · standard"
            assert repeat.get_by_text("No earlier observation for the selected tag and type is retained. This is not an all-clear.",exact=True).count()==1
            assert repeat.get_by_role("button",name="Export earlier matching CAH rows",exact=True).count()==0
            page.goto(BASE+"#cah-regulatory?state="+st);ready("cah-regulatory")
            pattern="**/web/cms-qcor-cah/shards/"+st+".json?*"
            page.route(pattern,lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("cah-regulatory")
            assert page.locator("#cah-history[data-ready=error]").count()==1 and page.locator("#cah-results").count()==0
            page.unroute(pattern)
            cah_checks.append({"width":width,"state_csv_parity":True,"type_tag_date_export":True,"exact_dossier":True,"unmatched_and_unknown":True,"empty_and_invalid_date":True,"corrupt_shard_rejected":True,"national_export":width==1440,"earlier_match_history":{"anchor":"T30011","source_ordinals":[x[0] for x in earlier],"distinct_prior_events":["STNE11","93JH11","QAEB11"],"exact_csv_and_keyboard_back":True,"selection_forward_reload_and_export":True,"selection_survey_scope_and_no_match":True,"widths":history_viewport}})

            if width in (390,1440):
                # Exercise exact cross-program survey comparison from the existing 2–4 saved records.
                sc_key="facilitysignal.public.portfolio.v1"
                sc_prev=page.evaluate("k=>localStorage.getItem(k)",sc_key)
                sc_rows=[
                    {"source":"hospital","state":"AK","ccn":"021301","name":"Saved CAH test record","release":"2026-11-12"},
                    {"source":"nursing","state":"NY","ccn":"335148","name":"Saved nursing test record","release":"2026-10-28"},
                ]
                sc_expected={"021301":("FS-023",cahmanifest["source"]["source_sha256"],
                  {(x[2],x[3],"") for x in cahrows if x[1]=="021301" and x[4]=="AK" and x[5]=="qualified_postal_code" and x[12]=="one_exact_ccn_state_candidate" and x[13]=="AK" and re.fullmatch(r"[A-Z0-9]{6}",x[2])})}
                if hha_present and hospice_present:
                    sc_rows += [
                      {"source":"home-health","state":hha_state,"ccn":hha_ccn,"name":"Saved home health test record","release":"2026-10-21"},
                      {"source":"hospice","state":"AK","ccn":"021500","name":"Saved hospice test record","release":"2026-11-20"},
                    ]
                    sc_expected[hha_ccn]=("FS-032",hha_m["source"]["source_sha256"],
                        {(x[10],x[9],x[6]) for x in hha_rows if x[1]==hha_state and x[4]==hha_ccn and x[27] and x[11]=="qualified" and re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*",x[10] or "") and len(x[10])<=64 and isinstance(x[6],str) and x[6].lower() in ("state agency","sa","chap","tjc","achc")})
                    sc_hospice_raw=hospice_bytes("shards/AK.json")
                    assert hashlib.sha256(sc_hospice_raw).hexdigest()==hm["shards"]["AK"]["sha256"]
                    sc_hospice_rows=json.loads(sc_hospice_raw)["rows"]
                    sc_expected["021500"]=("FS-021",hm["source"]["source_sha256"],{
                        (x[10],x[9],x[6]) for x in sc_hospice_rows if x[1]=="AK" and x[4]=="021500" and x[28]
                        and x[5]=="documented_same_state" and x[11]=="qualified" and x[12]=="prior_qualified"
                        and x[27]=="hospice_directory_candidate" and x[6] in ("State Agency","ACHC","TJC")
                        and x[26]==("posted_state_agency_factual_review_candidate" if x[6]=="State Agency" else "posted_ao_factual_review_candidate")
                        and re.fullmatch(r"[A-Za-z0-9]+(?:[-_][A-Za-z0-9]+)*",x[10] or "") and len(x[10])<=64
                        and (x[6]=="State Agency" or x[9]>="2022-10-01")})
                assert all(x[2] for x in sc_expected.values())
                page.evaluate("([k,rows])=>localStorage.setItem(k,JSON.stringify(rows))",[sc_key,sc_rows])
                sc_id="|".join(":".join(s[x] for x in ("source","state","ccn")) for s in sc_rows)
                sc_compare=BASE+"#compare?"+urlencode({"records":sc_id})
                page.goto(sc_compare);ready("compare")
                page.get_by_role("link",name="Compare historical survey evidence",exact=True).press("Enter");ready("compare")
                sc_url=page.url
                sc=page.locator("#saved-survey-comparison[data-ready=true]");sc.wait_for()
                sc_region=sc.get_by_role("region",name="Historical survey comparison")
                assert sc_region.get_attribute("tabindex")=="0"
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
                if width==390:
                    assert sc_region.evaluate("e=>e.scrollWidth>e.clientWidth && e.getBoundingClientRect().right<=390")
                assert sc.get_by_text("Not covered by these historical source packs",exact=True).count()==1
                with page.expect_download() as sc_download:
                    sc.get_by_role("button",name="Export historical survey comparison",exact=True).click()
                with open(sc_download.value.path(),newline="",encoding="utf-8") as fp:sc_export=list(csv.DictReader(fp))
                assert set(x["directory_ccn"] for x in sc_export)==set(s["ccn"] for s in sc_rows)
                assert [(x["source_evidence_status"],x["qualified_source_groups"],x["evidence_path"]) for x in sc_export if x["directory_ccn"]=="335148"]==[("not_applicable","","")]
                for cc,(sid,edition,groups) in sc_expected.items():
                    date=max(x[1] for x in groups); exported=[x for x in sc_export if x["directory_ccn"]==cc]
                    assert {(x["survey_event"],x["latest_qualified_reported_date"],x["reported_authority"]) for x in exported}=={x for x in groups if x[1]==date}
                    assert all(x["source_evidence_status"]=="qualified" and x["survey_source"]==sid and x["survey_source_sha256"]==edition and int(x["qualified_source_groups"])==len(groups) for x in exported)
                sc.scroll_into_view_if_needed();capture("saved-historical-survey-comparison")
                sc_route_checks=[]
                sc_routes={"FS-023":("cah-regulatory","Exact reported CAH survey"),
                           "FS-032":("hha-regulatory","Exact reported home health survey"),
                           "FS-021":("hospice-regulatory","Exact reported hospice survey")}
                for cc,(sid,edition,_) in sc_expected.items():
                    served=next(x["evidence_path"] for x in sc_export if x["directory_ccn"]==cc)
                    route,heading=sc_routes[sid]
                    sc.locator(f'a[href="{served}"]').press("Enter");ready(route)
                    assert page.url==BASE+served and page.get_by_role("heading",name=heading,exact=True).count()==1
                    sc_route_checks.append({"source":sid,"ccn":cc,"edition":edition,"path":served})
                    page.go_back();ready("compare");assert page.url==sc_url
                    sc.wait_for()
                saved_survey_checks.append({"width":width,"record_count":len(sc_rows),
                    "qualified_programs":sorted(x[0] for x in sc_expected.values()),"unsupported_preserved":True,
                    "latest_source_groups_and_csv_parity":True,"no_page_wide_overflow":True,
                    "exact_keyboard_round_trips":sc_route_checks})
                sc.get_by_role("link",name="Back to saved-record comparison",exact=True).press("Enter");ready("compare")
                assert page.url==sc_compare
                assert page.evaluate("k=>JSON.parse(localStorage.getItem(k))",sc_key)==sc_rows
                page.evaluate("([k,v])=>v===null?localStorage.removeItem(k):localStorage.setItem(k,v)",[sc_key,sc_prev])

            # Official rating, missingness, all source literals, filtered and national exports.
            for hgrow in hgfixtures:
                ordinal,ccn,state,values=hgrow
                page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":state,"ccn":ccn}));ready("facility")
                hs=page.locator("#hospital-general-information[data-ready=true]");hs.wait_for(timeout=30000)
                assert hs.get_by_text(values[11]+" of 5 stars" if values[11]!="Not Available" else "Not Available",exact=True).count()>=1
                hs.scroll_into_view_if_needed();capture("hospital-quality-dossier-"+("rated" if values[11]!="Not Available" else "unavailable"))
                hs.locator("summary").click()
                assert hs.locator("tbody tr").count()==37
                for i,v in enumerate(values):
                    cells=hs.locator("tbody tr").nth(i).locator("td")
                    assert cells.nth(1).inner_text()==hgfields[i]
                    assert cells.nth(2).inner_text().split()==(v or "Not reported (blank)").split()
                hs.locator('input[name=hospital_general_field]').fill("Hospital overall rating")
                assert hs.locator("tbody tr").count()==2
                hs.locator('input[name=hospital_general_field]').fill("no-match-general-fixture")
                assert hs.locator("tbody tr").count()==0
                with page.expect_download() as dl:hs.get_by_role("button",name="Export all 37 hospital fields").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                assert len(ex)==1 and ex[0]["Source ordinal"]==str(ordinal) and [ex[0][k] for k in hgfields]==[csv_value(v) for v in values]
            st=hgfixtures[0][2]
            page.goto(BASE+"#hospital-quality?"+urlencode({"state":st,"rating":"5","sort":"name"}));ready("hospital-quality")
            hr=page.locator("#hospital-quality-results")
            expected=[x for x in hgrows if x[2]==st and x[3][11]=="5"]
            assert hr.locator("tbody tr").count()==min(25,len(expected))
            with page.expect_download() as dl:hr.get_by_role("button",name="Export matching hospital source rows").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
            oracle={str(x[0]):[csv_value(v) for v in x[3]] for x in expected}
            assert len(ex)==len(oracle) and all([x[k] for k in hgfields]==oracle[x["Source ordinal"]] for x in ex)
            hr.scroll_into_view_if_needed();capture("hospital-quality-research")
            page.locator('input[name=q]').fill("no-match-hospital-quality-fixture")
            page.get_by_role("button",name="Apply quality filters").click();ready("hospital-quality")
            assert page.get_by_role("button",name="Export matching hospital source rows").is_disabled()
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":st,"ccn":hgfixtures[0][1]}));ready("facility")
            bad="**/web/cms-hospital-general/shards/"+st+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#hospital-general-information[data-ready=error]").count()==1
            page.unroute(bad)
            if width==1440:
                page.goto(BASE+"#hospital-quality");ready("hospital-quality")
                with page.expect_download() as dl:page.get_by_role("button",name="Export matching hospital source rows").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                oracle={str(x[0]):[csv_value(v) for v in x[3]] for x in hgrows}
                assert len(ex)==len({x["Source ordinal"] for x in ex})==len(oracle)==5435
                assert all([x[k] for k in hgfields]==oracle[x["Source ordinal"]] for x in ex)
                capture("hospital-quality-national")
            # Inject only in candidate qualification; actual hosted acceptance remains uninjected.
            mo_quality_recovery=False
            if not args.live and width==1440:
                mo_quality_asset="**/web/cms-hospital-general/shards/MO.json?*"
                mo_quality_route=BASE+"#hospital-quality?state=MO"
                pin=hgmanifest["shards"]["MO"]
                exact_url="/web/cms-hospital-general/shards/MO.json?v="+pin["sha256"][:16]
                for responses,expected_calls,error in (
                    ([(503,"Temporary unavailable"),None],2,None),
                    ([(503,"Temporary unavailable"),(503,"Temporary unavailable")],2,"Source unavailable"),
                    ([(404,"Missing")],1,"Source unavailable"),
                    ([(200,"{}")],1,"Source edition changed"),
                    ([(503,"Temporary unavailable"),(200,"{}")],2,"Source edition changed"),
                ):
                    observed=[]
                    def mock_mo_quality(route):
                        observed.append(route.request.url)
                        item=responses[min(len(observed)-1,len(responses)-1)]
                        if item is None:route.continue_()
                        else:route.fulfill(status=item[0],body=item[1])
                    page.goto("about:blank")
                    page.route(mo_quality_asset,mock_mo_quality)
                    page.goto(mo_quality_route)
                    if error:
                        ready("error")
                        assert page.get_by_text(error,exact=False).count()==1
                        assert page.get_by_role("button",name="Export matching hospital source rows",exact=True).count()==0
                    else:
                        ready("hospital-quality")
                        expect(page.get_by_role("heading",name="119 matching hospital source rows",exact=True)).to_be_visible()
                        with page.expect_download() as dl:
                            page.get_by_role("button",name="Export matching hospital source rows",exact=True).press("Enter")
                        with open(dl.value.path(),newline="",encoding="utf-8") as file:mo_export=list(csv.DictReader(file))
                        oracle={str(row[0]):[csv_value(v) for v in row[3]] for row in hgrows if row[2]=="MO"}
                        assert len(mo_export)==len(oracle)==pin["rows"]==119
                        assert {row["Source ordinal"]:[row[k] for k in hgfields] for row in mo_export}==oracle
                        capture("hospital-quality-missouri-503-recovery")
                    assert len(observed)==expected_calls and len(set(observed))==1 and observed[0].endswith(exact_url),observed
                    page.unroute(mo_quality_asset,mock_mo_quality)
                mo_quality_recovery=True
            hgchecks.append({"width":width,"rated_and_unavailable":True,"37_field_display_and_export_parity":True,"filtered_export":True,"corrupt_shard_rejected":True,"national_export":width==1440,"bounded_mo_503_recovery":mo_quality_recovery})
            # Native HCAHPS exact record, full permitted-field detail, filters, benchmark and reference exports.
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":hcstate,"ccn":hcccn}));ready("facility")
            hcs=page.locator("#hospital-hcahps[data-ready=true]");hcs.wait_for(timeout=30000)
            assert hcs.locator("tbody tr").count()==25
            assert hcs.get_by_text(hcfixture[1][19]+" to "+hcfixture[1][20],exact=True).count()>=1
            hcs.scroll_into_view_if_needed();capture("hcahps-dossier")
            hd=hcs.locator("#hcahps-dossier-results")
            with page.expect_download() as dl:hd.get_by_role("button",name="Export matching source records").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
            assert [(int(x["Source ordinal"]),[x[k] for k in hcfields["hospital"]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals in hcdossier]
            first=hcdossier[0]
            hd.get_by_role("button",name="View source row "+str(first[0]),exact=True).click()
            detail=hcs.locator(".hcahps-row-details")
            assert detail.locator("tbody tr").count()==21
            for i,v in enumerate(first[1]):
                cells=detail.locator("tbody tr").nth(i).locator("td")
                assert cells.nth(0).inner_text()==hcfields["hospital"][i]
                assert cells.nth(1).inner_text().split()==(v or "Not reported (blank)").split()
            detail.scroll_into_view_if_needed();capture("hcahps-source-detail")
            hcs.locator('input[name=hcahps_q]').fill("no-match-hcahps-fixture")
            hcs.get_by_role("button",name="Apply patient experience filters").click()
            assert hd.get_by_role("button",name="Export matching source records").is_disabled()
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":hcabsent[2],"ccn":hcabsent[1]}));ready("facility")
            assert page.locator("#hospital-hcahps[data-ready=true]").get_by_text("No matching HCAHPS source rows",exact=False).count()==1
            page.goto(BASE+"#hospital-patient-experience?"+urlencode({"kind":"hospital","state":hcstate,"q":hcccn}));ready("hospital-patient-experience")
            hr=page.locator("#hcahps-research-results")
            assert hr.locator("tbody tr").count()==25
            hr.scroll_into_view_if_needed();capture("hcahps-hospital-research")
            for kind in ("state","national","dates","footnote"):
                page.goto(BASE+"#hospital-patient-experience?"+urlencode({"kind":kind,"state":hcstate if kind=="state" else ""}));ready("hospital-patient-experience")
                hr=page.locator("#hcahps-research-results")
                expected=[x for x in hcrefs[kind] if kind!="state" or x[1][0]==hcstate]
                assert hr.locator("tbody tr").count()==min(25,len(expected))
                with page.expect_download() as dl:hr.get_by_role("button",name="Export matching source records").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                assert [(int(x["Source ordinal"]),[x[k] for k in hcfields[kind]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals in expected]
                hr.scroll_into_view_if_needed();capture("hcahps-"+kind)
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":hcstate,"ccn":hcccn}));ready("facility")
            bad="**/web/cms-hospital-reference-hcahps/shards/hospital-"+hcstate+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#hospital-hcahps[data-ready=error]").count()==1
            assert page.locator("#hospital-general-information[data-ready=true]").count()==1
            page.unroute(bad)
            if width==1440:
                page.goto(BASE+"#hospital-patient-experience?kind=hospital&state="+hcstate);ready("hospital-patient-experience")
                with page.expect_download() as dl:page.get_by_role("button",name="Export matching source records").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                assert [(int(x["Source ordinal"]),[x[k] for k in hcfields["hospital"]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals in hcstate_rows]
            hcchecks.append({"width":width,"hospital_dossier":True,"all_21_fields_display_and_export":True,"four_reference_and_benchmark_exports":True,"unmatched_provider":True,"corrupt_shard_rejected":True,"state_population_export":width==1440})
            # Native clinical acceptance: all five hospital categories and ten distinct benchmark datasets.
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":clstate,"ccn":clccn}));ready("facility")
            clsec=page.locator("#hospital-clinical[data-ready=true]");clsec.wait_for(timeout=30000)
            for kind in clhospital:
                clsec.locator("select[name=clinical_category]").select_option(kind)
                detail=clsec.locator('#clinical-dossier-content[data-ready=true][data-kind="'+kind+'"]');detail.wait_for(timeout=30000)
                result=detail.locator("#clinical-dossier-results")
                expected=[x for x in clhospital[kind] if x[1][0].strip().upper()==clccn]
                assert expected and result.locator("tbody tr").count()==min(25,len(expected))
                with page.expect_download() as dl:result.get_by_role("button",name="Export matching clinical source records").click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                assert [(int(x["Source ordinal"]),[x[k] for k in clfields[kind]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals in expected]
                first=expected[0];result.get_by_role("button",name="View clinical source row "+str(first[0]),exact=True).click()
                fields=result.locator(".clinical-row-details > section > .table-scroll tbody tr")
                assert fields.count()==len(clfields[kind])
                for i,v in enumerate(first[1]):
                    cells=fields.nth(i).locator("td")
                    assert cells.nth(0).inner_text()==clfields[kind][i]
                    assert cells.nth(1).inner_text().split()==(v or "Not reported (blank)").split()
                meta=result.locator(".clinical-row-details > section > .facts")
                assert meta.evaluate("(e) => getComputedStyle(e).gridTemplateColumns.split(' ').length")== (1 if width<=650 else 2)
                if width<=650:
                    assert result.locator(".clinical-row-details > section").evaluate("(e) => getComputedStyle(e).paddingLeft")=="10px"
                assert meta.locator("dd").count()==4
                field_region=result.locator(".clinical-row-details > section > .table-scroll")
                clinical_original_field_keyboard(page,field_region,width)
                if kind=="complications-hospital":capture("clinical-dossier-fields-keyboard")
                clinical_original_field_restore(field_region)
                result.locator(".clinical-row-details").scroll_into_view_if_needed();capture("clinical-detail-"+kind)
                detail.locator("input[name=clinical_q]").fill("no-match-clinical-fixture")
                detail.get_by_role("button",name="Apply clinical filters").click()
                assert result.get_by_role("button",name="Export matching clinical source records").is_disabled()
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":clabsent[2],"ccn":clabsent[1]}));ready("facility")
            assert page.locator("#hospital-clinical[data-ready=true]").get_by_text("No matching clinical source rows",exact=False).count()==1
            for kind in clfields:
                page.goto(BASE+"#hospital-clinical?"+urlencode({"kind":kind,"state":clstate if kind.endswith(("-state","-hospital")) else ""}));ready("hospital-clinical")
                result=page.locator("#clinical-research-results")
                expected=clhospital[kind] if kind in clhospital else [x for x in clbench[kind] if not kind.endswith("-state") or x[1][clfields[kind].index("State")]==clstate]
                assert result.locator("tbody tr").count()==min(25,len(expected))
                if width==1440 or kind not in clhospital:
                    with page.expect_download() as dl:result.get_by_role("button",name="Export matching clinical source records").click()
                    with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                    assert [(int(x["Source ordinal"]),[x[k] for k in clfields[kind]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals in expected]
                result.scroll_into_view_if_needed();capture("clinical-research-"+kind)
                if kind=="complications-hospital":
                    first=expected[0];result.get_by_role("button",name="View clinical source row "+str(first[0]),exact=True).click()
                    region=result.locator(".clinical-row-details > section > .table-scroll")
                    fields=region.locator("tbody tr");assert fields.count()==len(clfields[kind])
                    for i,v in enumerate(first[1]):
                        cells=fields.nth(i).locator("td")
                        assert cells.nth(0).inner_text()==clfields[kind][i]
                        assert cells.nth(1).inner_text().split()==(v or "Not reported (blank)").split()
                    clinical_original_field_keyboard(page,region,width)
                    capture("clinical-research-fields-keyboard")
                    clinical_original_field_restore(region)
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":clstate,"ccn":clccn}));ready("facility")
            bad="**/web/cms-hospital-clinical/shards/complications-hospital-"+clstate+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#hospital-clinical[data-ready=error]").count()==1
            assert page.locator("#hospital-hcahps[data-ready=true]").count()==1
            page.unroute(bad)
            clchecks.append({"width":width,"five_dossier_categories_exact_fields_and_exports":True,"five_dossier_original_field_keyboard_regions":True,"research_original_field_keyboard_region":True,"fifteen_research_datasets":True,"ten_benchmark_exports":True,"five_full_state_hospital_exports":width==1440,"missing_provider":True,"corrupt_shard_rejected":True})
            # OAS: every source field, distinct hospital/ASC grains, six native scopes.
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":oasstate,"ccn":oasccn}));ready("facility")
            sec=page.locator("#hospital-oas[data-ready=true]");result=sec.locator("#oas-dossier-results")
            expected=[x for x in oash if x[1][0].strip().upper()==oasccn]
            assert expected and result.locator("tbody tr").count()==min(25,len(expected))
            with page.expect_download() as dl:result.get_by_role("button",name="Export matching OAS source records").click()
            with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
            assert [(int(x["Source ordinal"]),[x[k] for k in oasfields["oas-hopd-hospital"]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals in expected]
            first=expected[0];result.get_by_role("button",name="View OAS source row "+str(first[0]),exact=True).click()
            cells=result.locator(".oas-row-details > section > .table-scroll tbody tr")
            assert cells.count()==19
            for i,v in enumerate(first[1]):
                assert cells.nth(i).locator("td").nth(0).inner_text()==oasfields["oas-hopd-hospital"][i]
                assert cells.nth(i).locator("td").nth(1).inner_text().split()==(v or "Not reported (blank)").split()
            result.locator(".oas-row-details").scroll_into_view_if_needed();capture("oas-dossier-fields")
            sec.locator("input[name=oas_q]").fill("no-match-oas-fixture");sec.get_by_role("button",name="Apply OAS filters").click()
            assert result.get_by_role("button",name="Export matching OAS source records").is_disabled()
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":oasabsent[2],"ccn":oasabsent[1]}));ready("facility")
            assert page.locator("#hospital-oas[data-ready=true]").get_by_text("No matching OAS hospital outpatient source rows",exact=False).count()==1
            for kind in oasfields:
                provider=kind in ("oas-hopd-hospital","oas-asc-facility")
                state=oasstate if provider or kind.endswith("-state") else ""
                page.goto(BASE+"#hospital-outpatient-experience?"+urlencode({"kind":kind,"state":state}));ready("hospital-outpatient-experience")
                result=page.locator("#oas-research-results")
                expected=oasdecode(kind,oasstate if provider else "all")
                if kind.endswith("-state"):expected=[x for x in expected if x[1][0]==oasstate]
                assert result.locator("tbody tr").count()==min(25,len(expected))
                if kind=="oas-asc-facility":assert result.locator("a[href^='#facility']").count()==0
                if width==1440 or not provider:
                    with page.expect_download() as dl:result.get_by_role("button",name="Export matching OAS source records").click()
                    with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                    assert [(int(x["Source ordinal"]),[x[k] for k in oasfields[kind]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals in expected]
                if kind=="oas-asc-facility":
                    first=expected[0];result.get_by_role("button",name="View OAS source row "+str(first[0]),exact=True).click()
                    assert result.locator(".oas-row-details > section > .table-scroll tbody tr").count()==19
                    assert result.locator(".oas-row-details").get_by_text("ASC source-native ID; directory linkage not qualified",exact=True).count()==1
                    assert result.locator(".oas-row-details a[href^='#facility']").count()==0
                result.scroll_into_view_if_needed();capture("oas-research-"+kind)
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":oasstate,"ccn":oasccn}));ready("facility")
            bad="**/web/cms-hospital-oas/shards/oas-hopd-hospital-"+oasstate+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#hospital-oas[data-ready=error]").count()==1
            assert page.locator("#hospital-hcahps[data-ready=true]").count()==1
            page.unroute(bad)
            oaschecks.append({"width":width,"all_six_native_scopes":True,"hospital_19_field_display_and_export":True,"asc_source_identity_not_linked":True,"four_benchmark_exports":True,"two_full_jurisdiction_exports":width==1440,"missing_provider":True,"corrupt_shard_isolated":True})

            # Payment: exact fields, native research, matched and unresolved identity separation.
            def payexport(result,k,expected):
                with page.expect_download() as dl:result.get_by_role("button",name="Export matching payment source records",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                status=lambda g:"one_exact_ccn_state_candidate" if g.startswith("matched-") else "no_exact_ccn_state_candidate" if g.startswith("unmatched-") else "reported_ccn_only_no_state" if g=="ccn-only" else "not_provider_grain"
                assert [(int(x["Source ordinal"]),[x[f] for f in payfields[k]],x["Association status"]) for x in ex]==[(o,[csv_value(v) for v in vs],status(g)) for o,vs,g in expected]
                assert all(x["Dataset ID"]==paym["sources"][k]["dataset_id"] and x["Source SHA-256"]==paym["sources"][k]["source_sha256"] for x in ex)
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":paystate,"ccn":payccn}));ready("facility")
            sec=page.locator("#hospital-payment[data-ready=true]")
            for k in [x for x in payfields if payprovider(x)]:
                sec.locator("select[name=payment_category]").select_option(k)
                content=sec.locator('#payment-dossier-content[data-ready="true"][data-kind="'+k+'"]');content.wait_for()
                expected=[x for x in paydecode(k,"matched-"+paystate) if x[1][payfields[k].index("Facility ID")].strip().upper()==payccn]
                if not expected:
                    assert content.get_by_text("No matching payment source rows for this hospital",exact=False).count()==1
                    continue
                result=content.locator("#payment-dossier-results");assert result.locator("tbody tr").count()==min(25,len(expected))
                payexport(result,k,expected)
                result.get_by_role("button",name="View payment source row "+str(expected[0][0]),exact=True).click()
                cells=result.locator(".payment-row-details > section > .table-scroll tbody tr");assert cells.count()==len(payfields[k])
                for i,v in enumerate(expected[0][1]):
                    assert cells.nth(i).locator("td").nth(0).inner_text()==payfields[k][i]
                    assert cells.nth(i).locator("td").nth(1).inner_text().split()==(v or "Not reported (blank)").split()
                assert result.locator(".payment-row-details > section > .facts").evaluate("(e) => getComputedStyle(e).gridTemplateColumns.split(\' \').length")== (1 if width<=650 else 2)
                result.locator(".payment-row-details").scroll_into_view_if_needed();capture("payment-dossier-"+k)
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":payabsent[2],"ccn":payabsent[1]}));ready("facility")
            assert page.locator("#hospital-payment[data-ready=true]").get_by_text("No matching payment source rows for this hospital",exact=False).count()==1
            for k in payfields:
                provider=payprovider(k)
                state=paystate if provider or k=="payment-mspb-state" else ""
                page.goto(BASE+"#hospital-payment?"+urlencode({"kind":k,"state":state}));ready("hospital-payment")
                result=page.locator("#payment-research-results")
                groups=["matched-"+state,"unmatched-"+state] if provider else ["ccn-only" if k=="payment-mspb-precision" else "all"]
                expected=sorted([x for g in groups for x in paydecode(k,g)],key=lambda x:x[0])
                if k=="payment-mspb-state":expected=[x for x in expected if x[1][payfields[k].index("State")].strip().upper()==state]
                assert result.locator("tbody tr").count()==min(25,len(expected))
                if not provider:assert result.locator("a[href^='#facility']").count()==0
                if expected and (width==1440 or not provider):payexport(result,k,expected)
                if expected:
                    result.get_by_role("button",name="View payment source row "+str(expected[0][0]),exact=True).click()
                    assert result.locator(".payment-row-details > section > .table-scroll tbody tr").count()==len(payfields[k])
                    assert result.locator(".payment-row-details > section > .facts").evaluate("(e) => getComputedStyle(e).gridTemplateColumns.split(\' \').length")== (1 if width<=650 else 2)
                    result.locator(".payment-row-details").scroll_into_view_if_needed();capture("payment-research-"+k)
                if k=="payment-mspb-precision":
                    assert result.locator(".payment-row-details").get_by_text("CCN only; no reported state or qualified directory association",exact=True).count()==1
                    assert result.locator(".payment-row-details a[href^='#facility']").count()==0
            uk=payunmatched["dataset"];us=payunmatched["group"][-2:]
            page.goto(BASE+"#hospital-payment?"+urlencode({"kind":uk,"state":us}));ready("hospital-payment")
            page.locator("select[name=payment_association]").select_option("no_exact_ccn_state_candidate")
            page.get_by_role("button",name="Apply payment filters",exact=True).click()
            result=page.locator("#payment-research-results");unmatched=paydecode(uk,"unmatched-"+us)
            assert unmatched and result.locator("a[href^='#facility']").count()==0
            payexport(result,uk,unmatched)
            page.locator("input[name=payment_q]").fill("no-match-payment-fixture");page.get_by_role("button",name="Apply payment filters",exact=True).click()
            assert result.get_by_role("button",name="Export matching payment source records").is_disabled()
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":paystate,"ccn":payccn}));ready("facility")
            bad="**/web/cms-hospital-payment/shards/payment-mspb-hospital-matched-"+paystate+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#hospital-payment[data-ready=error]").count()==1
            assert page.locator("#hospital-oas[data-ready=true]").count()==1
            page.unroute(bad)
            paychecks.append({"width":width,"eight_dossier_program_choices":True,"all_fifteen_research_scopes":True,"source_field_display_and_export":True,"unmatched_and_ccn_only_not_linked":True,"missing_and_corrupt_isolated":True,"full_jurisdiction_exports":width==1440})

            # PCH and supplemental clinical programs: exact hospital scope, all original fields and benchmark grains.
            def aqexport(result,k,expected):
                with page.expect_download() as dl:result.get_by_role("button",name="Export matching additional quality source records",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                assert [(int(x["Source ordinal"]),[x[f] for f in aqfields[k]]) for x in ex]==[(o,[csv_value(v) for v in vs]) for o,vs in expected]
                assert all(x["Dataset ID"]==aqsources[k]["dataset_id"] and x["Source SHA-256"]==aqsources[k]["source_sha256"] for x in ex)
            def aqdetail(result,k,row):
                result.get_by_role("button",name="View additional quality source row "+str(row[0]),exact=True).click()
                cells=result.locator(".additional-quality-fields tbody tr");assert cells.count()==len(aqfields[k])
                for i,v in enumerate(row[1]):
                    assert cells.nth(i).locator("td").nth(0).inner_text()==aqfields[k][i]
                    assert cells.nth(i).locator("td").nth(1).inner_text().split()==(v or "Not reported (blank)").split()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            for (state,ccn),kinds in aqfixtures.items():
                page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":state,"ccn":ccn}));ready("facility")
                sec=page.locator("#hospital-additional-quality[data-ready=true]")
                assert sec.locator("select[name=additional_quality_category] option").count()==11
                for k in kinds:
                    sec.locator("select[name=additional_quality_category]").select_option(k)
                    content=sec.locator('#additional-quality-dossier-content[data-ready="true"][data-kind="'+k+'"]');content.wait_for()
                    expected=[x for x in aqdecode(k,state) if x[1][aqfields[k].index("Facility ID")].strip().upper()==ccn];assert expected
                    result=content.locator("#additional-quality-dossier-results")
                    assert result.locator("tbody tr").count()==min(25,len(expected))
                    aqexport(result,k,expected);aqdetail(result,k,expected[0])
                    result.locator(".additional-quality-row-details").scroll_into_view_if_needed();capture("additional-quality-dossier-"+k)
            for k in aqfields:
                provider=aqhospital(k);state=aqstates[k] if provider else ""
                if k.endswith("-state"):
                    reference=aqdecode(k);state=reference[0][1][aqfields[k].index("State")]
                page.goto(BASE+"#hospital-additional-quality?"+urlencode({"kind":k,"state":state}));ready("hospital-additional-quality")
                result=page.locator("#additional-quality-research-results");expected=aqdecode(k,state)
                if k.endswith("-state"):expected=[x for x in expected if x[1][aqfields[k].index("State")]==state]
                assert expected and result.locator("tbody tr").count()==min(25,len(expected))
                if not provider:assert result.locator("a[href^='#facility']").count()==0
                if width==1440 or not provider:aqexport(result,k,expected)
                aqdetail(result,k,expected[0]);result.locator(".additional-quality-row-details").scroll_into_view_if_needed();capture("additional-quality-research-"+k)
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":aqstate,"ccn":aqccn}));ready("facility")
            sec=page.locator("#hospital-additional-quality[data-ready=true]")
            sec.locator("input[name=additional_quality_q]").fill("no-match-additional-quality-fixture");sec.get_by_role("button",name="Apply additional quality filters",exact=True).click()
            assert sec.get_by_role("button",name="Export matching additional quality source records",exact=True).is_disabled()
            bad="**/web/cms-hospital-supplemental/shards/"+aqmaternal+"-matched-"+aqstate+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#hospital-additional-quality[data-ready=error]").count()==1
            assert page.locator("#hospital-payment[data-ready=true]").count()==1
            page.unroute(bad)
            aqchecks.append({"width":width,"eleven_hospital_dossier_scopes":True,"eighteen_native_research_scopes":True,"exact_source_fields_and_dossier_exports":True,"seven_benchmark_exports":True,"full_hospital_jurisdiction_exports":width==1440,"corrupt_shard_isolated":True,"no_match_filter":True})


            # New ASC/IPF native routes: full fields, all populations, exports and exact link boundary.
            def cexport(result,k,expected):
                with page.expect_download() as dl:result.get_by_role("button",name="Export matching ASC/IPF source records",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                assert [(int(x["Source ordinal"]),[x[f] for f in cfields[k]]) for x in ex]==[(o,[csv_value(v) for v in vs]) for o,vs,_ in expected]
                assert all(x["Dataset ID"]==cm["sources"][k]["dataset_id"] and x["Source SHA-256"]==cm["sources"][k]["source_sha256"] for x in ex)
            def cdetail(result,k,row):
                result.get_by_role("button",name="View ASC/IPF source row "+str(row[0]),exact=True).click()
                metadata=result.locator(".catalog-row-details > section > .facts")
                assert metadata.count()==2
                for i in range(metadata.count()):
                    assert metadata.nth(i).evaluate("(e) => getComputedStyle(e).gridTemplateColumns.split(' ').length")== (1 if width<=650 else 2)
                cells=result.locator(".catalog-fields tbody tr")
                assert cells.count()==len(cfields[k])
                for i,v in enumerate(row[1]):
                    assert cells.nth(i).locator("td").nth(0).inner_text()==cfields[k][i]
                    assert cells.nth(i).locator("td").nth(1).inner_text().split()==(v or "Not reported (blank)").split()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            for k,expected in crows.items():
                if k==asck:
                    delivery=[]
                    def asc_response(response):
                        if "/cms-held-factual-asc/" in response.url and response.status>=400:
                            delivery.append((response.url.rsplit("/",1)[-1].split("?")[0],response.status))
                    def asc_failure(request):
                        if "/cms-held-factual-asc/" in request.url:
                            delivery.append((request.url.rsplit("/",1)[-1].split("?")[0],request.failure))
                    page.on("response",asc_response)
                    page.on("requestfailed",asc_failure)
                    try:
                        page.goto(BASE+"#hospital-catalog-quality?"+urlencode({"kind":k}))
                        page.locator(f'main section[data-catalog-kind="{k}"],main[data-ready="error"]').first.wait_for(timeout=30000)
                        if page.locator('main[data-ready="error"]').count():
                            raise AssertionError("ASC source view failed closed")
                        ready("hospital-catalog-quality")
                    except Exception as exc:
                        capture("catalog-asc-facility-unready")
                        state=page.locator("main").get_attribute("data-ready")
                        visible=page.locator("main .error, #catalog-asc-loading").all_text_contents()
                        raise AssertionError(f"ASC facility verification at width {width}; ready={state}; detail={visible}; delivery={delivery[-12:]}") from exc
                    finally:
                        page.remove_listener("response",asc_response)
                        page.remove_listener("requestfailed",asc_failure)
                else:
                    page.goto(BASE+"#hospital-catalog-quality?"+urlencode({"kind":k}));ready("hospital-catalog-quality")
                result=page.locator("#catalog-research-results")
                assert result.locator("tbody tr").count()==min(25,len(expected))
                if k!=ck:assert result.locator("a[href^='#facility']").count()==0
                cexport(result,k,expected);cdetail(result,k,expected[0])
                result.locator(".catalog-row-details").scroll_into_view_if_needed();capture("catalog-research-"+k)
            # State scope, explicit withheld field, no fabricated provider link, empty results and corrupt shard isolation.
            page.goto(BASE+"#hospital-catalog-quality?"+urlencode({"kind":asck,"state":ascstate}));ready("hospital-catalog-quality")
            result=page.locator("#catalog-research-results")
            assert result.locator("tbody tr").count()==min(25,len(ascstate_rows))
            assert result.locator("a[href^='#facility']").count()==0
            cexport(result,asck,ascstate_rows);cdetail(result,asck,ascstate_rows[0])
            assert result.get_by_text("NPI — organizational identity not qualified",exact=True).count()==1
            assert result.locator(".catalog-fields tbody tr").count()==46
            capture("catalog-asc-facility-state")
            page.locator("input[name=catalog_q]").fill("no-match-asc-factual-fixture")
            page.get_by_role("button",name="Apply ASC/IPF filters",exact=True).click()
            assert result.get_by_role("button",name="Export matching ASC/IPF source records",exact=True).is_disabled()
            abad="**/web/cms-held-factual-asc/shards/"+asck+"-unmatched-"+ascstate+".json?*"
            page.route(abad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("error")
            page.unroute(abad)
            page.goto(BASE+"#hospital-catalog-quality?"+urlencode({"kind":ck,"state":cunmatched[0][2][-2:]}));ready("hospital-catalog-quality")
            result=page.locator("#catalog-research-results")
            page.locator("input[name=catalog_q]").fill(cunmatched[0][1][cfields[ck].index("Facility ID")])
            page.get_by_role("button",name="Apply ASC/IPF filters",exact=True).click()
            row=result.locator("tbody tr").filter(has=page.get_by_role("button",name="View ASC/IPF source row "+str(cunmatched[0][0]),exact=True))
            assert row.count()==1 and row.locator("a[href^='#facility']").count()==0
            cdetail(result,ck,cunmatched[0]);capture("catalog-unmatched")
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":cstate,"ccn":cccn}));ready("facility")
            sec=page.locator("#hospital-catalog-quality[data-ready=true]");result=sec.locator("#catalog-dossier-results")
            expected=[x for x in crows[ck] if x[2]=="matched-"+cstate and x[1][cfields[ck].index("Facility ID")].strip().upper()==cccn]
            assert expected;cexport(result,ck,expected);cdetail(result,ck,expected[0]);result.locator(".catalog-row-details").scroll_into_view_if_needed();capture("catalog-dossier")
            sec.locator("input[name=catalog_q]").fill("no-match-catalog-fixture");sec.get_by_role("button",name="Apply ASC/IPF filters",exact=True).click()
            assert result.get_by_role("button",name="Export matching ASC/IPF source records",exact=True).is_disabled()
            bad="**/web/cms-hospital-catalog/shards/"+ck+"-matched-"+cstate+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#hospital-catalog-quality[data-ready=error]").count()==1
            assert page.locator("#hospital-payment[data-ready=true]").count()==1
            page.unroute(bad)
            cchecks.append({"width":width,"five_research_scopes":True,"asc_facility_state_export":True,"asc_withheld_npi":True,"asc_corrupt_shard_rejected":True,"full_population_exports":True,"all_source_fields":True,"unmatched_not_linked":True,"dossier_export_and_corrupt_shard_isolated":True})
            # All twelve new source populations; full national exports at 1440px, scoped large-provider exports at other widths.
            def final_export(result,k,expected):
                with page.expect_download() as dl:result.get_by_role("button",name="Export matching final catalog source records",exact=True).click()
                with open(dl.value.path(),newline="",encoding="utf-8") as file:ex=list(csv.DictReader(file))
                assert [(int(x["Source ordinal"]),[x[f] for f in final_fields[k]]) for x in ex]==[(o,[csv_value(v) for v in vals]) for o,vals,_ in expected]
                assert all(x["Dataset ID"]==final_sources[k]["dataset_id"] and x["Source SHA-256"]==final_sources[k]["source_sha256"] for x in ex)
                if k==update_key:
                    for row,(_,vals,_) in zip(ex,expected):
                        assert [row[f+" — cell disposition"] for f in final_fields[k]]==["guard_withheld" if v is None else "publisher_blank" if v=="" else "published_literal" for v in vals]
            def final_detail(result,k,row):
                result.get_by_role("button",name="View final catalog source row "+str(row[0]),exact=True).click()
                cells=result.locator(".final-catalog-fields tbody tr");assert cells.count()==len(final_fields[k])
                for i,v in enumerate(row[1]):
                    assert cells.nth(i).locator("td").nth(0).inner_text()==final_fields[k][i]
                    expected="Withheld — publication guard" if v is None else "Not reported (blank)" if v=="" else v
                    assert cells.nth(i).locator("td").nth(1).inner_text().split()==expected.split()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1")
            for k,rows in final_rows.items():
                state=final_state if k in final_hospital and width!=1440 else ""
                expected=[r for r in rows if r[2].endswith("-"+state)] if state else rows
                transient_cases={
                    "remaining-spending-claim":("structured","matched-VA"),
                    "remaining-psi-precision":("structured","matched-VT"),
                    "remaining-vha-timely":("vha","vha-unlinked-OK"),
                    "remaining-vha-behavioral":("vha","vha-unlinked-OK"),
                }
                transient_503=not args.live and width==1440 and k in transient_cases
                if transient_503:
                    folder,shard=transient_cases[k]
                    assert any(row[2]==shard for row in rows)
                    transient_calls=[]
                    transient_path=f"**/web/cms-hospital-remaining-{folder}/shards/{k}-{shard}.json?*"
                    def transient_response(route):
                        transient_calls.append(route.request.url)
                        if len(transient_calls)==1:route.fulfill(status=503,body="Temporary unavailable")
                        else:route.continue_()
                    page.goto("about:blank")
                    page.route(transient_path,transient_response)
                page.goto(BASE+"#hospital-final-catalog?"+urlencode({"kind":k,"state":state}));ready("hospital-final-catalog")
                if transient_503:
                    page.unroute(transient_path)
                    assert len(transient_calls)==2 and transient_calls[0]==transient_calls[1],transient_calls
                result=page.locator("#final-catalog-research-results")
                assert expected and result.locator("tbody tr").count()==min(25,len(expected))
                if k not in final_hospital:assert result.locator("a[href^='#facility']").count()==0
                final_export(result,k,expected);final_detail(result,k,expected[0])
                result.locator(".final-catalog-row-details").scroll_into_view_if_needed();capture("final-catalog-research-"+k)
            # Candidate-only injected failure controls. The live suite remains uninjected.
            if not args.live and width==1440:
                spending_va="**/web/cms-hospital-remaining-structured/shards/remaining-spending-claim-matched-VA.json?*"
                for code,body,expected_calls,message in ((503,"Temporary unavailable",2,"Source unavailable"),(404,"Missing",1,"Source unavailable"),(200,"{}",1,"Source edition changed")):
                    failure_calls=[]
                    def spending_failure(route):
                        failure_calls.append(route.request.url)
                        route.fulfill(status=code,body=body)
                    page.goto("about:blank")
                    page.route(spending_va,spending_failure)
                    page.goto(BASE+"#hospital-final-catalog?kind=remaining-spending-claim&state=VA")
                    ready("error")
                    assert page.get_by_text(message,exact=False).count()==1
                    assert len(failure_calls)==expected_calls and len(set(failure_calls))==1,failure_calls
                    assert page.get_by_role("button",name="Export matching final catalog source records",exact=True).count()==0
                    page.unroute(spending_va)
            # Explicit guard-withheld cell display: first withheld filename occurs on page 3.
            page.goto(BASE+"#hospital-final-catalog?kind="+update_key);ready("hospital-final-catalog")
            result=page.locator("#final-catalog-research-results")
            withheld=next(r for r in final_rows[update_key] if None in r[1])
            for _ in range((withheld[0]-1)//25):result.get_by_role("button",name="Next",exact=True).click()
            final_detail(result,update_key,withheld)
            assert result.locator(".final-catalog-fields").get_by_text("Withheld — publication guard",exact=True).count()==sum(v is None for v in withheld[1])
            capture("final-catalog-update-withheld")
            # No invented hospital association for unmatched source rows.
            spending=final_hospital[1];unmatched=next(r for r in final_rows[spending] if r[2].startswith("unmatched-"))
            ust,uccn=final_provider_key(spending,unmatched)
            page.goto(BASE+"#hospital-final-catalog?"+urlencode({"kind":spending,"state":ust}));ready("hospital-final-catalog")
            result=page.locator("#final-catalog-research-results")
            page.locator("input[name=final_catalog_q]").fill(uccn);page.get_by_role("button",name="Apply final catalog filters",exact=True).click()
            row=result.locator("tbody tr").filter(has=page.get_by_role("button",name="View final catalog source row "+str(unmatched[0]),exact=True))
            assert row.count()==1 and row.locator("a[href^='#facility']").count()==0
            final_detail(result,spending,unmatched);capture("final-catalog-spending-unmatched")
            # Exact matched dossier rows and independently isolated corrupt shard.
            page.goto(BASE+"#facility?"+urlencode({"source":"hospital","state":final_state,"ccn":final_ccn}));ready("facility")
            for k in final_hospital:
                sub=page.locator("#final-catalog-dossier-"+k+"[data-ready=true]")
                result=sub.locator("#final-catalog-dossier-results-"+k)
                expected=[r for r in final_rows[k] if r[2]=="matched-"+final_state and final_provider_key(k,r)==(final_state,final_ccn)]
                assert expected;final_export(result,k,expected);final_detail(result,k,expected[0])
                result.locator(".final-catalog-row-details").scroll_into_view_if_needed();capture("final-catalog-dossier-"+k)
            page.locator("#final-catalog-dossier-"+spending+" input[name=final_catalog_q]").fill("no-match-final-catalog-fixture")
            page.locator("#final-catalog-dossier-"+spending).get_by_role("button",name="Apply final catalog filters",exact=True).click()
            assert page.locator("#final-catalog-dossier-"+spending).get_by_role("button",name="Export matching final catalog source records",exact=True).is_disabled()
            bad="**/web/"+final_roots[spending]+"/shards/"+spending+"-matched-"+final_state+".json?*"
            page.route(bad,lambda route:route.fulfill(status=200,body="{}"));page.reload();ready("facility")
            assert page.locator("#final-catalog-dossier-"+spending+"[data-ready=error]").count()==1
            assert page.locator("#final-catalog-dossier-"+final_hospital[0]+"[data-ready=true]").count()==1
            assert page.locator("#hospital-payment[data-ready=true]").count()==1
            page.unroute(bad)
            final_checks.append({"width":width,"twelve_native_research_scopes":True,"full_national_exports":width==1440,"all_source_fields":True,"guard_withheld_cells_distinct_from_publisher_blank":True,"unmatched_not_linked":True,"two_exact_hospital_dossier_exports":True,"corrupt_shard_isolation":True,"no_match_filter":True,"candidate_spending_503_recovery_controls":not args.live and width==1440})
            page.goto(BASE+"#evidence");ready("evidence")
            page.route("**/web/public-directory/hospital.json?*",lambda route:route.fulfill(status=200,body="{}"))
            page.reload();ready("evidence")
            page.goto(BASE+"#directory?source=hospital");ready("error")
            assert page.get_by_text("Source edition changed",exact=False).count()==1
            assert not errors,errors
            ctx.close()
        b.close()
    (OUT/"report.json").write_text(json.dumps({"widths":list(widths),"scope":"canonical client workspace candidate, legacy recovery retained","mode":"ordinary_live" if args.live else "candidate","entry_checks":entries,"layout_checks":layout_checks,"dossier_skip_checks":dossier_skip_checks,"system_checks":system_checks,"commercial_criterion_checks":commercial_criterion_checks,"dialysis_exact_dossier_checks":dialysis_exact_dossier_checks,"opo_timeline_checks":opo_timeline_checks,"hpt_exact_checks":hpt_exact_checks,"asc_event_checks":asc_event_checks,"regulatory_checks":regulatory_checks,"hospital_qcor_checks":hospital_qcor_checks,"hospital_water_guidance_checks":water_guidance_checks,"woodhull_procurement_checks":woodhull_procurement_checks,"extension_qcor_checks":extension_qcor_checks,"certification_checks":certification_checks,"survey_registry_checks":survey_registry_checks,"emtala_checks":emtala_checks,"hpt_checks":hpt_checks,"cmp_checks":cmp_checks,"public_notice_checks":public_notice_checks,"hospital_notice_timeline_checks":hospital_notice_timeline_checks,"saved_notice_checks":saved_notice_checks,"opo_checks":opo_checks,"clia_checks":clia_checks,"cah_checks":cah_checks,"saved_survey_checks":saved_survey_checks,"hospital_general_checks":hgchecks,"hcahps_checks":hcchecks,"clinical_checks":clchecks,"oas_checks":oaschecks,"payment_checks":paychecks,"additional_quality_checks":aqchecks,"catalog_quality_checks":cchecks,"final_catalog_checks":final_checks,"status":"PASS"},indent=2))
finally:
    if server:server.terminate();server.wait(timeout=5)
    if mount:mount.cleanup()
