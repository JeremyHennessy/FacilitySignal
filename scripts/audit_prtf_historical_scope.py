"""Bounded aggregate comparison of the historical CMS PRTF workbook and reduced FS-029.

The published historical workbook remains a separate edition. Never retain text,
patient details, provider records, event IDs, dates, cell samples or affiliations.
No admission of survey authority, no credentials, no row output and no retries.
"""
from collections import Counter
from datetime import date, datetime, time
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.request import build_opener
from zipfile import ZipFile
import openpyxl
from scripts import audit_asc_publisher_archives as publisher
from scripts import audit_qcor_public_private_boundaries as q
from scripts.audit_qcor_public_private_boundaries import require

URL = ("https://www.cms.gov/files/document/psychiatric-residential-treatment-facilities-"
       "2567-full-text-statement-deficiencies-cy-2016-2023q2.xlsx")
ID = "FS-029"
FIRST = date(2016,1,1)
LAST = date(2023,6,30)
CAP = 32 * 1024**2
HEADINGS = ({"ccn","facilityid","providernumber","provnum","providernum"},
            {"eventid","surveyeventid"},{"inspectiondate","surveydate","surveyexitdate"})


def inventory():
    register = json.loads((q.ROOT/q.REGISTER).read_bytes())
    entry = register["prtf_alternate_historical_publisher_workbook_discovery_20261213"]
    require(entry["publisher_link"] == URL and entry["source_id"] == ID, "official historical edition")
    paths = ["research/azure_archive_inventory_20261126.json","docs/storage_coverage_reconciliation_20261126.json",
             "research/product_data_utilization_20261201.json","research/qcor_prtf_field_recovery_receipt_20261204.json",
             "research/private_source_register_receipt_map_20261126.json"]
    results = {}
    for path in paths:
        data = (q.ROOT/path).read_bytes()
        results[path] = dict(sha256=sha256(data).hexdigest(), exact_url=data.lower().count(URL.encode()),
                             basename=data.lower().count(URL.rsplit("/",1)[-1].encode()))
    return results


def baseline():
    base = q.ROOT/"web/cms-qcor-extension"
    m = q.pinned(base/"manifest.json", {"sha256":q.MANIFEST})
    proof = q.reduced(base,m,ID)
    require(proof["rows"] == 3458 and proof["exact_event_groups"] == 987, "reduced edition")
    keys = Counter()
    for name,pin in m["shards"].items():
        if not name.startswith(ID+"-"):
            continue
        pack = q.pinned(base/"shards"/(name+".json"),pin)
        for provider,value in pack["records"].items():
            for _,event,day,_ in value["rows"]:
                if FIRST <= date.fromisoformat(day) <= LAST:
                    keys[provider,event,day] += 1
    return keys


def key(provider,event,day):
    if type(provider) is not str or not re.fullmatch("[0-9]{2}L[0-9]{3}",provider):
        raise ValueError("provider")
    if type(event) is not str or len(event)>32 or not re.fullmatch("[A-Z0-9]+(?:-[A-Z0-9]+)*",event):
        raise ValueError("event")
    try:
        if type(day) is datetime and day.time()==time():
            day = day.date()
        if type(day) is str and re.fullmatch("[0-9]{4}-[0-9]{2}-[0-9]{2}",day):
            day = date.fromisoformat(day)
        if type(day) is str and re.fullmatch("[0-9]{1,2}/[0-9]{1,2}/[0-9]{4}",day):
            day = datetime.strptime(day,"%m/%d/%Y").date()
        if type(day) is not date:
            raise ValueError
    except ValueError:
        raise ValueError("calendar") from None
    if not FIRST <= day <= LAST:
        raise ValueError("out_of_period")
    return provider,event,day.isoformat()


def compare(records,expected):
    rows = iter(records)
    first = next(rows)
    require(1<=len(first)<=128,"header count")
    summary = publisher.headers([first])
    names = [re.sub("[^a-z0-9]","",str(v).casefold()) for v in first]
    selectors = [[i for i,k in enumerate(names) if k in group] for group in HEADINGS]
    if not all(len(x)==1 for x in selectors):
        return dict(summary, status="AMBIGUOUS_OR_UNMATCHED_HEADER")
    columns = [x[0] for x in selectors]
    found, excluded = Counter(),Counter()
    for index,row in enumerate(rows,1):
        require(index<=100000 and len(row)<=128,"comparison bounds")
        try:
            found[key(*(row[i] if i<len(row) else None for i in columns))]+=1
        except ValueError as e:
            require(str(e) in ("provider","event","calendar","out_of_period"),"unknown key failure")
            excluded[str(e)]+=1
    common = found.keys() & expected.keys()
    return dict(summary,status="HISTORICAL_KEYS_ONLY",rows=sum(found.values())+sum(excluded.values()),
                excluded_first_reason=excluded, exact_triples=len(found), qualifying_rows=sum(found.values()),
                matched=len(common), same_multiplicity=sum(found[k]==expected[k] for k in common),
                unmatched=len(found)-len(common), reduced_only=len(expected)-len(common))


def inspect(raw,expected):
    require(0<len(raw)<=CAP and raw.startswith(b"PK"),"bounded xlsx")
    with ZipFile(io.BytesIO(raw)) as z:
        members = publisher.bounded(z,[240*1024**2],800)
        require("xl/workbook.xml" in z.namelist() and
                not any(x.filename.endswith(".bin") or "externalLinks/" in x.filename for x in members),
                "static workbook only")
    wb = openpyxl.load_workbook(io.BytesIO(raw),read_only=True,data_only=False,keep_links=False)
    try:
        require(1<=len(wb.worksheets)<=8,"worksheet count")
        evidence=[]
        for ws in wb.worksheets:
            require((ws.max_row or 0)<=100001 and (ws.max_column or 0)<=128, "worksheet bounds")
            ws.reset_dimensions()
            evidence.append(compare(ws.iter_rows(values_only=True),expected))
        return dict(members=len(members), sheets=evidence)
    finally:
        wb.close()


def main(env):
    run = env["GITHUB_RUN_ID"]
    commit = env["GITHUB_SHA"]
    require(env.get("GITHUB_WORKFLOW_REF")=="JeremyHennessy/FacilitySignal/.github/workflows/hospital-statement-review.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME")=="push" and env["GITHUB_REPOSITORY"]=="JeremyHennessy/FacilitySignal"
            and env["GITHUB_JOB"]=="prtf" and env["GITHUB_REF"]=="refs/heads/main" and env["GITHUB_RUN_ATTEMPT"]=="1"
            and not any(env.get(k) for k in ("GH_TOKEN","GITHUB_TOKEN","AZURE_STORAGE_KEY"))
            and re.fullmatch("[0-9]+",run) and re.fullmatch("[0-9a-f]{40}",commit),"trusted one-time origin")
    prior = inventory()
    expected = baseline()
    result=dict(run=run,commit=commit,url=URL,inventory=prior,public_rows_admitted=0,authority_verified=False,
                reduced_event_groups_in_window=len(expected),reduced_rows_in_window=sum(expected.values()),
                held_observations=3467,azure_writes=0,requests=0)
    if any(a["basename"] or a["exact_url"] for a in prior.values()):
        result.update(status="REVIEW_ARCHIVE_MATCH_FIRST")
    else:
        result.update(requests=1)
        try:
            with build_opener(publisher.NoRedirect()).open(URL,timeout=90) as response:
                require(response.status==200 and response.url==URL,"literal publisher path")
                raw=response.read(CAP+1)
            require(0<len(raw)<=CAP,"file size")
            result.update(http=200,bytes=len(raw),sha256=sha256(raw).hexdigest())
            result.update(inspection=inspect(raw,expected),status="HISTORICAL_WORKBOOK_INSPECTED_SCOPE_HELD")
        except HTTPError as e:
            result.update(status="HTTP_HOLD",http=e.code)
        except (OSError,URLError):
            result.update(status="TRANSPORT_HOLD")
        except Exception as e:
            result.update(status="WORKBOOK_HOLD",failure_type=type(e).__name__)
    with (Path(env["RUNNER_TEMP"])/"prtf-aggregate.json").open("x") as f:
        json.dump(result,f,sort_keys=True)


if __name__=="__main__":
    main(os.environ)
