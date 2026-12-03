"""Bounded official hospice deficiency workbook and dictionary qualification.

Publisher documents are temporarily read, not retained or published. Only
schema/field-presence and bounded aggregate metadata leave this process.
No patient narratives, row identifiers, facility names/addresses or values.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import quote, unquote, urljoin, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import zipfile
import xml.etree.ElementTree as ET

import openpyxl

from build_combined import require
from scripts.probe_qcor_hospital import normalized

ROOT = Path(__file__).resolve().parents[1]
REPORT = "https://qcor.cms.gov/hosp_surveys/Hospice_Survey_Reports"
WORKBOOK = "https://qcor.cms.gov/documents/Hospice%20Survey%20Reports%20-%20Oct%202021%20through%20Sep%202026.xlsx"
DICTIONARY = "https://qcor.cms.gov/documents/Data%20Dictionary%20-%20CMS%20Hospice%20Surveys%20Report.docx"
LINKS = {"download all deficiencies in excel": WORKBOOK,
         "data dictionary for hospice surveys report": DICTIONARY}
LIMITS = {REPORT: 5_000_000, WORKBOOK: 350_000_000, DICTIONARY: 10_000_000}
MAX_ROWS = 1_500_000
MAX_COLUMNS = 80
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ROLE_ALIASES = {
    "provider_identifier": {"ccn","cmscertificationnumber","cmscertificationnumberccn",
                            "providernumber","providerno","providerid","medicarenumber",
                            "cmsprovidernumber","cmsproviderid"},
    "survey_date": {"surveydate","dateofsurvey","surveycompletiondate","dateofcmssurvey",
                    "surveyexitdate","exitdate","surveyenddate"},
    "event_identifier": {"eventid","surveyeventid","surveyeventidentifier","surveyevent",
                         "surveyid","surveyidentifier"},
    "tag": {"tag","tagcode","tagnumber","deficiencytag","deficiencytagcode",
            "deficiencytagnumber","ltag","ltagcode","ltagnumber","tagid"},
    "survey_type": {"surveytype","surveyreason","typeofsurvey","surveycategory"},
    "reported_state": {"state","stateterritory","providerstate","facilitystate"},
    "description": {"deficiencydescription","tagdescription","description",
                    "regulatorydescription","regulation","deficiency"},
    "severity": {"severity","scopeseverity","scopeandseverity","immediatejeopardy",
                 "conditionlevel","deficiencylevel"},
    "correction": {"correctiondate","dateofcorrection","correctionstatus",
                   "plancorrection","planofcorrection","datecorrected"},
}
KNOWN = set().union(*ROLE_ALIASES.values()) | {
    "facilityname","providername","hospicename","streetaddress","address",
    "provideraddress","facilityaddress","city","zip","zipcode","cmsregion",
    "deficiencytext","statementofdeficiencies","statementofdeficiencytext",
    "complaint","complaintnumber","complaintid","deficiencytagtype",
}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class PublisherLinks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.href = None
        self.parts = []
        self.found = {name: set() for name in LINKS}

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.href = dict(attrs).get("href")
            self.parts = []

    def handle_data(self, data):
        if self.href is not None:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.href is not None:
            caption = " ".join("".join(self.parts).split()).casefold()
            if caption in LINKS:
                self.found[caption].add(urljoin(REPORT, self.href))
            self.href = None
            self.parts = []


def resolve_links(raw):
    require(0 < len(raw) <= LIMITS[REPORT], "report page bound")
    p = PublisherLinks()
    p.feed(raw.decode("utf-8", errors="strict"))
    p.close()
    require(all(p.found[k] and {canonical_pinned_link(x) for x in p.found[k]} == {v}
                for k, v in LINKS.items()),
            "publisher workbook/dictionary link changed or ambiguous")
    return dict(LINKS)


def canonical_pinned_link(value):
    # Normalize only to an already pinned exact publisher destination.
    # Never navigate to an extracted alternate URL.
    try:
        p = urlsplit(value)
        if (p.scheme != "https" or p.netloc != "qcor.cms.gov" or
                p.query or p.fragment or re.search(r"%(?![0-9a-fA-F]{2})", p.path)):
            return None
        path = quote(unquote(p.path, errors="strict"), safe="/")
        canonical = "https://qcor.cms.gov" + path
        return canonical if canonical in LINKS.values() else None
    except (UnicodeError, ValueError):
        return None


def diagnose_links(raw):
    require(0 < len(raw) <= LIMITS[REPORT], "report page bound")
    p = PublisherLinks()
    p.feed(raw.decode("utf-8", errors="strict"))
    p.close()
    return {key: {
        "distinct_candidates": len(values),
        "literal_exact": values == {LINKS[key]},
        "canonical_exact": bool(values) and
            {canonical_pinned_link(v) for v in values} == {LINKS[key]},
    } for key, values in p.found.items()}


def report_diagnostic():
    result = {"status": "OPEN", "publisher_report_url": REPORT,
              "publisher_report_requests": 1, "publisher_workbook_downloads": 0,
              "publisher_dictionary_downloads": 0, "azure_writes": 0,
              "retained_row_level_records": 0, "public_promotion": False}
    try:
        with request(REPORT, "text/html") as response:
            result.update(http_status=response.status,
                          exact_final_url=response.geturl() == REPORT,
                          response_is_html=response.headers.get_content_type() == "text/html")
            if (response.status != 200 or not result["exact_final_url"]
                    or not result["response_is_html"]):
                result["disposition"] = "unexpected_report_response"
                return result
            raw = response.read(LIMITS[REPORT] + 1)
        result["report_bytes"] = len(raw)
        if not 0 < len(raw) <= LIMITS[REPORT]:
            result["disposition"] = "report_byte_bound"
            return result
        result["report_sha256"] = hashlib.sha256(raw).hexdigest()
        try:
            result["links"] = diagnose_links(raw)
        except UnicodeError:
            result["disposition"] = "utf8_decode_failed"
            return result
        if all(v["literal_exact"] for v in result["links"].values()):
            result["disposition"] = "literal_links_exact"
            result["status"] = "REPORT_DIAGNOSTIC_COMPLETE"
        elif all(v["canonical_exact"] for v in result["links"].values()):
            result["disposition"] = "path_encoding_only"
            result["status"] = "REPORT_DIAGNOSTIC_COMPLETE"
        else:
            result["disposition"] = "link_contract_unresolved"
        return result
    except HTTPError as exc:
        result["http_status"] = exc.code
        result["disposition"] = "http_access_denied" if exc.code in (401, 403, 429) else "http_error"
        return result
    except URLError:
        result["disposition"] = "transport_error"
        return result
    except Exception:
        result["disposition"] = "unclassified_report_failure"
        return result


def request(url, accept):
    require(url in LIMITS, "unapproved publisher URL")
    return build_opener(NoRedirect()).open(Request(url, headers={
        "Accept": accept, "User-Agent": "FacilitySignal source qualification"}), timeout=180)


def download(url, path, accept):
    digest = hashlib.sha256()
    n = 0
    with request(url, accept) as r:
        require(r.geturl() == url and r.status == 200, "unexpected publisher response")
        with path.open("xb") as out:
            while chunk := r.read(1024 * 1024):
                n += len(chunk)
                require(n <= LIMITS[url], "publisher byte bound")
                digest.update(chunk)
                out.write(chunk)
    require(n > 0, "empty publisher response")
    return {"url": url, "bytes": n, "sha256": digest.hexdigest(),
            "retrieved_at": datetime.now(timezone.utc).isoformat()}


def safe_zip(path, mandatory, limit):
    with zipfile.ZipFile(path) as z:
        items = z.infolist()
        names = [i.filename for i in items]
        require(0 < len(items) <= 2000 and len(names) == len(set(names))
                and mandatory in names and sum(i.file_size for i in items) <= limit,
                "bounded office archive inventory")
        require(all(not n.startswith("/") and ".." not in n.split("/") and "\\" not in n
                    for n in names) and all(not i.flag_bits & 1 for i in items),
                "unsafe archive members")
        require(not any("vbaproject" in n.lower() or n.lower().startswith(
            ("xl/externallinks/", "word/embeddings/", "word/activex/")) for n in names),
            "active or embedded content")
        return z.read(mandatory) if mandatory == "word/document.xml" else None


def dictionary_contract(path):
    raw = safe_zip(path, "word/document.xml", 30_000_000)
    require(len(raw) <= 5_000_000 and b"<!DOCTYPE" not in raw.upper()
            and b"<!ENTITY" not in raw.upper(), "dictionary XML bound")
    root = ET.fromstring(raw)
    require(root.tag == W+"document", "dictionary root")
    def ptext(p):
        return " ".join("".join(t.text or "" for t in p.iter(W+"t")).split())
    paragraphs = [ptext(p) for p in root.iter(W+"p")]
    paragraphs = [p for p in paragraphs if p]
    require(0 < len(paragraphs) <= 5000 and sum(map(len,paragraphs)) <= 500_000,
            "dictionary text bound")
    # Public dictionary text remains in memory; only normalized exact label
    # membership and table structure are exported.
    table_rows = []
    tables = list(root.iter(W+"tbl"))
    for table in tables:
        for row in table.findall(W+"tr"):
            cells = [" ".join(filter(None,(ptext(p) for p in c.iter(W+"p"))))
                     for c in row.findall(W+"tc")]
            require(len(cells) <= MAX_COLUMNS, "dictionary table bound")
            table_rows.append(cells)
    exact = {normalized(p) for p in paragraphs if 0 < len(p) <= 150}
    exact.update(normalized(c) for row in table_rows for c in row if 0 < len(c) <= 150)
    # Dictionaries may use "Field: definition" lines rather than tables.
    for p in paragraphs:
        label, sep, _ = p.partition(":")
        if sep and 0 < len(label) <= 100:
            exact.add(normalized(label))
    exact.discard("")
    return {"normalized_labels": exact, "paragraph_count": len(paragraphs),
            "table_count": len(tables), "table_rows": len(table_rows),
            "document_xml_sha256": hashlib.sha256(raw).hexdigest()}


def header_contract(values, dictionary):
    vals = tuple(values)
    if not 1 < len(vals) <= MAX_COLUMNS:
        return None
    if not all(isinstance(x,str) and 0 < len(x.strip()) <= 150 and
               not any(ord(c)<32 for c in x) for x in vals):
        return None
    keys = [normalized(x) for x in vals]
    if not all(keys) or len(set(keys)) != len(keys):
        return None
    roles = {}
    for role, aliases in ROLE_ALIASES.items():
        hits = [i for i,k in enumerate(keys) if k in aliases]
        if len(hits) == 1:
            roles[role] = hits[0]
    matches = [k in dictionary["normalized_labels"] for k in keys]
    # Admit a schema row only if multiple recognized source roles exist
    # or at least three distinct labels are corroborated by the dictionary.
    if len(roles) < 2 and sum(matches) < 3:
        return None
    # Uncorroborated unknown labels are withheld rather than exporting a
    # possibly misidentified source-value row. Hash the exact schema.
    fields = []
    for i,(value,key,match) in enumerate(zip(vals,keys,matches),1):
        role = next((r for r,j in roles.items() if j == i-1),None)
        safe = match or key in KNOWN
        fields.append({"ordinal":i,"header":value if safe else None,
                       "dictionary_exact_label_match":match,
                       "candidate_role":role,"header_withheld":not safe})
    return fields,roles,hashlib.sha256(json.dumps(vals,ensure_ascii=False,
                          separators=(",",":")).encode()).hexdigest()


def shape(value):
    # Closed vocabulary, no source literals emitted.
    if value is None or value == "":
        return "blank"
    if isinstance(value,bool):
        return "boolean"
    if isinstance(value,datetime):
        return "datetime"
    if isinstance(value,(int,float)):
        return "numeric"
    if not isinstance(value,str):
        return "other_type"
    s = value.strip()
    if not s:
        return "whitespace"
    if re.fullmatch(r"[A-Z0-9]{6}",s,re.I):
        return "six_character_alphanumeric"
    if re.fullmatch(r"[A-Z][0-9]{3,5}",s,re.I):
        return "letter_numeric_code"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}",s):
        return "date_text_shape"
    if re.fullmatch(r"\d+",s):
        return "digits"
    return "text"


def inspect(workbook,dictionary):
    safe_zip(workbook,"xl/workbook.xml",2_000_000_000)
    doc = dictionary_contract(dictionary)
    book = openpyxl.load_workbook(workbook,read_only=True,data_only=True,keep_links=False)
    try:
        require(1 <= len(book.worksheets) <= 12, "worksheet count")
        sheets=[]
        for sheet_index,sheet in enumerate(book.worksheets,1):
            sheet.reset_dimensions()
            header=None
            before=blank=rows=extra=0
            for ordinal,values in enumerate(sheet.iter_rows(values_only=True),1):
                require(ordinal<=MAX_ROWS, "worksheet row bound")
                # Remove trailing empty cells; preserve embedded missing cells.
                values=list(values)
                while values and values[-1] is None:
                    values.pop()
                if not values or not any(v is not None and v!="" for v in values):
                    blank+=1
                    continue
                if header is None:
                    if ordinal <= 20:
                        header=header_contract(values,doc)
                    if header is None:
                        before+=1
                        continue
                    fields,roles,header_sha=header
                    header_row=ordinal
                    presence=[Counter() for _ in fields]
                    continue
                rows+=1
                if len(values)>len(fields):
                    extra+=1
                    continue
                for i,c in enumerate(presence):
                    c[shape(values[i] if i<len(values) else None)]+=1
            if header is None:
                sheets.append({"sheet_ordinal":sheet_index,"header_qualified":False,
                               "nonempty_rows":before,"blank_rows":blank})
                continue
            for f,c in zip(fields,presence):
                require(sum(c.values())==rows-extra,"field presence reconciliation")
                f["shape_counts"]=dict(sorted(c.items()))
            sheets.append({"sheet_ordinal":sheet_index,"header_qualified":True,
                           "header_row":header_row,"header_sha256":header_sha,
                           "rows_before_header":before,"data_rows":rows,"extra_column_rows":extra,
                           "blank_rows":blank,"original_columns":len(fields),"fields":fields,
                           "candidate_roles":{k:v+1 for k,v in roles.items()}})
        ready=all(s["header_qualified"] and s["data_rows"]>0 and s["extra_column_rows"]==0
                  for s in sheets)
        return {"status":"SCHEMA_PROFILED" if ready else "OPEN",
                "source_scope":"QCOR hospice posted deficiency surveys, October 2021 through September 2026",
                "source_id":"FS-021","dictionary":{k:v for k,v in doc.items() if k!="normalized_labels"},
                "worksheets":sheets,"schema_profile_complete":ready,
                "source_data_rows":sum(s.get("data_rows",0) for s in sheets),
                "retained_row_level_records":0,"retained_narratives":0,
                "confirmed_facility_associations":0,"azure_writes":0,"public_promotion":False,
                "scope":"Schema and lexical shape evidence only. Candidate roles are not semantic qualification; "
                        "no assumption of all surveys, unique events, current compliance, correction or privacy clearance."}
    finally:
        book.close()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--audit",type=Path,required=True)
    p.add_argument("--report-diagnostic",action="store_true")
    args=p.parse_args()
    require(not args.audit.exists() and not args.audit.resolve().is_relative_to(ROOT),
            "fresh external audit path required")
    if args.report_diagnostic:
        result=report_diagnostic()
        with args.audit.open("x",encoding="utf-8") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
        print("FACILITYSIGNAL_QCOR_HOSPICE_REPORT_DIAGNOSTIC",json.dumps(result,sort_keys=True),flush=True)
        return
    stage="publisher_report"
    try:
        with tempfile.TemporaryDirectory(prefix="qcor-hospice-") as tmp:
            root=Path(tmp)
            with request(REPORT,"text/html") as r:
                require(r.geturl()==REPORT and r.status==200 and
                        r.headers.get_content_type()=="text/html","publisher report response")
                raw=r.read(LIMITS[REPORT]+1)
                resolve_links(raw)
            stage="dictionary_transport"
            dictionary=root/"dictionary.docx"
            dm=download(DICTIONARY,dictionary,
                 "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
            dictionary_contract(dictionary)
            stage="workbook_transport"
            workbook=root/"workbook.xlsx"
            wm=download(WORKBOOK,workbook,
                 "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            stage="structural_profile"
            result=inspect(workbook,dictionary)
        result.update({"report_sha256":hashlib.sha256(raw).hexdigest(),
                       "publisher_report_url":REPORT,"workbook":wm,"dictionary_download":dm,
                       "publisher_workbook_downloads":1,"publisher_dictionary_downloads":1,
                       "reuse_review":"pending"})
        with args.audit.open("x",encoding="utf-8") as f:
            json.dump(result,f,sort_keys=True,indent=2)
            f.write("\n")
        print("FACILITYSIGNAL_QCOR_HOSPICE_CONTRACT",json.dumps(result,sort_keys=True),flush=True)
        require(result["schema_profile_complete"],"source schema review required")
    except Exception:
        p.exit(1,"Hospice qualification stopped at "+stage+"; no raw source values emitted.\n")


if __name__=="__main__":
    main()
