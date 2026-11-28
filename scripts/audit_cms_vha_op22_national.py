"""Reconcile pinned CMS VHA OP-22 evidence without emitting any result rows."""
import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re

METADATA = "e96d1556e4abef504065d97229a0b0468ab33867f9817c3eb9778bdd2d4eff02"
MEASURE = "4570b9ba0755f5fa327b7099bd824395d73bff8675caf663be1eb073273150cf"
DIR = "222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"
TYPES = "751025b70cf5ec89d0dca514a026851d9e21dee64b2e30947f2de4b05c033cb9"
DIST = "bf60f64e-08b0-5e64-9f57-cc8121f698de"
FIELDS = ["facility_id", "state", "measure_id", "sttag", "score", "sample", "footnote", "start_date", "end_date"]
VA = "Acute Care - Veterans Administration"
DOD = "Acute Care - Department of Defense"
DOMAIN = {"", "5", "24", "5, 24"}
CODES = {"": "blank", "5": "5", "24": "24", "5, 24": "5_and_24"}

def checked(path, digest):
    b=Path(path).read_bytes()
    if hashlib.sha256(b).hexdigest()!=digest:
        raise ValueError("Source bytes drift")
    return json.loads(b),len(b)

def value_shape(s, sample=False):
    if s=="":
        return "blank"
    if s=="Not Available":
        return "not_available"
    pattern=r"[0-9]+" if sample else r"[0-9]+(?:\.[0-9]+)?"
    if not isinstance(s,str) or not re.fullmatch(pattern,s) or (not sample and Decimal(s)>100):
        raise ValueError("Unexpected score or sample lexical domain")
    return "numeric"

def period(s):
    if not re.fullmatch(r"[0-9]{2}/[0-9]{2}/[0-9]{4}",s):
        raise ValueError("No canonical observed date grammar")
    return datetime.strptime(s,"%m/%d/%Y").date().isoformat()

def compare(payload,directory,types):
    q=payload["query"]
    if q["conditions"] != [{"property":"measure_id","value":"OP-22","operator":"="}] or q["properties"]!=FIELDS:
        raise ValueError("Bad exact query envelope")
    if q["offset"]!=0 or q["limit"]!=300 or q["resources"]!=[{"id":DIST,"alias":"t"}]:
        raise ValueError("Edition/completeness envelope mismatch")
    rows=payload["results"]
    if not (0<payload["count"]==len(rows)<q["limit"]):
        raise ValueError("Incomplete result count")
    dr=directory["records"]
    if directory["source"]!="hospital" or directory["release"]!="2026-11-12" or len(dr)!=5435 or len({r["ccn"] for r in dr})!=len(dr):
        raise ValueError("Directory release or uniqueness mismatch")
    dm={r["ccn"]:r["state"] for r in dr}
    tr=types["results"]
    if types["count"]!=len(tr) or len(tr)!=164 or {r["facility_id"] for r in tr}!={n for n in dm if re.fullmatch(r"[0-9]{5}F",n)}:
        raise ValueError("Literal federal cohort mismatch")
    if any(set(r)!={"facility_id","hospital_type"} for r in tr) or Counter(r["hospital_type"] for r in tr)!={VA:132,DOD:32}:
        raise ValueError("Unexpected type-projection schema or partition")
    cohort={r["facility_id"] for r in tr if r["hospital_type"]==VA}
    states,windows,scores,samples,notes,scoped=(Counter() for _ in range(6))
    ids=set()
    for r in rows:
        if set(r)!=set(FIELDS) or r["measure_id"]!="OP-22" or r["sttag"]!="Percentage":
            raise ValueError("Unexpected row scope or unit")
        k,st,f=r["facility_id"],r["state"],r["footnote"]
        if not re.fullmatch(r"[0-9]{5}F",k) or k in ids or not re.fullmatch(r"[A-Z]{2}",st) or f not in DOMAIN:
            raise ValueError("Unexpected identifier, state, footnote or duplicate")
        b,e=period(r["start_date"]),period(r["end_date"])
        if b>e:
            raise ValueError("Reversed date bounds")
        ids.add(k)
        windows[b+" to "+e]+=1
        scores[value_shape(r["score"])]+=1
        samples[value_shape(r["sample"],True)]+=1
        notes[CODES[f]]+=1
        scoped[(CODES[f],value_shape(r["score"]),value_shape(r["sample"],True))]+=1
        states["VA_cohort_exact_state" if k in cohort and dm[k]==st else
               "VA_cohort_state_mismatch" if k in cohort else
               "directory_non_VA_cohort" if k in dm else "outside_directory"]+=1
    return {
        "publisher_reported_match_count":payload["count"],
        "returned_rows":len(rows),
        "unique_literal_facility_ids":len(ids),
        "date_windows":windows,
        "unit_percentage_rows":len(rows),
        "score_lexical_states":{k:scores[k] for k in ("numeric","not_available","blank")},
        "sample_lexical_states":{k:samples[k] for k in ("numeric","not_available","blank")},
        "literal_footnotes":{k:notes[k] for k in ("blank","5","24","5_and_24")},
        "footnote_24_rows_including_additional_codes":notes["24"]+notes["5_and_24"],
        "footnote_24_numeric_score_rows":sum(n for (f,score,sample),n in scoped.items() if f in ("24","5_and_24") and score=="numeric"),
        "footnote_24_not_available_score_rows":sum(n for (f,score,sample),n in scoped.items() if f in ("24","5_and_24") and score=="not_available"),
        "lexical_states_by_footnote":[{"footnote":f,"score":score,"sample":sample,"rows":n} for (f,score,sample),n in sorted(scoped.items())],
        "join_scope":{"typed_va_directory_ids":len(cohort),"typed_va_ids_not_in_op22":len(cohort-ids),
                      "op22_ids_not_in_typed_va_cohort":len(ids-cohort),
                      **{k:states[k] for k in ("VA_cohort_exact_state","VA_cohort_state_mismatch","directory_non_VA_cohort","outside_directory")}}
    }

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("metadata","measure","directory","types"):
        p.add_argument(name)
    a=p.parse_args()
    try:
        m,_=checked(a.metadata,METADATA)
        o,sz=checked(a.measure,MEASURE)
        d,_=checked(a.directory,DIR)
        t,_=checked(a.types,TYPES)
        if m["identifier"]!="ptds-r8im" or m["released"]!="2026-11-12" or m["modified"]!="2026-10-29":
            raise ValueError("Unexpected catalog edition")
        ds=m["distribution"]
        if len(ds)!=1 or ds[0]["identifier"]!=DIST:
            raise ValueError("Unverified distribution identity")
        data=compare(o,d,t)
        data["source"]={"catalog":"https://data.cms.gov/provider-data/dataset/ptds-r8im","release":m["released"],"modified":m["modified"],
           "distribution":DIST,"distribution_csv":ds[0]["data"]["downloadURL"],"query_offset":0,"query_limit":300,
           "query_response_bytes":sz,"query_response_sha256":MEASURE,"metadata_sha256":METADATA,
           "hospital_directory_sha256":DIR,"cms_federal_type_projection_sha256":TYPES}
        data["limits"]=["Publisher Score and Sample states only; sample not qualified here as unique cases, compatible denominator or weighting input.",
            "Footnote 24 is positive evidence of combined administrative-parent results; a blank footnote does not establish separate site-level results.",
            "Footnote 5 is unavailable for this reporting period, not zero. Neither coverage nor absence proves current services or operation.",
            "Measure counts show rows and literal identities; no rates, case counts, parent identities or facility rows released."]
        print(json.dumps(data,indent=2,sort_keys=True))
    except (KeyError,ValueError,TypeError,OSError):
        p.exit(2,"Qualification failed; no rows emitted.\n")

if __name__=="__main__":
    main()
