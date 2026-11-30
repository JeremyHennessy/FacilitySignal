import unittest
from scripts import qualify_ihs_public_layer as m

def meta():
    return {"id":70,"name":"IHS Health Facilities DEC_2024","fields":[{"name":"OBJECTID","type":"esriFieldTypeOID"},{"name":"TYPE","type":"esriFieldTypeString"}]}

class IHSScreenTests(unittest.TestCase):
    def test_only_count_requested(self):
        calls=[]
        def fetch(p,q):
            calls.append((p,q))
            return ({"count":17} if p else meta()), {"bytes":1,"sha256":"a"*64}
        r=m.qualify(fetch)
        self.assertEqual(r["publisher_feature_count"],17)
        self.assertEqual(r["retained_source_rows"],0)
        self.assertEqual(calls[1][1],{"f":"json","where":"1=1","returnCountOnly":"true","returnGeometry":"false"})
        self.assertNotIn("OBJECTID",str(r))
    def test_invalid_count(self):
        for c in ({"count":False},{"count":0},{"count":4,"features":[]},{"error":{}}):
            with self.assertRaises(ValueError): m.count(c)
    def test_schema_drift(self):
        a=meta(); b=meta(); b["fields"][1]["name"]="OTHER"
        it=iter([(a,{}),({"count":3},{}),(b,{})])
        with self.assertRaises(ValueError): m.qualify(lambda *_:next(it))
    def test_duplicate_fields(self):
        a=meta(); a["fields"].append(a["fields"][1])
        with self.assertRaises(ValueError): m.schema(a)

    def test_pinned_actual_receipt(self):
        import json
        from pathlib import Path
        p=Path(__file__).resolve().parents[1]/"research/ihs_public_layer_count_20261130.json"
        if not p.exists():
            self.skipTest("actual receipt not yet available")
        r=json.loads(p.read_text())["result"]
        self.assertEqual(r["status"],"PASS")
        self.assertEqual(r["source"],m.SOURCE)
        self.assertEqual(r["publisher_feature_count"],1107)
        self.assertEqual(r["schema"]["field_count"],52)
        self.assertEqual(sum(r["schema"]["type_counts"].values()),52)
        self.assertEqual(r["metadata_before"],r["metadata_after"])
        self.assertEqual(r["retained_source_rows"],0)
        self.assertEqual(r["canonical_links"],0)
        self.assertIs(r["geometry_requested"],False)
        self.assertIs(r["public_promotion"],False)
