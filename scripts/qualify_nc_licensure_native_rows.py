"""Exact-edition NC hospital and ASC institutional row-grain qualification.

No literal identifiers, names, addresses, contacts, or unknown headers are emitted.
The contract excludes note rows and never equates a license to a state FID.
Only aggregate evidence, not a private archive or confirmed cross-source link.
"""
import hashlib
import io
import json
import re
import unittest
from collections import Counter
from openpyxl import Workbook, load_workbook
from scripts.qualify_nc_licensure_workbooks import SOURCES, download, zip_gate, require, category

CONTRACT = {
    "hospital": {"sha":"10c1f948c60942ec74b0cd45c769e730ba2502104e8a86da96ec18786b281a00",
                 "header":3,"first":4,"last":122,"rows":124,"columns":43,"nonempty":122,
                 "identity":{2:"county",3:"license",7:"facility"},"site":[11,13,14,15,16]},
    "ambulatory_surgical":{"sha":"f585bee409bb8e44a7b87ccff361599507d8b6627d0945fa003edd77cbde841b",
                 "header":4,"first":5,"last":168,"rows":170,"columns":22,"nonempty":167,
                 "identity":{2:"county",4:"license",5:"facility"},"site":[11,12,13,14,15]},
}
EXTRA = {
    "county":{"countyname","county code"},
    "license":{"lic","lic no","lic number","licence","licensure number","licensure no","lic num","licnum","licno","licensenumber","license num","hospital license number"},
    "facility":{"name of hospital","name of ambulatory surgical facility","facility provider name","hospital facility name","facility dba","dba name","dba","facilityname","facname","facility nm","fac name"},
    "explicit_fid":{"fid no","fid num","fidnumber","facilityid"},
}
SITE_ROLES = {
    "street":{"site address","site address 1","site street address","site street","physical address","physical address 1","facility address"},
    "secondary":{"site address 2","physical address 2"},
    "city":{"site city"},
    "state":{"site state"},
    "postal":{"site zip","site zip code"},
}
CAPACITY = {"beds","total beds","licensed beds","number of beds","bed count","total licensed beds","licensed bed count",
            "acute care beds","psychiatric beds","rehabilitation beds","operating rooms","or rooms",
            "total operating rooms","ors","or count","number of operating rooms","ct","ct scanners",
            "mri","mri units","pet","pet scanners","linear accelerators"}
def norm(value):
    return re.sub(r"[^a-z0-9]+"," ",value.lower()).strip() if isinstance(value,str) and len(value)<=100 else ""

def label(value):
    k=norm(value)
    return category(value) or next((p for p,v in EXTRA.items() if k in v),None)

def site_role(value):
    k=norm(value)
    return next((p for p,v in SITE_ROLES.items() if k in v),None)

def domain(cell):
    v=cell.value
    if v is None or v=="": return "missing"
    if cell.data_type=="f": return "formula_unqualified"
    if isinstance(v,str): return "text" if v.strip() else "blank_text"
    if type(v) is int:return "native_integer"
    if type(v) is float:return "native_float"
    if type(v) is bool:return "boolean_unqualified"
    return "other_unqualified"

def key(cell):
    state=domain(cell)
    # No conversion, trimming, case folding, or inferred zero padding.
    return (state,cell.value) if state in {"text","native_integer"} else None

def inspect(raw,contract):
    require(hashlib.sha256(raw).hexdigest()==contract["sha"],"NC native row edition drift")
    zip_gate(raw)
    b=load_workbook(io.BytesIO(raw),read_only=False,data_only=False,keep_links=False)
    try:
        require(len(b.worksheets)==1,"NC native row sheet count")
        s=b.worksheets[0]
        require((s.max_row,s.max_column)==(contract["rows"],contract["columns"]),"NC native row dimensions")
        h=s[contract["header"]]
        require(all(label(h[i-1].value)==name for i,name in contract["identity"].items()),"NC native identity header drift")
        header_nonempty=sum(domain(c)!="missing" for c in h)
        roles={i:site_role(h[i-1].value) for i in contract["site"]}
        # Site category evidence was previously obtained for these five positions.
        # A tuple is only qualified if the exact native labels establish each role.
        qualified_roles=(set(roles.values())==set(SITE_ROLES) and len(roles)==len(SITE_ROLES))
        fid_positions=[c.column for c in h if label(c.value)=="explicit_fid"]
        capacity_positions=[{"column":c.column,"recognized_header":norm(c.value)} for c in h if norm(c.value) in CAPACITY]
        all_nonempty=sum(any(domain(c)!="missing" for c in row) for row in s.iter_rows())
        require(all_nonempty==contract["nonempty"],"NC native nonempty count drift")
        columns={**contract["identity"],**{i:"site_"+(role or "unqualified") for i,role in roles.items()}}
        counts={i:Counter() for i in columns}
        license_col=next(i for i,v in contract["identity"].items() if v=="license")
        facility_col=next(i for i,v in contract["identity"].items() if v=="facility")
        lic=Counter(); addresses=Counter(); site_license_pairs=Counter()
        complete_identity=0
        records=0
        for i in range(contract["first"],contract["last"]+1):
            row=s[i]
            require(any(domain(c)!="missing" for c in row),"NC native record row unexpectedly empty")
            records+=1
            for j in columns:counts[j][domain(row[j-1])]+=1
            l=key(row[license_col-1])
            if l is not None: lic[l]+=1
            if l is not None and domain(row[facility_col-1])=="text":complete_identity+=1
            if qualified_roles:
                by_role={r:row[j-1] for j,r in roles.items()}
                parts=[]
                for role in ("street","secondary","city","state","postal"):
                    c=by_role[role]; v=key(c)
                    if role=="secondary" and domain(c) in {"missing","blank_text"}:v=("missing_secondary","")
                    parts.append(v)
                if all(p is not None for p in parts):
                    a=tuple(parts);addresses[a]+=1
                    if l is not None:site_license_pairs[(a,l)]+=1
        require(records==contract["last"]-contract["first"]+1 and all(sum(v.values())==records for v in counts.values()),"NC native row reconciliation")
        return {"source_sha256":contract["sha"],"header_row":contract["header"],"header_nonempty_cells":header_nonempty,
                "header_sha256":hashlib.sha256(json.dumps([c.value for c in h],default=str,ensure_ascii=True,separators=(",",":")).encode()).hexdigest(),
                "record_range":[contract["first"],contract["last"]],"record_observations":records,
                "excluded_nonempty_header_title_or_note_rows":all_nonempty-records,
                "native_column_domains":[{"column":i,"semantic_role":columns[i],"domains":dict(counts[i])} for i in sorted(columns)],
                "complete_license_and_facility_name_rows":complete_identity,
                "license_key_rows":sum(lic.values()),"distinct_typed_license_literals":len(lic),
                "license_literals_repeated":sum(n>1 for n in lic.values()),
                "site_tuple_roles_qualified":qualified_roles,"complete_native_site_tuple_rows":sum(addresses.values()),
                "distinct_native_site_tuples":len(addresses),"site_tuples_repeated":sum(n>1 for n in addresses.values()),
                "distinct_native_site_license_pairs":len(site_license_pairs),
                "explicit_fid_header_positions":fid_positions,"recognized_capacity_header_positions":capacity_positions,
                "retained_rows":0,"confirmed_property_links":0,"confirmed_project_links":0,
                "public_promotion":False},set(addresses)
    finally:b.close()

def qualify():
    result={}; site_sets={}
    for k,url in SOURCES.items():
        raw,_=download(url)
        result[k],site_sets[k]=inspect(raw,CONTRACT[k])
    both=all(v["site_tuple_roles_qualified"] for v in result.values())
    return {"status":"NATIVE_ROW_PROFILE_PASS","sources":result,
            "cross_workbook_exact_typed_site_tuple_overlap":len(set.intersection(*site_sets.values())) if both else None,
            "publisher_requests":2,"azure_writes":0,"private_inputs":0,
            "scope":"Exact native row ranges, license and physical-site field domains only. No license-to-FID equivalence, row archive, property/site merges, equipment counts, or public data promotion."}

class Fixture(unittest.TestCase):
    def test_profile_and_privacy(self):
        b=Workbook();s=b.active
        s.append(["County","License Number","Facility","Site Address","Site Address 2","Site City","Site State","Site Zip"])
        s.append(["Example","001234","PRIVATE_NAME","PRIVATE_ADDRESS",None,"CITY","NC","01234"])
        s.append(["Example",1234,"PRIVATE_NAME2","PRIVATE_ADDRESS",None,"CITY","NC","01234"])
        s.append(["Example","001234","PRIVATE_NAME3","OTHER_ADDRESS",None,"CITY","NC","01234"])
        s.append(["PRIVATE_NOTE"])
        stream=io.BytesIO();b.save(stream);b.close();raw=stream.getvalue()
        c={"sha":hashlib.sha256(raw).hexdigest(),"header":1,"first":2,"last":4,"rows":5,"columns":8,"nonempty":5,
           "identity":{1:"county",2:"license",3:"facility"},"site":[4,5,6,7,8]}
        out,addresses=inspect(raw,c)
        self.assertEqual(out["record_observations"],3)
        self.assertEqual(out["distinct_typed_license_literals"],2)
        self.assertEqual(out["license_literals_repeated"],1)
        self.assertEqual(out["distinct_native_site_tuples"],2)
        self.assertEqual(out["site_tuples_repeated"],1)
        self.assertEqual(out["explicit_fid_header_positions"],[])
        self.assertEqual(len(addresses),2)
        for literal in ("PRIVATE_NAME","PRIVATE_ADDRESS","001234","PRIVATE_NOTE"):self.assertNotIn(literal,json.dumps(out))
        with self.assertRaises(ValueError):inspect(raw,{**c,"sha":"0"*64})

if __name__=="__main__":
    try: print("FACILITYSIGNAL_NC_NATIVE_ROW_PROFILE",json.dumps(qualify(),sort_keys=True))
    except Exception as e:
        print("FACILITYSIGNAL_NC_NATIVE_ROW_PROFILE_FAILED",type(e).__name__,getattr(e,"code",None))
        raise SystemExit(1) from None
