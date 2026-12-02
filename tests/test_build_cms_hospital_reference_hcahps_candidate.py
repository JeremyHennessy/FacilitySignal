import json
import unittest
from scripts import build_cms_hospital_reference_hcahps_candidate as c
from scripts import archive_cms_hospital_reference_hcahps as h

class TestHcahpsCandidate(unittest.TestCase):
    def test_receipt_pins(self):
        pins=c.proof()
        self.assertEqual(sum(p["rows"] for p in pins.values()),517207)
        self.assertEqual(len(c.public_fields("hospital")),21)
    def test_lossless_hospital_projection(self):
        keys={("010001","AL")}
        values=["010001","Hospital A","1 Street","City","AL","00123","County","555-1234","H_TEST","Question","Answer","Not Available","1","100","","Not Applicable","15","","25","","01/01/2025","12/31/2025"]
        row=h.project_row("hospital",1,values,keys)
        s=c.project("hospital",[row],keys)["AL"]
        d=s.data("hospital","AL","a"*64)
        self.assertNotIn("555-1234",d["dictionary"])
        self.assertEqual(list(c.reverse("hospital",d,keys)),[row])
        d["rows"][0][-1]=len(d["dictionary"])
        with self.assertRaises(ValueError):list(c.reverse("hospital",d,keys))
    def test_reference_grains(self):
        for k,vals in (("footnote",["1","Exact definition"]),("dates",["ID","Measure","2025Q1","01/01/2025","2025Q4","12/31/2025"]),("national",["ID","Question","Answer","Not Available","2","01/01/2025","12/31/2025"])):
            row=h.project_row(k,1,vals,set())
            d=c.project(k,[row],set())["all"].data(k,"all","a"*64)
            self.assertEqual(list(c.reverse(k,d,set())),[row])
    def test_duplicate_dictionary_rejected(self):
        s=c.Shard();s.add(1,["1","Text"])
        d=s.data("footnote","all","a"*64);d["dictionary"].append("Text")
        with self.assertRaises(ValueError):list(c.reverse("footnote",d,set()))

    def test_compact_shard_roundtrip_and_bound(self):
        from azure_national_archive import encode
        shard=c.Shard()
        for ordinal in range(1,50001):
            shard.add(ordinal,["0"]*21)
        data=shard.data("hospital","AL","a"*64)
        raw=c.encode_shard(data)
        self.assertEqual(json.loads(raw),data)
        self.assertLess(len(raw),c.MAX_SHARD)
        self.assertGreater(len(encode(data)),c.MAX_SHARD)
