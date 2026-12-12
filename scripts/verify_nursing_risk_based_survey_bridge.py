"""Independently reconcile CMS footnote 29 across the pinned October sources.

Outputs aggregate receipt only; never publishes or changes an existing release.
"""
import argparse
import csv
from collections import Counter
from datetime import date, datetime
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from scripts.verify_nursing_original_indicator_candidate import ARCHIVE_PIN, BASE, BASE_PIN, MEMBERS, demand, digest

DATES=("svdt-c123_2026-10-01_NH_SurveyDates_Oct2026.csv",
       "f4997d4adbbc155e3e6472a3d12fc1f278766f9f815c300d48f35ea35a813d20",148956)
SUMMARY=("tbry-pc2d_2026-10-01_NH_SurveySummary_Oct2026.csv",
         "2aefb25a631161fc060af82bd3fa10923356e08b93d8521f4061051e8271f687",43931)
CMS_DICTIONARY="https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/nursing_home/NH_Data_Dictionary.pdf#page=25"
CCN="CMS Certification Number (CCN)"

def literal_day(value):
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):return date.fromisoformat(value).isoformat()
    demand(re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}",value),"invalid publisher calendar literal")
    return datetime.strptime(value,"%m/%d/%Y").date().isoformat()

def marked(rows, family):
    result={}
    for ordinal,row in rows:
        literal=row["Survey Footnote"]
        demand(literal in ("","29"),"unknown edition footnote literal")
        if not literal:continue
        ccn=row[CCN]
        demand(re.fullmatch("[0-9A-Z]{6}",ccn),"invalid CCN on the marked row")
        when=literal_day(row["Health Survey Date" if family=="summary" else "Survey Date"])
        cycle=row["Survey Cycle" if family=="survey_dates" else "Inspection Cycle"]
        demand(cycle in ("1","2","3") and row["Processing Date"]=="2026-10-01","source cycle or processing edition")
        state=row.get("State")
        if state is not None:demand(re.fullmatch("[A-Z]{2}",state),"invalid published state")
        if family=="survey_dates":demand(row["Type of Survey"]=="Health Standard","incompatible marked survey type")
        if family=="citations":demand(row["Survey Type"]=="Health" and row["Standard Deficiency"]=="Y","incompatible marked citation type")
        k=(ccn,when)
        demand(family=="citations" or k not in result,"multiple marked survey rows for one candidate key")
        result.setdefault(k,[]).append((ordinal,int(cycle),state))
    return result

def checked_rows(archive, spec):
    name,pin,n=spec
    demand(archive.namelist().count(name)==1,"ambiguous member")
    with archive.open(name) as raw:demand(hashlib.file_digest(raw,"sha256").hexdigest()==pin,"source byte pin")
    total=0
    with io.TextIOWrapper(archive.open(name),encoding="utf-8-sig",newline="") as raw:
        parser=csv.DictReader(raw,strict=True)
        demand(parser.fieldnames and len(set(parser.fieldnames))==len(parser.fieldnames),"invalid CSV header")
        for total,row in enumerate(parser,1):
            demand(None not in row and None not in row.values(),"invalid CSV shape")
            yield total,row
    demand(total==n,"source row count mismatch")

def reconcile(citations, dates, summary, delivered):
    demand(dates.keys()==summary.keys(),"survey dates and summary coverage differs")
    demand(citations.keys()<=dates.keys(),"marked citation lacks corroborating inspection")
    demand(delivered.keys()==dates.keys(),"wrong delivery key coverage")
    for key,[(ordinal,cycle,_)] in dates.items():
        [(s_ordinal,s_cycle,state)]=summary[key]
        demand(cycle==s_cycle and (ordinal,cycle,state)==delivered[key],"date ordinal, cycle or state disagrees")
        # Standard and complaint reporting use different cycle conventions;
        # source pair is linked by exact CCN/date plus type, not by an assumed equal cycle.
        demand(all(c_state==state for _,_,c_state in citations.get(key,[])),"marked citation state disagrees")

def read_delivery(dates, summary, root):
    blob=(root/"manifest.json").read_bytes()
    demand(digest(blob)==BASE_PIN,"delivery manifest pin")
    manifest=json.loads(blob)
    item=manifest["sources"]["survey_dates"]
    demand(item["source_sha256"]==DATES[1] and item["fields"]==["source_ordinal","survey_date","survey_type","cycle","processing_date"],"delivery schema mismatch")
    groups={}
    for ccn,day in dates:
        [(_,_,state)]=summary[(ccn,day)]
        bucket=state+"-"+str(sum(map(ord,ccn))%8)
        groups.setdefault(bucket,[]).append((ccn,day,state))
    answer={}
    for bucket,keys in groups.items():
        blob=(root/"shards"/(bucket+".json")).read_bytes()
        demand(digest(blob)==manifest["shards"][bucket]["sha256"],"delivery shard pin")
        records=json.loads(blob)["records"]
        for ccn,day,state in keys:
            rows=[r for r in records[ccn]["survey_dates"] if r[1:3]==[day,"Health Standard"]]
            demand(len(rows)==1 and rows[0][4]=="2026-10-01","ambiguous delivered survey date")
            answer[(ccn,day)]=(rows[0][0],rows[0][3],state)
    return answer

def verify(path,root):
    with path.open("rb") as raw:demand(hashlib.file_digest(raw,"sha256").hexdigest()==ARCHIVE_PIN,"archive bytes changed")
    with ZipFile(path) as archive:
        c=marked(checked_rows(archive,MEMBERS["health_citations"]),"citations")
        d=marked(checked_rows(archive,DATES),"survey_dates")
        s=marked(checked_rows(archive,SUMMARY),"summary")
    delivery=read_delivery(d,s,root)
    reconcile(c,d,s,delivery)
    demand((len(c),len(d),sum(map(len,c.values())))==(79,138,194),"wrong expected marker scope")
    demand(len({key[0] for key in d})==138,"more than one marked day per CCN")
    return {"status":"RECONCILED_OFFLINE_NOT_ADMITTED","edition":"2026-10-28","archive_sha256":ARCHIVE_PIN,
            "admitted_delivery_sha256":BASE_PIN,"source_sha256":{"citations":MEMBERS["health_citations"][1],"inspection_dates":DATES[1],"survey_summary":SUMMARY[1]},
            "dictionary_table":"October 2026 CMS consolidated nursing-home dictionary, table 15","dictionary":CMS_DICTIONARY,"code":"29","meaning":"CMS marked the visit as a Risk-Based Survey",
            "marked_citation_rows":sum(map(len,c.values())),"citation_link_keys":len(c),"marked_survey_keys_in_both_original_anchors_and_admitted_dates":len(d),
            "survey_cycles":dict(sorted(Counter(vals[0][1] for vals in d.values()).items())),"has_marked_citation_in_this_edition":len(c),
            "limits":["The keys are publisher CCN and source survey date, not an inferred inspection identifier.","Blank footnotes or unlinked citations are not evidence of absence.","No present eligibility, risk, score, or compliance inference.","Raw archive and record keys remain private; no new serving or admission."],
            "provider_or_citation_records_in_receipt":0,"publication_authorized":False}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--admitted-base",type=Path,default=BASE)
    a=p.parse_args()
    print(json.dumps(verify(a.archive,a.admitted_base),sort_keys=True,indent=2))
