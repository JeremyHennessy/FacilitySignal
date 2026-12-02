"""Enumerate official CMS Hospitals PDC metadata without claiming row acquisition."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from collect_cms import BASE,get_json

URL=BASE+"/api/1/metastore/schemas/dataset/items"

def reconcile(data):
    if not isinstance(data,list):
        raise ValueError("unexpected CMS metastore response")
    entries={}
    for item in data:
        if not isinstance(item,dict):
            raise ValueError("unexpected dataset metadata")
        if "Hospitals" not in item.get("theme",[]):
            continue
        ident=item.get("identifier")
        # Official IDs need not use the former four-plus-four Socrata shape.
        if not isinstance(ident,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}",ident):
            raise ValueError("invalid hospital dataset identifier: "+repr(ident))
        if ident in entries:
            raise ValueError("duplicate hospital dataset identifier: "+ident)
        if not isinstance(item.get("title"),str):
            raise ValueError("missing dataset title")
        entries[ident]={"id":ident,"title":item["title"],"publisher_url":BASE+"/dataset/"+ident,
                        "access":item.get("accessLevel"),"released":item.get("released"),"modified":item.get("modified"),
                        "distributions":[{k:d[k] for k in ("downloadURL","mediaType","describedBy","describedByType") if k in d} for d in item.get("distribution",[])],
                        "source_row_count":None,"source_column_count":None,"acquired_rows":None,"retained_rows":None,
                        "archived_verified_rows":None,"facility_associations":None,"unmatched_associations":None,
                        "application_accessible_rows":None,"retained_fields":None,"excluded_fields":None,"historical_editions":None,
                        "native_dossier_sections":None,"search_verified":None,"export_verified":None,
                        "production_deployment_verified":None,"live_acceptance_verified":None,
                        "status":"DISCOVERED_METADATA_ONLY",
                        "limitations":"Reconcile existing source and field receipts before acquisition."}
    if "xubh-q36u" not in entries:
        raise ValueError("hospital collection missing General Information")
    records=[entries[k] for k in sorted(entries)]
    return {"format_version":1,"publisher":URL,"topic":"Hospitals","dataset_count":len(records),
            "scope":"All exact Hospitals theme records in official metastore response; historical coverage separate.",
            "metadata_sha256":sha256(json.dumps(records,sort_keys=True,separators=(",",":")).encode()).hexdigest(),
            "datasets":records}

def main():
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True);args=p.parse_args()
    result=reconcile(get_json(URL))
    with args.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2,ensure_ascii=True);f.write("\n")
    print("CMS_HOSPITAL_CATALOG",json.dumps({"dataset_count":result["dataset_count"],"metadata_sha256":result["metadata_sha256"]}),flush=True)

if __name__=="__main__":
    main()
