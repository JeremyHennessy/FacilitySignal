import tempfile
import unittest
import urllib.error
import json
from pathlib import Path
from scripts.qualify_frs_sems import ITEM,LAYER,count,run

class SemsContractTests(unittest.TestCase):
    def test_invalid_count(self):
        for obj in ({"count":True},{"count":-1},{"count":3,"features":[]},{"count":1,"exceededTransferLimit":True}):
            with self.assertRaises(ValueError):
                count(obj)
    def test_stable_count_and_drift(self):
        for drift in (False,True):
            queries=[]
            def getter(path, params):
                if path=="":
                    return {"serviceItemId":ITEM,"tables":[],"layers":[{"id":0,"name":LAYER,"geometryType":"esriGeometryPoint"}]}
                if path=="/0":
                    return {"id":0,"name":LAYER,"geometryType":"esriGeometryPoint","objectIdField":"OBJECTID","fields":[{"name":"OBJECTID","type":"esriFieldTypeOID"}]}
                self.assertEqual(path,"/0/query")
                self.assertEqual(params["returnCountOnly"],"true")
                self.assertEqual(params["returnGeometry"],"false")
                queries.append(path)
                return {"count":4+int(drift and len(queries)==2)}
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/"receipt.json"
                self.assertEqual(run(path,getter),not drift)
                j=json.loads(path.read_text())
                self.assertEqual(j["retained_feature_rows"],0)
                self.assertEqual(j["public_promotion"],False)
                self.assertEqual(len(queries),2)
                if drift:
                    self.assertNotIn("feature_count",j)
    def test_denial_not_retried(self):
        calls=[]
        def denied(path,params):
            calls.append(path)
            raise urllib.error.HTTPError("https://example.invalid",403,"denied",{},None)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"receipt.json"
            self.assertFalse(run(path,denied))
            self.assertEqual(json.loads(path.read_text())["failure"],"HTTP_403")
        self.assertEqual(len(calls),1)
