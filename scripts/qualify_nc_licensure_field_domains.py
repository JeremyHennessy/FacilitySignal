"""Exact-edition diagnostic: distinguish duplicate address labels and provider/capacity fields.

Only allowlisted header labels, column positions and aggregate native domains leave
the process. No names, addresses, identifiers, raw workbook or row records retained.
No licence/CCN/FID equivalence or site attribution is asserted.
"""
import hashlib
import io
import json
import re
import unittest
from collections import Counter
from openpyxl import Workbook, load_workbook
from scripts.qualify_nc_licensure_workbooks import SOURCES, download, zip_gate, require

CONTRACT = {
    "hospital": ("10c1f948c60942ec74b0cd45c769e730ba2502104e8a86da96ec18786b281a00",3,4,122,124,43,(11,16)),
    "ambulatory_surgical": ("f585bee409bb8e44a7b87ccff361599507d8b6627d0945fa003edd77cbde841b",4,5,168,170,22,(11,15)),
}
STREET = {"site address","site address 1","site address 2","site street","site street address","physical address","physical address 1","physical address 2","facility address"}
PROVIDER = {"provider","provider no","provider number","provider id","provider num","providernumber","providerno","prov no","prov num","medicare provider","medicare provider no","medicare provider number","ccn","cms certification number","cms provider number","federal provider number"}
CAPACITY = re.compile(r"(?:(?:hospital |licensed |total |general |psych |psychiatric |abuse |rehab |rehabilitation |hospice |acute care |nursing |swing |long term care )?(?:beds?|bed count|bed number)|(?:beds?|bed count) (?:general|psych|psychiatric|abuse|rehab|rehabilitation|hospice|total|licensed)|(?:total |number of )?(?:operating rooms?|or rooms?|ors)|(?:c section|cesarean section|ambulatory surgery|inpatient surgery|shared inpatient ambulatory surgery|endoscopy|open heart surgery|other surgery)(?: (?:rooms?|ors?|operating rooms?))?)")
PO = re.compile(r"^\s*(?:p\s*\.?\s*o\s*\.?\s*box\b|post office box\b)",re.I)

def norm(v):
    return re.sub(r"[^a-z0-9]+"," ",v.lower()).strip() if isinstance(v,str) and len(v)<=100 else ""

def domain(c):
    v=c.value
    if v is None or v=="":return "missing"
    if c.data_type=="f":return "formula_unqualified"
    if isinstance(v,str):return "text" if v.strip() else "blank_text"
    if type(v) is int:return "native_integer"
    if type(v) is float:return "native_float"
    return "other_unqualified"

def value_state(c):
    d=domain(c)
    if d in {"missing","blank_text","formula_unqualified","other_unqualified"}:return d
    v=c.value
    if d=="native_integer" or d=="native_float":
        if not float(v).is_integer():return "nonintegral_native_number"
        return "negative_native_number" if v<0 else "zero_native_number" if v==0 else "positive_native_number"
    if re.fullmatch(r"[0-9]+",v):return "digit_text"
    return "other_text"

def provider_state(c):
    d=domain(c)
    if d=="text":
        return "six_digit_text" if re.fullmatch(r"[0-9]{6}",c.value) else "other_text"
    if d=="native_integer":
        return "six_digit_native_integer" if 100000<=c.value<=999999 else "native_integer_requires_format_review"
    return d

def inspect(raw,contract):
    digest,h,first,last,rows,cols,street=contract
    require(hashlib.sha256(raw).hexdigest()==digest,"NC field diagnostic edition drift")
    zip_gate(raw)
    book=load_workbook(io.BytesIO(raw),read_only=False,data_only=False,keep_links=False)
    try:
        require(len(book.worksheets)==1,"NC field diagnostic sheet count")
        s=book.worksheets[0]
        require((s.max_row,s.max_column)==(rows,cols),"NC field diagnostic dimensions")
        hdr=s[h]
        labels={i:norm(hdr[i-1].value) for i in range(1,cols+1)}
        require(all(labels[i] in STREET for i in street),"NC field diagnostic street label drift")
        provider={i:v for i,v in labels.items() if v in PROVIDER}
        capacity={i:v for i,v in labels.items() if CAPACITY.fullmatch(v)}
        pa={i:Counter() for i in provider}
        ca={i:Counter() for i in capacity}
        occupancy=Counter()
        po={i:0 for i in street}
        distinct={i:set() for i in provider}
        for j in range(first,last+1):
            row=s[j]
            require(any(domain(c)!="missing" for c in row),"NC field diagnostic empty record")
            a,b=(row[i-1] for i in street)
            da,db=domain(a),domain(b)
            if da==db=="text":
                occupancy["both_exact_equal" if a.value==b.value else "both_text_different"]+=1
            elif da=="text" and db in {"missing","blank_text"}:occupancy["first_only"]+=1
            elif db=="text" and da in {"missing","blank_text"}:occupancy["second_only"]+=1
            elif da in {"missing","blank_text"} and db in {"missing","blank_text"}:occupancy["neither"]+=1
            else:occupancy["other_unqualified_pair"]+=1
            for i in street:
                c=row[i-1]
                if domain(c)=="text" and PO.match(c.value):po[i]+=1
            for i in provider:
                c=row[i-1]; state=provider_state(c);pa[i][state]+=1
                if state=="six_digit_text":distinct[i].add(c.value)
            for i in capacity:ca[i][value_state(row[i-1])]+=1
        n=last-first+1
        require(sum(occupancy.values())==n and all(sum(c.values())==n for c in [*pa.values(),*ca.values()]),"NC field diagnostic count parity")
        return {"source_sha256":digest,"header_row":h,"record_rows":n,
                "street_header_columns":[{"column":i,"normalized_allowlisted_label":labels[i],"po_box_prefix_rows":po[i]} for i in street],
                "street_native_pair_domains":dict(occupancy),
                "provider_header_columns":[{"column":i,"normalized_allowlisted_label":provider[i],"native_domains":dict(pa[i]),"distinct_six_digit_text_literals":len(distinct[i])} for i in provider],
                "capacity_header_columns":[{"column":i,"normalized_allowlisted_label":capacity[i],"native_domains":dict(ca[i])} for i in capacity],
                "unclassified_nonempty_headers":sum(bool(v) and i not in street and i not in provider and i not in capacity for i,v in labels.items()),
                "site_role_assignment":False,"provider_ccn_equivalence":False,"fid_equivalence":False,"capacity_unit_qualification":False,
                "retained_rows":0,"confirmed_property_links":0}
    finally:book.close()

def qualify():
    result={}
    for name,url in SOURCES.items():
        raw,_=download(url)
        result[name]=inspect(raw,CONTRACT[name])
    return {"status":"FIELD_DOMAIN_PASS","sources":result,"workbooks_acquired":len(result),
            "successful_http_requests":3*len(result),"private_inputs":0,"azure_writes":0,
            "public_row_promotion":False,"scope":"Exact-edition address pair, provider identifier and capacity header/domain diagnostic; not a property, equipment, capacity or CCN qualification."}

class Fixture(unittest.TestCase):
    def test_native_domains_and_privacy(self):
        w=Workbook();s=w.active
        s.append(["Site Address","Site Address","Provider Number","General Beds","CEO Name"])
        s.append(["SECRET_A",None,"012345",0,"PERSON_A"])
        s.append(["SECRET_B","SECRET_B",123456,5,"PERSON_B"])
        s.append(["PO Box 123","SECRET_C","bad","=1+1","PERSON_C"])
        stream=io.BytesIO();w.save(stream);w.close();raw=stream.getvalue()
        c=(hashlib.sha256(raw).hexdigest(),1,2,4,4,5,(1,2))
        out=inspect(raw,c)
        self.assertEqual(out["street_native_pair_domains"],{"first_only":1,"both_exact_equal":1,"both_text_different":1})
        self.assertEqual(out["street_header_columns"][0]["po_box_prefix_rows"],1)
        self.assertEqual(out["provider_header_columns"][0]["native_domains"],{"six_digit_text":1,"six_digit_native_integer":1,"other_text":1})
        self.assertEqual(out["capacity_header_columns"][0]["native_domains"],{"zero_native_number":1,"positive_native_number":1,"formula_unqualified":1})
        for v in ("SECRET_A","SECRET_B","PERSON_A","012345","PO Box 123"):self.assertNotIn(v,json.dumps(out))
        self.assertFalse(out["site_role_assignment"])
        with self.assertRaises(ValueError):inspect(raw,("0"*64,*c[1:]))

if __name__=="__main__":
    try:print("FACILITYSIGNAL_NC_FIELD_DOMAIN",json.dumps(qualify(),sort_keys=True))
    except Exception as e:
        print("FACILITYSIGNAL_NC_FIELD_DOMAIN_FAILED",type(e).__name__,getattr(e,"code",None),str(e) if isinstance(e,ValueError) and str(e).startswith(("NC field diagnostic ","NC workbook ")) else "")
        raise SystemExit(1) from None
