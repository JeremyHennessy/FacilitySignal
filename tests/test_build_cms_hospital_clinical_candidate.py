import json
import unittest
from scripts import build_cms_hospital_clinical_candidate as c
from scripts import archive_cms_hospital_reference_hcahps as h

class ClinicalCandidateTests(unittest.TestCase):
    def test_exact_pins(self):
        p=c.proof()
        self.assertEqual(len(p),15)
        self.assertEqual(sum(x["rows"] for x in p.values()),511180)
        self.assertEqual(sum(h.provider_grain(k) for k in p),5)
    def test_all_grains_roundtrip(self):
        keys={("010001","AL")}
        for which,p in c.proof().items():
            fields=h.scope(which)[2]
            v=[""]*len(fields)
            if h.provider_grain(which):
                v[:8]=["010001","Institution","Address","City","AL","00123","County","555-1234"]
            v[fields.index("Measure ID")]="TEST"
            v[fields.index("Start Date")]="01/01/2025"
            v[fields.index("End Date")]="12/31/2025"
            row=h.project_row(which,1,v,keys)
            groups=c.project(which,[row],keys)
            group="AL" if h.provider_grain(which) else "all"
            data=groups[group].data(which,group,p["source"])
            self.assertNotIn("555-1234",data["dictionary"])
            self.assertEqual(list(c.reverse(which,json.loads(c.encode_shard(data)),keys)),[row])
    def test_unmatched_provider_not_promoted(self):
        which="complications-hospital";fields=h.scope(which)[2]
        v=[""]*len(fields);v[:8]=["010001","Institution","Address","City","AL","00123","County","555-1234"]
        row=h.project_row(which,1,v,set())
        with self.assertRaises(ValueError):c.project(which,[row],set())
