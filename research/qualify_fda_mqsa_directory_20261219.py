#!/usr/bin/env python3
"""Research-only FDA MQSA directory and CMS hospital association audit. Aggregate stdout only."""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile

FDA_SHA = "79c9367625b5549308636c0a4cdc3856bf3f0d7f72d7a2bef14e0c0dbebb9020"
TEXT_SHA = "0a0fc70e446874e6598e7830836284f7a5142181ad7bab36d45bca97dfa9cdb6"
CMS_SHA = "222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"
CMS_RELEASE = "2026-11-12"
ZIP = re.compile(r"[0-9]{5}(?:-[0-9]{4})?\Z")
STATE = re.compile(r"[A-Z]{2}\Z")
TOKEN = re.compile(r"[A-Z0-9]+|#")
# No expansion of directions, organization suffixes, routes, street numbers or units.
ADDRESS_ALIAS = {"STREET":"ST","ROAD":"RD","AVENUE":"AVE","BOULEVARD":"BLVD",
                 "DRIVE":"DR","LANE":"LN","SUITE":"STE","#":"STE"}

def need(condition, message):
    if not condition:
        raise ValueError(message)

def pin(raw, expected):
    need(sha256(raw).hexdigest()==expected,"Unexpected exact input edition")

def fields(payload):
    need(b"\x00" not in payload, "Unexpected null byte")
    text=payload.decode("ascii")
    regex=re.compile(r"([^|]*)\|"*8+r"([^|]*)\Z")
    a=list(csv.reader(text.splitlines(),delimiter="|",quoting=csv.QUOTE_NONE,strict=True))
    b=[regex.fullmatch(line) for line in text.splitlines()]
    need(len(a)==len(b) and all(m is not None and tuple(row)==m.groups()
         for row,m in zip(a,b)), "FDA column replay disagreement")
    need(all(len(row)==9 and all(row[i].strip() for i in (0,1,4,5,6))
         and STATE.fullmatch(row[5]) and ZIP.fullmatch(row[6]) for row in a),
         "Unexpected required source fields")
    return a

def words(value,addr=False):
    x=TOKEN.findall(value.upper())
    return tuple(ADDRESS_ALIAS.get(a,a) if addr else a for a in x)

def loc(addr,city,state,code):
    if not (STATE.fullmatch(state) and ZIP.fullmatch(code)
            and words(city) and words(addr,True)):
        return None
    return state,code[:5],words(city),words(addr,True)

def match(rows, hospitals):
    fda=defaultdict(list)
    cms=defaultdict(list)
    for i,row in enumerate(rows):
        a=loc(" ".join(row[1:4]),row[4],row[5],row[6])
        need(a is not None,"FDA location normalization failure")
        fda[a].append((i,words(row[0]),row[6]))
    dropped_cms=0
    for h in hospitals:
        a=loc(h["address"],h["city"],h["state"],h["zip"])
        if a is None:
            dropped_cms+=1
            continue
        cms[a].append((h["ccn"],words(h["name"]),h["zip"]))
    dispositions=Counter()
    for a,facilities in fda.items():
        hospitals=cms.get(a,())
        if not hospitals:
            dispositions["no_literal_cms_hospital_location"]+=len(facilities)
        elif len(hospitals)!=1 or len(facilities)!=1:
            dispositions["ambiguous_reported_location"]+=len(facilities)
        elif facilities[0][2][5:] and hospitals[0][2][5:] and facilities[0][2]!=hospitals[0][2]:
            dispositions["conflicting_published_zip_plus_four"]+=1
        elif facilities[0][1]!=hospitals[0][1]:
            dispositions["unique_location_different_recorded_name"]+=1
        else:
            dispositions["unique_location_and_recorded_name_candidate_only"]+=1
    need(sum(dispositions.values())==len(rows),"FDA occurrence lost")
    return dispositions, dropped_cms, sum(len(v)>1 for v in fda.values())

def self_check():
    def f(name,addr,suite="",postal="01234"):
        return [name,addr,suite,"","Example","AA",postal,"0101010101",""]
    def c(name,addr,postal="01234",id="000123"):
        return {"ccn":id,"name":name,"address":addr,"city":"Example","state":"AA","zip":postal}
    a,b,d=match([f("One","4 Oak Street","Suite 7")],[c("One","4 Oak St #7")])
    need(a=={"unique_location_and_recorded_name_candidate_only":1} and not b and not d,"positive")
    a,_,_=match([f("Two","4 Oak Street","Suite 7")],[c("One","4 Oak St #7")])
    need(a=={"unique_location_different_recorded_name":1},"public name mismatch")
    a,_,_=match([f("One","4 Oak Street","Suite 9")],[c("One","4 Oak St #7")])
    need(a=={"no_literal_cms_hospital_location":1},"different unit")
    a,_,d=match([f("One","4 Oak Street"),f("Two","4 Oak Street")],[c("One","4 Oak St")])
    need(a=={"ambiguous_reported_location":2} and d==1,"many-to-one removal")
    a,_,_=match([f("One","4 Oak Street")],[c("One","4 Oak St"),c("One","4 Oak St",id="000124")])
    need(a=={"ambiguous_reported_location":1},"one-to-many removal")
    a,_,_=match([f("One","4 Oak Street",postal="01234-4321")],[c("One","4 Oak St","01234-1234")])
    need(a=={"conflicting_published_zip_plus_four":1},"full postal conflict")
    a,_,_=match([f("One","4 Oak Street")],[c("One","4 Oak St","11234")])
    need(a=={"no_literal_cms_hospital_location":1},"leading zero protected")
    need(fields(b"A|Address|||City|AA|01234|999|\r\n")[0][8]=="","blank final field")
    for p in (b"A|Address|City|AA|01234|999\r\n",b"A|Address|||City|AA|1234|999|\r\n"):
        try:
            fields(p)
        except ValueError:
            pass
        else:
            raise ValueError("bad FDA fixture accepted")

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fda_zip",nargs="?",type=Path)
    ap.add_argument("cms_directory",nargs="?",type=Path)
    q=ap.parse_args()
    self_check()
    if q.fda_zip is None and q.cms_directory is None:
        print("10 exact association and parser controls passed")
        return
    need(q.fda_zip is not None and q.cms_directory is not None,"Both pinned inputs required")
    pin(q.fda_zip.read_bytes(),FDA_SHA)
    with ZipFile(q.fda_zip) as z:
        info=z.infolist()
        need(len(info)==1 and info[0].filename=="public.txt" and info[0].file_size==955877
             and info[0].CRC==0x4ed68376,"Unexpected ZIP member")
        raw=z.read(info[0])
        pin(raw,TEXT_SHA)
    cms=q.cms_directory.read_bytes()
    pin(cms,CMS_SHA)
    cms=json.loads(cms)
    need(cms["source"]=="hospital" and cms["release"]==CMS_RELEASE
         and cms["row_count"]==len(cms["records"])==5435,"Hospital directory scope mismatch")
    row=fields(raw)
    need(len(row)==9136,"FDA source occurrence count mismatch")
    m,d,ambiguities=match(row,cms["records"])
    n=words("Mammography Center of Monterey")
    a=loc("798 Cass St Ste 205","Monterey","CA","93940")
    out={"fda_published_row_occurrences":len(row), "cms_directory_release":CMS_RELEASE,
        "cms_hospitals":len(cms["records"]), "cms_unqualified_location":d,
        "reported_fda_geography_codes":len({r[5] for r in row}),
        "duplicated_normalized_fda_locations":ambiguities,
        "field_max_observed":[max(map(len,(r[i] for r in row))) for i in range(9)],
        "field_blank":[sum(not r[i].strip() for r in row) for i in range(9)],
        "association_dispositions":m,
        "monterey_notice_exact_published_name_occurrences":sum(words(r[0])==n for r in row),
        "monterey_notice_full_reported_location_occurrences":sum(
          loc(" ".join(r[1:4]),r[4],r[5],r[6])==a for r in row),
        "verified_cms_same_facility_links":0,
        "output":"aggregate public-source research only; not a certification decision"}
    print(json.dumps(out,sort_keys=True,indent=2))

if __name__=="__main__":
    main()
