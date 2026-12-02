import json
import unittest
from scripts.probe_wa_dshs_nursing_identity import summarize, qualify, IDS, ContractError
from scripts.probe_wa_dshs_nursing_gis import FIELDS

def group(field, value, n):
    return {"attributes":{field:value,"n":n}}

def meta():
    return {"id":1,"name":"Long Term Care Nursing Homes","geometryType":"esriGeometryPoint",
        "objectIdField":"OBJECTID","fields":[{"name":k,"type":v} for k,v in FIELDS.items()],
        "editingInfo":{"lastEditDate":10,"schemaLastEditDate":1,"dataLastEditDate":10}}

class NativeIdentity(unittest.TestCase):
    def test_license_grain(self):
        f=IDS[0]
        r=summarize({"features":[group(f,917,2),group(f,918,1),group(f,None,1)]},f,4)
        self.assertEqual(r["candidate_distinct"],2)
        self.assertEqual(r["candidate_rows_in_multiple_groups"],2)
        self.assertEqual(r["NULL"],1)
        self.assertNotIn("917",json.dumps(r))
    def test_federal_literal_not_coerced(self):
        f=IDS[1]
        r=summarize({"features":[group(f,"000123",1),group(f," 12345",1),group(f,"",1)]},f,3)
        self.assertEqual(r["six_ascii_digits"],1)
        self.assertEqual(r["other_literal"],1)
        self.assertEqual(r["EMPTY"],1)
        self.assertNotIn("000123",json.dumps(r))
    def test_reject_truncated_or_unexpected_fields(self):
        f=IDS[1]
        with self.assertRaises(ContractError):
            summarize({"features":[],"exceededTransferLimit":True},f,1)
        bad=group(f,"000123",1); bad["attributes"]["staff"]="private"
        with self.assertRaises(ContractError):
            summarize({"features":[bad]},f,1)
    def test_reject_duplicate_and_mismatch(self):
        f=IDS[0]
        with self.assertRaises(ContractError):
            summarize({"features":[group(f,99,1),group(f,99,1)]},f,2)
        with self.assertRaises(ContractError):
            summarize({"features":[group(f,99,1)]},f,2)
    def test_end_to_end_and_edition_guard(self):
        for changed in (False,True):
            calls=[]
            def fetch(path,params):
                calls.append((path,params))
                digest="a"*64
                if not path:
                    v=meta()
                    if changed and len(calls)>1: digest="b"*64
                elif "returnCountOnly" in params: v={"count":1}
                else:
                    f=params["groupByFieldsForStatistics"]
                    v={"features":[group(f,99 if f==IDS[0] else "000123",1)]}
                return v,{"bytes":10,"sha256":digest}
            if changed:
                with self.assertRaisesRegex(ContractError,"edition_changed"): qualify(fetch)
            else:
                result=qualify(fetch)
                self.assertEqual(result["retained_rows"],0)
                self.assertEqual(len(calls),5)
                self.assertTrue(all(p.get("returnGeometry")=="false" for path,p in calls if path))
                self.assertNotIn("000123",json.dumps(result))
                self.assertTrue(all("outFields" not in p for _,p in calls))
