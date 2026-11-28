"""Offline exact-edition title coverage audit; do not emit rows or admit a join."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

import openpyxl

ZIP_SHA = "5652b770c67e66bae74975b77a3fb4657b667a0b4dff33cefd1cf36a1e9f29c5"
DIR_SHA = "222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"
CMS_SHA = "751025b70cf5ec89d0dca514a026851d9e21dee64b2e30947f2de4b05c033cb9"
SOURCE = "https://catalog.data.gov/dataset/va-community-care-comparison-vac3-fy2026-all-facilities"
VA = "Acute Care - Veterans Administration"
DOD = "Acute Care - Department of Defense"
SHEET = re.compile(r"VAC3_FY26_Q1/FY26Q1/(VAC3-[0-9]+_[^/]+)_FY26Q1\.xlsx")
KEY_LABEL = re.compile(r"CMS Certification Number|Provider Number|Station (?:ID|Number)|\bCCN\b|Street Address|Postal Code|ZIP Code", re.I)
BIG_SPRING = re.compile("BIG SPRING|WEST TEXAS|O.BRIEN", re.I)

def pinned(path,digest):
    b=Path(path).read_bytes()
    if sha256(b).hexdigest()!=digest:
        raise ValueError("Edition checksum drift")
    return b

def qualify(archive,directory,cms):
    av=pinned(archive,ZIP_SHA)
    dv=json.loads(pinned(directory,DIR_SHA))
    cv=json.loads(pinned(cms,CMS_SHA))
    rows=dv["records"]
    if dv["release"]!="2026-11-12" or len(rows)!=5435 or len({r["ccn"] for r in rows})!=5435:
        raise ValueError("Directory scope drift")
    held={r["ccn"]:r["name"] for r in rows if re.fullmatch(r"[0-9]{5}F",r["ccn"])}
    expected=cv["results"]
    if cv["count"]!=164 or len(held)!=164 or len(expected)!=164 or {r["facility_id"] for r in expected}!=set(held):
        raise ValueError("Publisher projection membership drift")
    if any(set(r)!={"facility_id","hospital_type"} or r["hospital_type"] not in (VA,DOD) for r in expected):
        raise ValueError("Unexpected CMS subtype projection")
    typed=[held[r["facility_id"]] for r in expected if r["hospital_type"]==VA]
    if len(typed)!=132 or len(set(typed))!=132:
        raise ValueError("Unexpected VA subtype membership")
    with ZipFile(BytesIO(av)) as z:
        members=[n for n in z.infolist() if SHEET.fullmatch(n.filename)]
        if len(members)!=132 or len({n.filename for n in members})!=132 or any(n.file_size>50000 for n in members):
            raise ValueError("Unexpected workbook member set")
        if z.testzip():
            raise ValueError("ZIP CRC failed")
        titles=set(); explicit_labels=0; big_spring=0
        for n in members:
            w=openpyxl.load_workbook(BytesIO(z.read(n)),read_only=True,data_only=True,keep_links=False)
            try:
                sh=w.active
                if len(w.sheetnames)!=1 or sh.title!=SHEET.fullmatch(n.filename).group(1)[:31] or (sh.max_row,sh.max_column)!=(79,19):
                    raise ValueError("Worksheet shape drift")
                r=list(sh.values)
                name=r[3][1]
                if r[0][2]!="VA Community Care Comparison (VAC3)" or not isinstance(name,str) or not name.strip() or name in titles:
                    raise ValueError("Unexpected workbook title shape")
                if r[7].count(name)!=1:
                    raise ValueError("Workbook distinct facility header not verified")
                titles.add(name)
                explicit_labels+=any(KEY_LABEL.search(x) for rr in r for x in rr if isinstance(x,str))
                big_spring+=bool(BIG_SPRING.search(n.filename+" "+name))
            finally:
                w.close()
    return {
        "source":SOURCE,"edition":"FY2026 Q1","archive_bytes":len(av),"archive_sha256":ZIP_SHA,
        "directory_release":dv["release"],"directory_sha256":DIR_SHA,"cms_federal_partition_response_sha256":CMS_SHA,
        "worksheets_title_screened":len(titles),"cms_va_subtype_titles":len(typed),
        "exact_title_intersection":len(titles.intersection(typed)),"exact_title_sets_equal":titles==set(typed),
        "workbooks_with_screened_key_label":explicit_labels,"workbook_titles_or_paths_with_big_spring_cue":big_spring,
        "accepted_provider_identity_joins":0,"published_metrics":0,
        "limits":["Exact publisher titles are corroboration, not certified identifiers or physical sites.",
                  "Label search is limited to explicit CCN, provider number, station ID/number and address/postal labels.",
                  "Edition labels are not individual measure periods; reporting windows are supplied separately.",
                  "Some VAC3 measures are sourced from CMS; equality is not independent performance validation."]
    }

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive");p.add_argument("directory");p.add_argument("cms")
    print(json.dumps(qualify(**vars(p.parse_args())),indent=2,sort_keys=True))
