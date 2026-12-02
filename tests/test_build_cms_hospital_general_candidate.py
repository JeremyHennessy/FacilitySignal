import copy,json,unittest
from scripts import build_cms_hospital_general_candidate as c
from scripts import archive_cms_hospital_general as h

class HospitalGeneralCandidateTests(unittest.TestCase):
    def test_proof_and_manifest_fields(self):
        p=c.proof();_,f=h.pins();m=c.metadata(f)
        self.assertEqual(p["source_rows"],5435)
        self.assertEqual(len(m["fields"]),37)
        self.assertNotIn("Telephone Number",[v["field"] for v in m["fields"]])
        self.assertEqual(m["fields"][11]["field"],"Hospital overall rating")
    def test_exact_source_reconstruction_and_withholding(self):
        v=[str(i) for i in range(38)];v[7]=None;v[12]="Not Available"
        rows=[(1,"010001","AL",v,True)]
        g=c.project(rows)
        self.assertEqual(len(g["AL"][0][3]),37)
        self.assertEqual(c.reconstruct(g),rows)
        bad=copy.deepcopy(g);bad["AL"][0][2]="AK"
        with self.assertRaises(ValueError):c.reconstruct(bad)
        bad=copy.deepcopy(g);bad["AL"][0][3].insert(7,"555-0100")
        with self.assertRaises(ValueError):c.reconstruct(bad)
        bad=copy.deepcopy(rows);bad[0][3][7]="555-0100"
        with self.assertRaises(ValueError):c.project(bad)
