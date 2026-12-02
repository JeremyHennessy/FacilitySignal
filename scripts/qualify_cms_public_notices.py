"""Bounded read-only qualification of the official CMS public legal notice table.

Notice dates and reported identifiers are publisher observations, not effective
terminations or current certification status. No names, row values or documents
are retained. The page's stated rolling display policy is not assumed to be
the observed row coverage.
"""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
import re
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from scripts.qualify_cms_cmp_notice_index import Tables

URL="https://www.cms.gov/medicare/health-safety-standards/certification-compliance/public-notices"
HEADER=("Date of Notice","Provider Name","Action Type","Provider CCN #","Provider Type","State")
MAX_BYTES=4*1024*1024
MAX_ROWS=5000
ACTIONS={
    "Termination Notice","Rescission of Termination Notice",
    "Limitation of CLIA cert","Limitation of CLIA cert Lifted",
    "Revocation of CLIA cert","Suspension of CLIA cert",
    "Rescission of Limitation of CLIA cert","Suspension of CLIA cert Lifted",
    "Revocation of CLIA cert Lifted",
}
TYPES={
    "Clinical Lab","Home Health Agency (HHA)","Skilled Nursing Facility (SNF)",
    "Nursing Facility (NF)","Hospital","Ambulatory Surgical Center (ASC)",
    "Hospice","Organ Procurement Organization (OPO)","Outpatient Physical Therapy (OPT)",
    "End Stage Renal Disease Facility (ESRDs)",
    "Intermediate Care Facility for Individuals with Intellectual Disabilities (ICF/IID)",
    "Rural Health Clinic (RHC)","Critical Access Hospital (CAH)",
    "Comprehensive Outpatient Rehabilitation Facility (CORF)","Portable X-Ray Supplier",
    "Federally Qualified Health Center (FQHC)","Psychiatric Residential Treatment Facility (PRTF)",
    "Rehabilitation Agency","End Stage Renal Disease Facility (ESRD)",
}
STATES=set("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AS GU MP PR VI".split())

def require(ok,reason):
    if not ok:raise ValueError(reason)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def table_shape(raw):
    """Classify schema drift without emitting source fields or row contents."""
    p=Tables();p.feed(raw.decode("utf-8",errors="strict"));p.close()
    candidates=[]
    for table in p.tables:
        if not table["rows"]:continue
        header=table["rows"][0]
        known=[v if v in HEADER else "unrecognized" for v in header]
        if sum(v in HEADER for v in header)>=2:
            candidates.append({"header_positions":known,"rows":len(table["rows"])-1,
                               "bad":table["bad"],"row_widths":dict(sorted(Counter(len(r) for r in table["rows"][1:]).items()))})
    return {"closed_table_count":len(p.tables),"open_table_count":len(p.stack),
            "candidate_tables":candidates[:20],"candidate_table_count":len(candidates)}

def native(raw):
    require(0<len(raw)<=MAX_BYTES,"byte_bound")
    parser=Tables();parser.feed(raw.decode("utf-8",errors="strict"));parser.close()
    matches=[t for t in parser.tables if t["rows"] and t["rows"][0]==HEADER]
    require(len(matches)==1 and not matches[0]["bad"] and not parser.stack,"native_table_contract")
    rows=matches[0]["rows"][1:]
    require(0<len(rows)<=MAX_ROWS and all(len(r)==6 for r in rows),"row_bound_or_width")
    return rows

def identifier_shape(v):
    if not v:return "missing"
    if re.fullmatch(r"\d{2}D\d{7}",v):return "clia_10"
    if re.fullmatch(r"\d{2}[A-Z]\d{7}",v):return "other_alphanumeric_10"
    if re.fullmatch(r"\d{6}",v):return "numeric_6"
    if re.fullmatch(r"[A-Z0-9]{6}",v):return "alphanumeric_6"
    return "other"

def date_shape(v):
    if not v:return "missing"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):
        try:return "iso_day" if date.fromisoformat(v).isoformat()==v else "invalid_iso"
        except ValueError:return "invalid_iso"
    if re.fullmatch(r"\d{4}-\d{1,2}-\d{1,2}",v):return "unpadded_iso"
    if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}",v):return "slash_date"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T| )\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2})?",v):return "iso_timestamp"
    if len(re.findall(r"\d{4}-\d{2}-\d{2}",v))>1:return "multiple_iso_mentions"
    return "other"

def date_signature(v):
    # Structural mask only: no letters, digits, date values or source identifiers.
    return "".join("9" if ch.isdigit() else "A" if ch.isalpha() else ch if ch in " -/.,:()+[]_" else "?" for ch in v[:96])

def date_diagnostic(raw):
    rows=native(raw)
    values=[r[0] for r in rows]
    token_counts=Counter(len(re.findall(r"\d{4}-\d{2}-\d{2}",v)) for v in values)
    flags=Counter()
    for v in values:
        if v.startswith("Date of Notice"):flags["exact_header_prefix"]+=1
        if v.endswith("Date of Notice"):flags["exact_header_suffix"]+=1
        if re.fullmatch(r"Date of Notice\s*:?\s*\d{4}-\d{2}-\d{2}",v):flags["header_plus_iso"]+=1
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}\s*Date of Notice",v):flags["iso_plus_header"]+=1
    signatures=Counter(date_signature(v) for v in values)
    return {"date_shapes":dict(sorted(Counter(date_shape(v) for v in values).items())),
            "date_signatures":dict(signatures.most_common(12)),"signature_distinct_count":len(signatures),
            "iso_token_counts":dict(sorted(token_counts.items())),"known_layout_flags":dict(sorted(flags.items())),
            "row_count":len(rows)}

def layout_diagnostic(raw):
    rows=native(raw)
    return {"row_count":len(rows),"columns":{h:{"exact_prefix":sum(r[i].startswith(h+" ") for r in rows),"label_only":sum(r[i]==h for r in rows),"empty":sum(not r[i] for r in rows)} for i,h in enumerate(HEADER)}}

def strip_uniform_layout_labels(rows):
    # The actual HTML includes responsive column labels in the cell text.
    # Admit only exact, uniformly present column-specific labels; no general
    # substring stripping, whitespace-based identifier inference or mixed mode.
    counts={h:sum(v[i].startswith(h+" ") for v in rows) for i,h in enumerate(HEADER)}
    label_only={h:sum(v[i]==h for v in rows) for i,h in enumerate(HEADER)}
    # The observed edition has exactly one State label with no value.
    # Do not infer a state from a CCN, name or other provider field.
    require(all(counts[h] in (0,len(rows)) and label_only[h]==0 for h in HEADER[:-1]),"mixed_layout_label")
    require(label_only["State"] in (0,1),"mixed_layout_label")
    require(counts["State"]==len(rows)-label_only["State"] or (counts["State"]==0 and label_only["State"]==0),"mixed_layout_label")
    fields=[i for i,h in enumerate(HEADER) if counts[h]+label_only[h]==len(rows)]
    if fields:
        require(fields==list(range(len(HEADER))),"unqualified_layout_scope")
    clean=[tuple("" if i==5 and v==HEADER[i] and i in fields else v[len(HEADER[i])+1:] if i in fields else v for i,v in enumerate(row)) for row in rows]
    require(all(all(v for v in row[:5]) for row in clean),"layout_value_missing")
    require(sum(not row[5] for row in clean)==label_only["State"],"layout_value_missing")
    return clean,counts

def qualify(raw):
    original=native(raw);rows,layout=strip_uniform_layout_labels(original);actions=Counter();types=Counter();states=Counter();shapes=Counter();years=Counter()
    pair_actions={};id_contexts={};unknown_actions=unknown_types=0;days=[];outside=0
    for day,name,action,identifier,provider_type,state in rows:
        require(bool(name) and len(name)<=300 and len(identifier)<=40,"institutional_field_bound")
        require(len(day)==10 and date.fromisoformat(day).isoformat()==day,"notice_date_contract")
        days.append(day);years[day[:4]]+=1
        if action in ACTIONS:actions[action]+=1
        else:unknown_actions+=1
        if provider_type in TYPES:types[provider_type]+=1
        else:unknown_types+=1
        states[state if state in STATES else "missing" if not state else "unqualified"]+=1
        shapes[identifier_shape(identifier)]+=1
        if identifier:
            id_contexts.setdefault(identifier,set()).add((provider_type,state))
            pair_actions.setdefault((provider_type,state,identifier),set()).add(action)
    require(sum(actions.values())+unknown_actions==len(rows) and sum(shapes.values())==len(rows) and sum(states.values())==len(rows),"summary_reconciliation")
    return {"status":"STRUCTURAL_PASS","source":URL,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),
            "notice_rows":len(rows),"uniform_layout_label_counts":layout,"missing_reported_state_rows":states["missing"],"notice_date_min":min(days),"notice_date_max":max(days),
            "notice_year_counts":dict(sorted(years.items())),"known_action_counts":dict(sorted(actions.items())),
            "unknown_action_rows":unknown_actions,"known_provider_type_counts":dict(sorted(types.items())),
            "unknown_provider_type_rows":unknown_types,"jurisdiction_counts":dict(sorted(states.items())),
            "identifier_shape_counts":dict(sorted(shapes.items())),"exact_normalized_duplicate_row_excess":len(rows)-len(set(rows)),
            "distinct_nonblank_reported_identifiers":len(id_contexts),
            "identifiers_with_multiple_provider_type_state_contexts":sum(len(v)>1 for v in id_contexts.values()),
            "provider_type_state_identifier_keys_with_multiple_actions":sum(len(v)>1 for v in pair_actions.values()),
            "retained_source_rows":0,"document_downloads":0,"azure_writes":0,"public_promotion":False,
            "scope":"Publisher notice-index observations only. Notice date is not effective date. No inferred current participation, sanction, rescission outcome or property identity. Names and individual row values excluded from evidence."}

def acquire():
    req=Request(URL,headers={"Accept":"text/html","User-Agent":"FacilitySignal research qualification"})
    with build_opener(NoRedirect()).open(req,timeout=45) as response:
        require(response.geturl()==URL and response.headers.get_content_type()=="text/html","official_response")
        raw=response.read(MAX_BYTES+1)
    try:return qualify(raw)
    except ValueError as e:
        allowed={"byte_bound","native_table_contract","row_bound_or_width","institutional_field_bound","notice_date_contract","summary_reconciliation","mixed_layout_label","unqualified_layout_scope","layout_value_missing"}
        return {"status":"CONTRACT_STOP","reason":str(e) if str(e) in allowed else "unclassified_value_guard",
                "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"shape":table_shape(raw),
                **({"layout_diagnostic":layout_diagnostic(raw)} if str(e) in {"mixed_layout_label","unqualified_layout_scope","layout_value_missing"} else {}),
                **({"notice_date_diagnostic":date_diagnostic(raw)} if str(e)=="notice_date_contract" or str(e) not in allowed else {}),
                "retained_source_rows":0,"azure_writes":0,"public_promotion":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--actual",action="store_true",required=True);p.parse_args()
    try:
        result=acquire();print("FACILITYSIGNAL_CMS_PUBLIC_NOTICES",json.dumps(result,sort_keys=True),flush=True)
        if result["status"]!="STRUCTURAL_PASS":raise SystemExit(1)
    except HTTPError as e:
        print("FACILITYSIGNAL_CMS_PUBLIC_NOTICES_HTTP_STOP",e.code,flush=True);raise SystemExit(1)
    except Exception:
        print("FACILITYSIGNAL_CMS_PUBLIC_NOTICES_CONTRACT_STOP; no row values emitted",flush=True);raise SystemExit(1)
