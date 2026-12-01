import json
import tempfile
import unittest
from pathlib import Path
from scripts.qualify_epa_ust_finder import ITEM, LAYERS, count, run, service_contract

class USTFinderTests(unittest.TestCase):
    def test_counts_fail_closed(self):
        for bad in ({"count": True}, {"count": -1}, {"count": 4, "features": []}, {"count": 1, "exceededTransferLimit": True}):
            with self.assertRaises(ValueError):
                count(bad)
        self.assertEqual(count({"count": 0}), 0)

    def test_complete_and_drift(self):
        calls = []
        def getter(path, params):
            calls.append((path, params))
            if not path:
                return {"serviceItemId": ITEM, "layers": [{"id": i, "name": LAYERS[i]} for i in range(4)], "tables": [{"id": 4, "name": "USTs"}]}
            ident = int(path.split("/")[1])
            if path.endswith("/query"):
                return {"count": 3 if "HOSPITAL" in params["where"] else 20}
            names = ["Facility_ID", "Name", "State", "Open_USTs", "Closed_USTs", "TOS_USTs"] if ident == 0 else []
            return {"id": ident, "name": LAYERS[ident], "objectIdField": "OBJECTID",
                    "fields": [{"name": "OBJECTID", "type": "esriFieldTypeOID"}] + [{"name": name, "type": "esriFieldTypeString"} for name in names]}
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "result.json"
            self.assertTrue(run(out, getter, lambda _: None))
            j = json.loads(out.read_text())
            self.assertEqual(len(j["layers"]), 5)
            self.assertEqual(j["layers"][0]["hospital_name_pattern_count"], 3)
            self.assertEqual(j["retained_feature_rows"], 0)
            self.assertTrue(all("outFields" not in params for _, params in calls))
            def drift(path, params):
                obj = getter(path, params)
                if path == "/0/query" and params["where"] == "1=1":
                    obj["count"] = len(calls)
                return obj
            self.assertFalse(run(out, drift, lambda _: None))
            self.assertEqual(json.loads(out.read_text())["failure"], "ValueError:layer_drift")

    def test_wrong_service(self):
        with self.assertRaises(ValueError):
            service_contract({"serviceItemId": "wrong"})
