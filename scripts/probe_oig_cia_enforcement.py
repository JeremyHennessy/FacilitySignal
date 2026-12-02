"""Bounded OIG CIA enforcement index aggregate qualification; no identity retention.

Separate grain from agreement index. Never infer current compliance, amounts,
or facility links from a publisher action listing. No detail-page requests.
"""
import collections
import datetime
import hashlib
import json
import re
import urllib.error
import urllib.request
from scripts.probe_oig_cia_index import Visible, NoRedirect, ContractError

BASE = "https://oig.hhs.gov/fraud/enforcement/"
FILTER = "type=cia-reportable-events&type=stipulated-penalties-and-material-breaches"
LIMIT = 2 * 1024 * 1024
TOTAL = 101
TARGET = ("CIA Reportable Events", "Stipulated Penalties and Material Breaches")
TAGS = TARGET + ("Child Support", "CMP and Affirmative Exclusions", "COVID-19",
                 "Criminal and Civil Actions", "EMTALA/Patient Dumping",
                 "Fraud Self-Disclosures", "Grant and Contractor Fraud Self-Disclosures",
                 "State Enforcement Agencies")
HEADER = re.compile(r"Showing\s+(\d+)\s*[–—-]\s*(\d+)\s+of\s+([\d,]+)\s+actions\s+Sorted by date", re.I)
MONTHS = {"Jan":1,"Feb":2,"Mar":3,"Apr":4,"May":5,"Jun":6,
          "Jul":7,"Aug":8,"Sep":9,"Oct":10,"Nov":11,"Dec":12}
MONTH = r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.?"
TAG = "(?:" + "|".join(map(re.escape, TAGS)) + ")"
META = re.compile(r"\b(" + MONTH + r")\s+(\d{1,2}),?\s+(\d{4})\s+(" + TAG + r"(?:\s+" + TAG + r")*)")
TAG_RE = re.compile(TAG)

def qualify(raw, page):
    if type(page) is not int or not 1 <= page <= 6:
        raise ContractError("page_scope")
    if not raw or len(raw) > LIMIT:
        raise ContractError("byte_bound")
    parser = Visible()
    try:
        parser.feed(raw.decode("utf-8", errors="strict"))
        parser.close()
    except UnicodeError:
        raise ContractError("encoding") from None
    flat = " ".join(" ".join(parser.parts).split())
    headers = list(HEADER.finditer(flat))
    if len(headers) != 1:
        raise ContractError("page_header")
    first, last, total = (int(x.replace(",", "")) for x in headers[0].groups())
    if (first, last, total) != ((page-1)*20+1, min(page*20,TOTAL), TOTAL):
        raise ContractError("page_range_or_catalog_changed")
    matches = list(META.finditer(flat[headers[0].end():]))
    if len(matches) != last-first+1:
        raise ContractError("metadata_count")
    tags = collections.Counter()
    years = collections.Counter()
    scopes = collections.Counter()
    previous = None
    for month, day, year, labels in (m.groups() for m in matches):
        try:
            date = datetime.date(int(year), MONTHS[month[:3]], int(day))
        except (ValueError, KeyError):
            raise ContractError("date_domain") from None
        if previous is not None and date > previous:
            raise ContractError("date_order")
        previous = date
        values = TAG_RE.findall(labels)
        if len(set(values)) != len(values) or not set(values).intersection(TARGET):
            raise ContractError("tag_scope")
        tags.update(values)
        years[str(date.year)] += 1
        scopes["both_target_tags" if all(t in values for t in TARGET) else
               "reportable_only" if TARGET[0] in values else "stipulated_only"] += 1
    return {"status":"PASS_AGGREGATE_ONLY","page":page,"first":first,"last":last,
            "catalog_advertised_count":total,"page_observations":len(matches),
            "publisher_tags":dict(tags),"target_tag_partition":dict(scopes),
            "action_date_years":dict(years),"source_bytes":len(raw),
            "source_sha256":hashlib.sha256(raw).hexdigest(),
            "retained_rows":0,"retained_titles_or_names":0,"confirmed_facility_links":0,
            "azure_writes":0,"public_promotion":False}

def fetch_page(page):
    if type(page) is not int or not 1 <= page <= 6:
        raise ContractError("page_scope")
    url = BASE + "?" + (f"page={page}&" if page != 1 else "") + FILTER
    opener = urllib.request.build_opener(NoRedirect())
    with opener.open(urllib.request.Request(url, headers={"Accept":"text/html","Accept-Encoding":"identity"}), timeout=25) as response:
        if response.geturl() != url or response.headers.get_content_type() != "text/html" or response.headers.get("Content-Encoding") not in (None,"identity"):
            raise ContractError("transport_contract")
        return qualify(response.read(LIMIT+1),page)

def batch(fetch=fetch_page):
    counters = {k:collections.Counter() for k in ("publisher_tags","target_tag_partition","action_date_years")}
    hashes=set()
    rows=size=0
    for page in range(1,7):
        result=fetch(page)
        if (result["page"],result["first"],result["last"],result["catalog_advertised_count"]) != (page,(page-1)*20+1,min(page*20,TOTAL),TOTAL):
            raise ContractError("batch_range")
        if result["source_sha256"] in hashes:
            raise ContractError("duplicate_page_bytes")
        hashes.add(result["source_sha256"])
        rows+=result["page_observations"]
        size+=result["source_bytes"]
        for key in counters:
            counters[key].update(result[key])
        print(json.dumps(result,sort_keys=True),flush=True)
    if rows!=TOTAL or any(sum(counters[k].values())!=rows for k in ("target_tag_partition","action_date_years")):
        raise ContractError("batch_reconciliation")
    return {"status":"PASS_AGGREGATE_ONLY","pages":6,"page_observations":rows,
            "source_bytes":size,**{k:dict(v) for k,v in counters.items()},
            "snapshot_consistency_established":False,"distinct_actions_established":False,
            "retained_rows":0,"confirmed_facility_links":0,"azure_writes":0,"public_promotion":False}

def main():
    try:
        print(json.dumps(batch(),sort_keys=True),flush=True)
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code,"azure_writes":0}))
        return 1
    except (ContractError,urllib.error.URLError,TimeoutError) as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc,ContractError) else "transport","azure_writes":0}))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
