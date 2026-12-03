import json
import tempfile
import unittest
from pathlib import Path
from scripts import build_cms_update_cell_candidate as c
from scripts import archive_cms_hospital_reference_hcahps as h

class UpdateCellTests(unittest.TestCase):
    def test_pins(self):
        p,g=c.proof()
        self.assertEqual(p["rows"],1305)
        self.assertEqual(g["whole_guard_counts"],{"pass":1215,"fail":90})
        self.assertEqual(len(c.fields(p)),3)
        self.assertEqual(c.metadata(p)["withheld_fields"],["Data Last Updated Details"])
    def test_cells_withheld_independently(self):
        v=["https://data.cms.gov/provider-data/topics/hospitals","Hospital: data.csv","12-Nov-26","PRIVATE NARRATIVE"]
        row=h.project_row(c.DATASET,1,v,set())
        self.assertEqual(c.project_row(row),[1,v[0],None,v[2]])
        v[0]="https://other.invalid/private";v[1]="Hospital.csv"
        self.assertEqual(c.project_row(h.project_row(c.DATASET,1,v,set())),[1,None,v[1],v[2]])
        v[0]=""
        self.assertEqual(c.project_row(h.project_row(c.DATASET,1,v,set())),[1,"",v[1],v[2]])
    def test_exact_dispositions_and_digest(self):
        p,g=c.proof();p=dict(p,rows=3)
        g=dict(g,field_guard_counts={"location":{"pass":2,"fail":1},"filename":{"pass":2,"fail":1},"date":{"pass":3,"fail":0}},whole_guard_counts={"pass":1,"fail":2})
        rows=[[1,"",None,"12-Nov-26"],[2,None,"Hospital.csv","12-Nov-26"],[3,"","Hospital.csv","12-Nov-26"]]
        result=c.summarize(rows,p,g)
        self.assertEqual(result["published_blank_counts"]["location"],2)
        self.assertEqual(result["withheld_narrative_rows"],3)
        with self.assertRaises(ValueError):c.summarize([[1,"","Hospital: update.csv","12-Nov-26"],*rows[1:]],p,g)
        with self.assertRaises(ValueError):c.summarize([rows[0],rows[0],rows[2]],p,g)
        with self.assertRaises(ValueError):c.summarize([[1,"","","12-Nov-26"],*rows[1:]],p,g)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);sd=root/"shards";sd.mkdir()
            path=sd/(c.SHARD+".json")
            path.write_bytes(c.a.encode({"format_version":1,"dataset":c.DATASET,"group":"all","source_sha256":p["source"],"rows":rows}))
            m={"format_version":1,"scope":c.SCOPE,"sources":{c.DATASET:c.metadata(p)},"summary":{c.DATASET:result},
               "shards":{c.SHARD:{"bytes":path.stat().st_size,"sha256":c.sha(path),"rows":3,"dataset":c.DATASET,"group":"all"}}}
            (root/"manifest.json").write_bytes(c.a.encode(m))
            self.assertEqual(c.verify_pack(root,p,g)["public_projection_sha256"],result["public_projection_sha256"])
            path.write_bytes(path.read_bytes()+b" ")
            with self.assertRaises(ValueError):c.verify_pack(root,p,g)
