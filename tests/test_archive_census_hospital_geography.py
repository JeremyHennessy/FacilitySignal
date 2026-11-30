import tempfile
import unittest
from pathlib import Path
from scripts import archive_census_hospital_geography as x, azure_source_archive as s
from scripts import qualify_census_hospital_geography as p
from test_census_hospital_geography import row,csv_bytes

class CensusFullTests(unittest.TestCase):
    def test_real_cohort_reconciles(self):
        source,h=p.load_pack();picks,counts=x.cohort(source)
        self.assertEqual(len(picks),5202)
        self.assertEqual(counts,{"eligible":5202,"outside_50_states_dc":65,"protected_or_restricted_category":7,"incomplete_or_nonstreet":161})
    def test_projection_parity_and_recovery(self):
        picks={"1":row(),"2":row(ccn="010002")}
        raw=csv_bytes([["1","input","Match","Exact","100 MAIN ST, CITY, AL, 35000","-85,32","1","R","01","001","123456","1234"],["2","input","No_Match"]])
        records,control=x.projection(raw,picks)
        self.assertEqual(records[0],[1,"AL","010001","Match","Exact","01001","01001123456"])
        self.assertEqual(records[1],[2,"AL","010002","No_Match",None,None,None])
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"projection.sqlite3";summary=x.project(records,picks,path)
            self.assertEqual(x.verify_projection(path,picks,summary),2)
            self.assertEqual(summary["range_geography_candidates"],1)
            self.assertNotIn(b"MAIN ST",path.read_bytes())
            self.assertEqual(summary["qualified_building_links"],0)
    def test_invalid_geography_and_archive_scope(self):
        picks={"1":row()}
        with self.assertRaisesRegex(ValueError,"geography scope"):
            x.summarize([[1,"AL","010001","Match","Non_Exact","01001","01001123456"]],picks)
        base=s.prefix_for(x.KEY,"a"*64)
        self.assertEqual(s.safe(base+"/files/projection.sqlite3"),base+"/files/projection.sqlite3")
        with self.assertRaises(ValueError):s.safe(base+"/files/response.csv")
