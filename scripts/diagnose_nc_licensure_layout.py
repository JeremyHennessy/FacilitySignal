"""Exact-edition layout diagnostic; no literal row data or private inputs."""
import hashlib
import io
import json
import unittest
from collections import Counter
from openpyxl import load_workbook, Workbook
from scripts.qualify_nc_licensure_workbooks import SOURCES, download, zip_gate, require, category, MAX_ROWS, MAX_COLUMNS, MAX_SHEETS
import re

EDITION = {
    "hospital": "10c1f948c60942ec74b0cd45c769e730ba2502104e8a86da96ec18786b281a00",
    "ambulatory_surgical": "f585bee409bb8e44a7b87ccff361599507d8b6627d0945fa003edd77cbde841b",
}
# Exact normalized label vocabulary; never emit unknown literals, names or identifiers.
EXTRA = {
    "facility": {"name of hospital", "name of ambulatory surgical facility", "facility provider name", "hospital facility name", "facility dba", "dba name", "dba", "facilityname", "facname", "facility nm", "fac name"},
    "license": {"lic", "lic no", "lic number", "licence", "licensure number", "licensure no", "lic num", "licnum", "licno", "licensenumber", "license num", "hospital license number"},
    "explicit_fid": {"fid no", "fid num", "fidnumber", "facilityid"},
    "provider": {"licensee", "licensee name", "legal name", "legal business name", "owner name"},
    "site_address": {"site address 1", "site address 2", "site street address", "physical address 1", "physical address 2", "site city", "site state", "site zip", "site zip code"},
    "mailing_address": {"mail address 1", "mail address 2", "mailing address 1", "mailing address 2", "mail city", "mail state", "mail zip", "mailing city", "mailing state", "mailing zip", "mailing zip code"},
    "ambiguous_address": {"address 1", "address 2", "street 1", "street 2", "addr", "addr1", "addr2", "address1", "address2"},
    "administrator": {"admin", "admin name", "administrator contact", "contact person"},
    "county": {"countyname", "county code"},
    "beds": {"bed count", "total licensed beds", "licensed bed count"},
    "operating_rooms": {"or", "or count", "number of operating rooms"},
    "phone": {"tel", "telephone number"},
    "zip": {"zip5", "zip 5", "postal code"},
}
def label(value):
    base=category(value)
    if base: return base
    if not isinstance(value,str) or len(value)>100: return None
    key=re.sub(r"[^a-z0-9]+"," ",value.lower()).strip()
    return next((k for k,v in EXTRA.items() if key in v),None)

def state(cell):
    v=cell.value
    if v is None or v=="": return "empty"
    if cell.data_type=="f": return "formula"
    if isinstance(v,str): return "text"
    if type(v) is bool: return "boolean"
    if type(v) in (int,float): return "number"
    if cell.is_date: return "date"
    return "other"

def profile(raw, expected):
    require(hashlib.sha256(raw).hexdigest()==expected,"NC workbook layout edition drift")
    zip_gate(raw)
    b=load_workbook(io.BytesIO(raw),read_only=False,data_only=False,keep_links=False)
    try:
        require(0<len(b.worksheets)<=MAX_SHEETS,"NC workbook layout sheet bound")
        result=[]
        for s in b.worksheets:
            require(0<s.max_row<=MAX_ROWS and 0<s.max_column<=MAX_COLUMNS,"NC workbook layout dimensions")
            leading=[]; shapes=Counter(); nonempty=0
            for i,row in enumerate(s.iter_rows(),1):
                populated=[(j,c) for j,c in enumerate(row,1) if state(c)!="empty"]
                if not populated: continue
                nonempty+=1
                shapes[",".join(str(j) for j,c in populated)]+=1
                if i<=20:
                    leading.append({"row":i,"nonempty_columns":[j for j,c in populated],
                        "types":dict(Counter(state(c) for j,c in populated)),
                        "recognized_label_positions":[[j,label(c.value)] for j,c in populated if label(c.value)],
                        "bold_positions":[j for j,c in populated if c.font.bold]})
            result.append({"rows":s.max_row,"columns":s.max_column,"nonempty_rows":nonempty,
              "leading_row_layout":leading,"merged_ranges":[[r.min_row,r.min_col,r.max_row,r.max_col] for r in s.merged_cells.ranges],
              "row_shape_counts":[{"positions":k,"rows":v} for k,v in shapes.most_common(12)],
              "other_row_shape_count":sum(v for k,v in shapes.most_common()[12:])})
        return {"source_sha256":expected,"worksheets":result,"retained_rows":0,"private_inputs":0,"azure_writes":0,"public_promotion":False}
    finally: b.close()

def run():
    out={}
    for k,url in SOURCES.items():
        raw,validators=download(url)
        out[k]=profile(raw,EDITION[k])
    return {"status":"LAYOUT_DIAGNOSTIC_PASS","sources":out,"scope":"Exact edition, structural layout and fixed vocabulary label positions only; not a qualified header, no identifiers or row records retained."}

class Fixture(unittest.TestCase):
    def test_no_literal_leak_and_split_headers(self):
        b=Workbook();s=b.active;s.append(["Facility / Provider Name","Lic No","FID No"]);s.append(["PRIVATE NAME","PRIVATE LICENSE","123456"]);s.merge_cells("A3:C3");s["A3"]="PRIVATE NOTE"
        f=io.BytesIO();b.save(f);b.close();raw=f.getvalue()
        out=profile(raw,hashlib.sha256(raw).hexdigest())
        rows=out["worksheets"][0]["leading_row_layout"]
        self.assertEqual(rows[0]["recognized_label_positions"],[[1,"facility"],[2,"license"],[3,"explicit_fid"]])
        self.assertEqual(rows[1]["recognized_label_positions"],[])
        serialized=json.dumps(out)
        for x in ("PRIVATE NAME","PRIVATE LICENSE","123456","PRIVATE NOTE"):self.assertNotIn(x,serialized)
        self.assertEqual(out["worksheets"][0]["merged_ranges"],[[3,1,3,3]])
        with self.assertRaises(ValueError):profile(raw,"0"*64)

if __name__=="__main__":
    try: print("FACILITYSIGNAL_NC_LICENSURE_LAYOUT",json.dumps(run(),sort_keys=True))
    except Exception as e:
        print("FACILITYSIGNAL_NC_LICENSURE_LAYOUT_FAILED",type(e).__name__,getattr(e,"code",None))
        raise SystemExit(1) from None
