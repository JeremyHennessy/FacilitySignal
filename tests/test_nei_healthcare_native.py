import sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from scripts import archive_nei_healthcare_native as m
class TestNEINative(unittest.TestCase):
    def setUp(self):
        self.header=m.pin()
    def row(self,**kw):
        v={"eis facility id":"00123","primary naics code":"622110","postal abbreviation":"MA","pollutant code":"PM25-PRI","total emissions":"0.125","emissions uom":"TON","reporting period":"Native2023","company name":"Example institutional operator","site name":"Example facility","address":"1 Main St"}
        v.update(kw);return [v.get(k,"") for k in self.header]
    def test_project_and_recover(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"projection.sqlite3"
            with closing(sqlite3.connect(out)) as db:
                m.make_schema(db)
                rows=[self.header,self.row(),self.row(**{"primary naics code":"623110","total emissions":"0","emissions uom":"LB"}),self.row(**{"primary naics code":"624110"}),self.row(**{"primary naics code":"621111","site name":"Confidential shelter"}),self.row(**{"primary naics code":"621111","pollutant code":"private@example.com"}),self.row(**{"primary naics code":"111110"})]
                s=m.scan(iter(rows),self.header,db,6,{"621":2,"622":1,"623":1,"624":1})
                self.assertEqual(s["stored_rows"],2);self.assertEqual(s["distinct_native_eis_literals"],1)
                self.assertEqual(s["dispositions"],{"retained":2,"social_assistance_excluded":1,"sensitive_location_text_excluded":1,"unqualified_selected_scalar":1,"outside_sector_62":1})
                self.assertEqual(s["numeric_states"],{"positive":1,"zero":1})
                self.assertEqual(s["period_states"],{"unqualified_literal":2})
                self.assertNotIn("address",[r[1] for r in db.execute("PRAGMA table_info(observations)")])
            self.assertEqual(m.recover(out,s),2)
    def test_period_unqualified_and_numeric(self):
        self.assertIsNone(m.numeric("NaN"));self.assertIsNone(m.numeric("-1"));self.assertEqual(m.numeric("0"),"zero")
        self.assertFalse(m.literal("bad@example.com",100))
        with closing(sqlite3.connect(":memory:")) as db:
            m.make_schema(db)
            s=m.scan(iter([self.header,self.row(**{"reporting period":"bad@example.com"})]),self.header,db,1,{"622":1})
            self.assertEqual(s["period_states"],{"unqualified_omitted":1})
            self.assertEqual(db.execute("SELECT native_period_literal FROM observations").fetchone()[0],"")
    def test_fail_closed(self):
        with closing(sqlite3.connect(":memory:")) as db:
            m.make_schema(db)
            with self.assertRaises(ValueError):m.scan(iter([self.header,self.row()]),self.header,db,1,{"623":1})
        with closing(sqlite3.connect(":memory:")) as db:
            m.make_schema(db)
            with self.assertRaises(ValueError):m.scan(iter([self.header[:-1],self.row()]),self.header,db,1,{"622":1})
if __name__=="__main__":unittest.main()
