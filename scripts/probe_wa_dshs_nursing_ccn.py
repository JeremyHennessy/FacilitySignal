"""R05 bounded state-to-federal candidate comparison; aggregate output only.
No names, addresses, coordinates, IDs or source rows printed or retained.
This is a separate joint provider-type/identifier query, not a repeat of the
earlier marginal identifier profile. No physical property links are asserted.
"""
import collections
import hashlib
import json
import pathlib
import re
import urllib.error
from scripts.probe_wa_dshs_nursing_gis import (
    retrieve, edition, checked_count, CURRENT, ITEM, ContractError,
)
from scripts.probe_wa_dshs_nursing_identity import MAX_CURRENT

DIRECTORY_SHA = "36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce"
DIRECTORY_PATH = pathlib.Path("web/public-directory/nursing.json")
FIELD = "nf_fed_provider_num"
TYPE = "nf_Loc_Type"

def directory(raw):
    if hashlib.sha256(raw).hexdigest() != DIRECTORY_SHA:
        raise ContractError("directory_digest")
    d = json.loads(raw)
    rows = d.get("records")
    if d.get("source") != "nursing" or d.get("release") != "2026-10-28" or not isinstance(rows,list) or len(rows)!=14686 or d.get("row_count")!=len(rows):
        raise ContractError("directory_scope")
    index = collections.Counter()
    other_native_rows = 0
    for row in rows:
        if row.get("state") == "WA":
            ccn = row.get("ccn")
            if not isinstance(ccn,str) or not ccn:
                raise ContractError("directory_ccn")
            if re.fullmatch(r"[0-9]{6}",ccn):
                index[ccn] += 1
            else:
                other_native_rows += 1
    if not index:
        raise ContractError("directory_wa_empty")
    return index, other_native_rows

def compare(value, index, expected):
    rows = value.get("features")
    if not isinstance(rows,list) or value.get("exceededTransferLimit") or len(rows)>MAX_CURRENT:
        raise ContractError("joint_scope")
    groups = set()
    counts = collections.Counter()
    for feature in rows:
        if not isinstance(feature,dict) or set(feature)!={"attributes"}:
            raise ContractError("joint_shape")
        a=feature["attributes"]
        if not isinstance(a,dict) or set(a)!={FIELD,TYPE,"n"}:
            raise ContractError("joint_fields")
        typ, ccn, n = a[TYPE], a[FIELD], a["n"]
        if typ not in ("NF","IM") or (ccn is not None and not isinstance(ccn,str)) or type(n) is not int or not 0<n<=MAX_CURRENT:
            raise ContractError("joint_domain")
        key=(typ,ccn)
        if key in groups:
            raise ContractError("duplicate_group")
        groups.add(key)
        counts["rows"]+=n
        counts[typ+"_rows"]+=n
        if typ!="NF":
            kind="other_provider_type"
        elif ccn is None or ccn=="":
            kind="missing"
        elif not re.fullmatch(r"[0-9]{6}",ccn):
            kind="other_format"
        elif n!=1:
            kind="multiple_state_observations"
        elif index.get(ccn,0)==1:
            kind="single_directory_candidate"
        elif index.get(ccn,0)>1:
            kind="multiple_directory_candidates"
        else:
            kind="no_directory_candidate"
        counts[kind]+=n
    if counts["rows"]!=expected:
        raise ContractError("joint_reconciliation")
    return dict(sorted(counts.items()))

def qualify(raw,fetch=retrieve):
    index, other_native_rows=directory(raw)
    evidence={}
    def call(label,path,params):
        result,receipt=fetch(path,params)
        evidence[label]=receipt
        return result
    before=edition(call("before","",{"f":"json"}))
    count=checked_count(call("count","/query",{"f":"json","where":CURRENT,"returnCountOnly":"true","returnGeometry":"false"}))
    if not 0<count<=MAX_CURRENT:
        raise ContractError("current_bound")
    results=compare(call("joint","/query",{"f":"json","where":CURRENT,"returnGeometry":"false",
        "groupByFieldsForStatistics":TYPE+","+FIELD,
        "outStatistics":json.dumps([{"statisticType":"count","onStatisticField":"OBJECTID","outStatisticFieldName":"n"}],separators=(",",":"))}),index,count)
    if edition(call("after","",{"f":"json"}))!=before or evidence["before"]["sha256"]!=evidence["after"]["sha256"]:
        raise ContractError("edition_changed")
    return {"status":"PASS","scope":"current_state_to_historical_federal_directory_candidate_aggregate_only",
        "layer_item":ITEM,"edition_milliseconds":list(before),"directory_sha256":DIRECTORY_SHA,
        "directory_wa_rows":sum(index.values())+other_native_rows,"directory_wa_six_digit_rows":sum(index.values()),
        "directory_wa_other_native_rows":other_native_rows,"directory_wa_distinct_six_digit_ccns":len(index),
        "counts":results,"response_evidence":evidence,"retained_rows":0,"confirmed_provider_links":0,
        "confirmed_property_links":0,"azure_writes":0,"public_promotion":False}

def main():
    try:
        print(json.dumps(qualify(DIRECTORY_PATH.read_bytes()),sort_keys=True))
    except urllib.error.HTTPError as exc:
        print(json.dumps({"status":"STOP","http_status":exc.code}))
        return 1
    except (ContractError,urllib.error.URLError,TimeoutError,OSError) as exc:
        print(json.dumps({"status":"STOP","reason":str(exc) if isinstance(exc,ContractError) else "transport_or_file"}))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
