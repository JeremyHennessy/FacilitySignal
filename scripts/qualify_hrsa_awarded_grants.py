"""FS-061: separate awarded-grants qualification and active dictionary review.

No recipient rows, identifiers, names, coordinates or free text are retained.
A structural pass is not a monetary or institutional linkage qualification.
"""
import argparse
import csv
import hashlib
import json
import re
import tempfile
import urllib.error
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from openpyxl import load_workbook
from scripts import qualify_hrsa_grants as prior

AWARDED = prior.ROOT + "FS_EHB_AWARD_GRANT_FA_AGR_MVX.csv"
AWARDED_DICT = prior.ROOT + "Awarded_Grants_Data_Download_Metadata.xlsx"
ACTIVE_DICT_SHA = "eb9cc416ba4df7db12c7ab36be721fb40d6820d671535f1d454adc8178f18836"
ACTIVE_FIELDS = {"Award Year", "Grant Number", "Grant Serial Number",
                 "Project Period Start Date", "Grant Project Period End Date",
                 "HRSA Program Area Code", "Grant Program Name",
                 "Grantee Type Description", "DUNS Number", "Unique Entity Identifier"}
AMOUNT = re.compile(r"^[+-]?\d+(?:\.\d{1,2})?$")
def require(ok, reason):
    prior.require(ok, reason)

def structure(path):
    """Independent schema; never assume awarded and active have the same grain."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        head = next(reader)
        trailing = bool(head and head[-1] == "")
        fields = head[:-1] if trailing else head
        require(1 <= len(fields) <= 150 and all(x.strip() and len(x)<=150 for x in fields), "header shape")
        require(len({x.strip().casefold() for x in fields}) == len(fields), "duplicate header")
        require(all("\r" not in x and "\n" not in x for x in fields), "header newline")
        counts = [0]*len(fields)
        amounts = {i: Counter() for i,x in enumerate(fields) if "amount" in x.casefold() or "dollar" in x.casefold()}
        width_counts=Counter()
        n=0
        for row in reader:
            n+=1
            require(n<=prior.MAX_ROWS,"row bound")
            width_counts[str(len(row))]+=1
            require(len(row)==len(fields) or (trailing and len(row)==len(head) and row[-1]==""),"row width or unnamed value")
            for i,v in enumerate(row[:len(fields)]):
                v=v.strip()
                counts[i]+=bool(v)
                if i in amounts:
                    k="blank" if not v else "plain_decimal" if AMOUNT.fullmatch(v) else "other_lexical_form"
                    amounts[i][k]+=1
        require(n>0,"empty CSV")
        return {"rows":n,"header_positions":len(head),"named_columns":len(fields),
                "excluded_empty_trailing_ordinal":len(head) if trailing else None,
                "width_counts":dict(width_counts),
                "fields":[{"header":h,"ordinal":i+1,"nonblank":counts[i],"blank":n-counts[i]} for i,h in enumerate(fields)],
                "amount_label_lexical_profiles":{fields[i]:dict(c) for i,c in amounts.items()}}

def active_dictionary_review(path):
    # Source-specific pinned workbook only: this is publisher documentation, not CSV values.
    require(hashlib.sha256(path.read_bytes()).hexdigest()==ACTIVE_DICT_SHA,"active dictionary edition drift")
    prior.inspect_dictionary(path, sorted(ACTIVE_FIELDS))
    book=load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        sheet=book.worksheets[0]
        sheet.reset_dimensions()
        rows=sheet.iter_rows(values_only=True)
        header=next(rows)
        require(len(header)<=30,"dictionary width")
        result={}
        for i,row in enumerate(rows,2):
            require(i<=100 and len(row)<=30,"dictionary dimensions")
            if row and row[0] in ACTIVE_FIELDS:
                require(row[0] not in result,"duplicate dictionary field")
                cells=[{"column":j+1,"text":str(v)} for j,v in enumerate(row) if v is not None]
                require(all(len(c["text"])<=5000 for c in cells),"dictionary cell bound")
                result[row[0]]={"worksheet":1,"row":i,"cells":cells}
        require(set(result)==ACTIVE_FIELDS,"active dictionary coverage")
        return {"header":[str(v) if v is not None else None for v in header],"literal_documentation":result,
                "fields_reviewed":len(result),"domain_qualification":"pending independent interpretation"}
    finally:
        book.close()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--audit",type=Path,required=True)
    a=p.parse_args()
    result={"source_id":"FS-061","cohort":"awarded_grants","retrieved_at":datetime.now(timezone.utc).isoformat(),
            "catalog":"https://catalog.data.gov/dataset/grants","license":"https://creativecommons.org/publicdomain/zero/1.0/",
            "status":"not_qualified","institutional_rows_retained":0,"azure_bytes_written":0,
            "public_row_release":False,"financial_values_qualified":False,"canonical_links":0}
    prior.LIMITS.update({AWARDED:125_000_000,AWARDED_DICT:2_000_000})
    try:
        with tempfile.TemporaryDirectory(prefix="fs-hrsa-awarded-") as d:
            root=Path(d)
            result["stage"]="active_dictionary"
            active=root/"active.xlsx"
            result["active_dictionary_receipt"]=prior.acquire(prior.DICT,active)
            if result["active_dictionary_receipt"]["sha256"]==ACTIVE_DICT_SHA:
                result["active_dictionary_review"]=active_dictionary_review(active)
            else:
                result["active_dictionary_review"]={"status":"edition_drift_no_historical_mapping"}
            result["stage"]="awarded_dictionary"
            meta=root/"awarded.xlsx"
            result["dictionary_receipt"]=prior.acquire(AWARDED_DICT,meta)
            result["stage"]="awarded_csv"
            data=root/"awarded.csv"
            result["csv_receipt"]=prior.acquire(AWARDED,data)
            result["stage"]="awarded_structure"
            result["profile"]=structure(data)
            result["stage"]="awarded_dictionary_alignment"
            result["dictionary"]=prior.inspect_dictionary(meta,[x["header"] for x in result["profile"]["fields"]])
            result["status"]="structural_screen_pass"
            result["stage"]="complete"
    except Exception as e:
        result["error_class"]=type(e).__name__
        if isinstance(e,prior.QualificationError): result["qualification_reason"]=str(e)
        if isinstance(e,urllib.error.HTTPError): result["http_status"]=e.code
    with a.audit.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2);f.write("\n")
    print("FACILITYSIGNAL_HRSA_AWARDED_SCREEN",json.dumps(result),flush=True)
    return 0 if result["status"]=="structural_screen_pass" else 1

if __name__=="__main__":
    raise SystemExit(main())
