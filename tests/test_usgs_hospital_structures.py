import copy
import json
import tempfile
import unittest
from pathlib import Path
from scripts import archive_usgs_hospital_structures as m

def meta():
    types={"objectid":"esriFieldTypeOID","fcode":"esriFieldTypeInteger",
           "pointlocationtype":"esriFieldTypeInteger","admintype":"esriFieldTypeInteger",
           **dict.fromkeys(m.FIELDS[2:8],"esriFieldTypeString")}
    return {"id":0,"name":"USGS TNM Structures","geometryType":"esriGeometryPoint","maxRecordCount":2000,
            "fields":[{"name":k,"type":v} for k,v in types.items()]}

def feature(i,**overrides):
    return {"objectid":i,"fcode":80012,"name":"Example Hospital","address":"12 Main St",
            "addressbuildingname":None,"city":"Albany","state":"NY","zipcode":"12201",
            "pointlocationtype":1,"admintype":None,**overrides}

class USGSStructuresTests(unittest.TestCase):
    def setUp(self):
        self.records=[feature(1),feature(2,name="Military Hospital"),feature(3,addressbuildingname="Other Building"),feature(4,name="No Exact Match")]
        self.key=m.frs.identity("Example Hospital","12 Main St","Albany","NY","12201")
        self.index={self.key:[("hospital","NY","010001"),("nursing","NY","010001")]}
        self.calls=[]
    def fetch(self,path,params):
        self.calls.append((path,params))
        if not path:return meta()
        if params.get("returnCountOnly")=="true":return {"count":len(self.records)}
        if params.get("returnIdsOnly")=="true":return {"objectIdFieldName":"objectid","objectIds":[r["objectid"] for r in self.records]}
        ids=list(map(int,params["objectIds"].split(",")))
        return {"features":[{"attributes":r} for r in self.records if r["objectid"] in ids]}
    def test_exact_private_projection(self):
        rows,pairs,metadata,profile=m.acquire(self.index,self.fetch)
        self.assertEqual(rows,[(1,"NY",1,None)])
        self.assertEqual(pairs,[(1,"hospital","NY","010001")])
        self.assertEqual(profile["source_feature_count"],4)
        self.assertEqual(profile["source_dispositions"],{"candidate":1,"ineligible_or_incomplete_identity":1,"separate_building_name_unresolved":1,"no_exact_institutional_candidate":1})
        self.assertTrue(all(p.get("returnGeometry")=="false" for path,p in self.calls if path))
        self.assertFalse(metadata["geometry_requested"])
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"projection.sqlite3"
            summary=json.loads(m.encode(m.project(rows,pairs,out)))
            self.assertEqual(m.recover(out,summary),(1,1))
            self.assertNotIn(b"Example Hospital",out.read_bytes())
            self.assertNotIn(b"12 Main St",out.read_bytes())
            self.assertEqual(summary["confirmed_building_links"],0)
    def test_duplicate_ids(self):
        self.records.append(feature(1))
        with self.assertRaises(ValueError):m.acquire(self.index,self.fetch)
    def test_wrong_feature_code(self):
        self.records[0]["fcode"]=73002
        with self.assertRaises(ValueError):m.acquire(self.index,self.fetch)
    def test_incomplete_page(self):
        def fetch(path,p):
            doc=self.fetch(path,p)
            if "features" in doc:doc["features"].pop()
            return doc
        with self.assertRaises(ValueError):m.acquire(self.index,fetch)
    def test_membership_drift(self):
        visits=0
        def fetch(path,p):
            nonlocal visits
            d=self.fetch(path,p)
            if p.get("returnIdsOnly")=="true":
                visits+=1
                if visits==2:d["objectIds"][-1]=99
            return d
        with self.assertRaises(ValueError):m.acquire(self.index,fetch)
    def test_schema_drift(self):
        d=meta();d["fields"][0]["type"]="esriFieldTypeString"
        with self.assertRaises(ValueError):m.schema(d)
