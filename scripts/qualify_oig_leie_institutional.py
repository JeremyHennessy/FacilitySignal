"""Bounded FS-078 publisher qualification. No personal rows retained or emitted.

The full monthly LEIE is a snapshot, not a historical event ledger. Project only
unambiguous business-field candidates with a closed legal-form suffix. No
provider association, current-status inference, public release, or Azure writes.
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import re
import urllib.parse
import urllib.request
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path

INDEX = "https://oig.hhs.gov/exclusions/leie-database-supplement-downloads/"
EDITION = "10-2026 Updated LEIE Database"
UPDATE = "11-10-2026"
HOSTS = {"oig.hhs.gov", "www.oig.hhs.gov"}
CSV_PATH = "/exclusions/downloadables/UPDATED.csv"
MAX_BYTES = 40_000_000
MAX_ROWS = 250_000
HEADER = ("LASTNAME","FIRSTNAME","MIDNAME","BUSNAME","GENERAL","SPECIALTY",
          "UPIN","NPI","DOB","ADDRESS","CITY","STATE","ZIP","EXCLTYPE",
          "EXCLDATE","REINDATE","WAIVERDATE","WVRSTATE")
LEGAL = re.compile(r"\b(?:INC|INCORPORATED|CORP|CORPORATION|LLC|L L C|LTD|LIMITED|LLP|L L P|PLC|P L C|PLLC|P L L C|LP|L P)$")
STATE = frozenset("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AS GU MP PR VI".split())
CODE = re.compile(r"^[A-Z0-9() .-]{1,9}$")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",",":")).encode("ascii")

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.current = None
        self.links = []
        self.words = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.current = [dict(attrs).get("href",""), []]
    def handle_data(self, value):
        self.words.append(value)
        if self.current is not None:
            self.current[1].append(value)
    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            href, parts = self.current
            self.links.append((href," ".join(" ".join(parts).split())))
            self.current = None

def allowed(url, paths):
    p = urllib.parse.urlsplit(url)
    require(p.scheme == "https" and p.netloc in HOSTS and p.path in paths
            and not p.query and not p.fragment, "unapproved publisher URL")
    return url

def index_pin(raw):
    p = Links()
    p.feed(raw.decode("utf-8", errors="strict"))
    require(UPDATE in " ".join(" ".join(p.words).split()), "publisher update changed")
    links = [urllib.parse.urljoin(INDEX, href) for href, label in p.links if label == EDITION]
    require(len(links)==1, "publisher edition absent or ambiguous")
    return {"edition":EDITION, "update":UPDATE, "url":allowed(links[0], {CSV_PATH})}

class Redirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, paths):
        self.paths = paths
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return super().redirect_request(req, fp, code, msg, headers, allowed(newurl,self.paths))

def get(url, paths, limit):
    allowed(url, paths)
    opener = urllib.request.build_opener(Redirect(paths))
    req = urllib.request.Request(url,headers={"User-Agent":"FacilitySignal-source-qualification/1.0","Accept-Encoding":"identity"})
    with opener.open(req, timeout=60) as response:
        allowed(response.geturl(),paths)
        require(response.status==200, "publisher response status")
        data = response.read(limit+1)
        require(0<len(data)<=limit,"publisher response size bound")
        length = response.headers.get("Content-Length")
        require(length is None or (length.isdecimal() and int(length)==len(data)), "publisher length mismatch")
        return data, {"bytes":len(data),"sha256":digest(data),
                      "etag":response.headers.get("ETag"),"last_modified":response.headers.get("Last-Modified")}

def date_field(value):
    if not value or value=="00000000":
        return None, "blank" if not value else "zero"
    if re.fullmatch(r"[0-9]{8}",value):
        try:
            return dt.datetime.strptime(value,"%Y%m%d").date().isoformat(),"valid"
        except ValueError:
            pass
    return None,"unqualified"

def state_field(value):
    return (value,"valid") if value in STATE else (None,"blank" if not value else "unqualified")

def business_candidate(row):
    if any(row[k] for k in ("LASTNAME","FIRSTNAME","MIDNAME")):
        return "person_or_mixed"
    if not row["BUSNAME"]:
        return "no_business"
    # A nonzero DOB, individual-provider identifier, or an unqualified legal
    # name form prevents admission. Do not attempt to resolve a person's role.
    if any(row[k].strip("0 ") for k in ("DOB","UPIN","NPI")):
        return "individual_marker"
    name = " ".join(re.sub(r"[^A-Z0-9 ]"," ",row["BUSNAME"].upper()).split())
    return "legal_form_candidate" if LEGAL.search(name) else "unqualified_business"

def project(raw):
    try:
        text = raw.decode("utf-8-sig", errors="strict")
        encoding = "utf-8-sig"
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="strict")
        encoding = "cp1252"
    reader = csv.reader(io.StringIO(text,newline=""),strict=True)
    header = tuple(x.strip().upper() for x in next(reader,[]))
    # Only explicit equivalent source header variants, no arbitrary aliases.
    header = tuple({"ZIP CODE":"ZIP","WAIVERSTATE":"WVRSTATE"}.get(x,x) for x in header)
    require(header==HEADER,"unqualified source header")
    counts, fields = Counter(), Counter()
    projected = []
    n = 0
    for n, values in enumerate(reader,1):
        require(n<=MAX_ROWS and len(values)==len(HEADER),"source row width or population bound")
        require(all(len(x)<=256 for x in values),"source field length bound")
        row = dict(zip(HEADER,(x.strip() for x in values)))
        classification = business_candidate(row)
        counts[classification] += 1
        if classification!="legal_form_candidate":
            continue
        state, ss = state_field(row["STATE"])
        waiver_state, ws = state_field(row["WVRSTATE"])
        exclusion_date, es = date_field(row["EXCLDATE"])
        reinstatement_date, rs = date_field(row["REINDATE"])
        waiver_date, ds = date_field(row["WAIVERDATE"])
        code = row["EXCLTYPE"] if CODE.fullmatch(row["EXCLTYPE"]) else None
        cs = "syntax_qualified" if code is not None else "blank" if not row["EXCLTYPE"] else "unqualified"
        for key,val in (("state",ss),("waiver_state",ws),("exclusion_date",es),("reinstatement_date",rs),("waiver_date",ds),("exclusion_code",cs)):
            fields[key+":"+val]+=1
        # In-memory source-native institutional candidate only. Street
        # addresses, NPI, DOB, person names and clinical specialties excluded.
        # The receipt must never contain projected row values.
        projected.append([n,row["BUSNAME"],row["CITY"],state,code,exclusion_date,es,
                          reinstatement_date,rs,waiver_date,ds,waiver_state])
    require(n>0 and sum(counts.values())==n,"population reconciliation")
    require(len(projected)==counts["legal_form_candidate"],"projection reconciliation")
    return {"source_rows":n,"row_dispositions":dict(sorted(counts.items())),
            "candidate_rows":len(projected),"field_dispositions":dict(sorted(fields.items())),
            "candidate_projection_sha256":digest(canonical(projected)),
            "source_encoding":encoding,"normalized_header":list(HEADER),
            "personal_rows_retained":0,"retained_rows":0,
            "confirmed_provider_links":0,"confirmed_property_links":0,
            "public_promotion":False,"azure_writes":0}

def qualify():
    paths = {urllib.parse.urlsplit(INDEX).path}
    raw_index, before = get(INDEX,paths,3_000_000)
    pin = index_pin(raw_index)
    raw, transfer = get(pin["url"],{CSV_PATH},MAX_BYTES)
    summary = project(raw)
    raw_after, after = get(INDEX,paths,3_000_000)
    require(index_pin(raw_after)==pin,"publisher edition changed during retrieval")
    # The moving URL is not a stable historical archive; a later archive
    # admission must reproduce this exact source SHA and projection summary.
    return {"status":"PASS","source_id":"FS-078","publisher":pin,
            "index_before":before,"index_after":after,"source":transfer,
            "summary":summary,"publisher_csv_downloads":1,
            "scope":"Exact observed monthly snapshot. Narrow legal-form business candidates only, in memory; no individual records or institutional rows retained. Exclusion codes syntax only; no live exclusion determination, verified identity, negative assurance, or historical event inference."}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--receipt",required=True,type=Path)
    args=p.parse_args()
    try:
        require(not args.receipt.exists(),"fresh receipt required")
        report=qualify()
        with args.receipt.open("xb") as f:
            f.write(canonical(report)+b"\n")
        print(json.dumps(report,sort_keys=True))
    except Exception as exc:
        # Error types only, never publisher row text or exception arguments.
        p.exit(1,"LEIE qualification stopped: "+type(exc).__name__+"; no records retained.\n")

if __name__=="__main__":
    main()
