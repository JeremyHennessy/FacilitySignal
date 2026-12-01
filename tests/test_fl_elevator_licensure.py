import csv,io,tempfile,unittest
from pathlib import Path
from scripts import archive_fl_elevator_licensure as f
from scripts import archive_epa_frs_institutional as frs

def source(width=45,**updates):
    v=dict.fromkeys(f.FIELDS,"")
    v.update(board="210",occupation="2101",rank="ELEV",business="Test Hospital",location_address="100 Main Street",location_city="Tampa",location_state="FL",location_zip="33601",license="12345",class_code="01",status_code="20",expiry="12/31/2027",last_passed="01/01/2026",licensee="discard this",capacity="discard this")
    v.update(updates)
    out=io.StringIO();csv.writer(out).writerow([v[k] for k in f.FIELDS[:width]]);return io.StringIO(out.getvalue())

class FloridaLicensure(unittest.TestCase):
    def setUp(self):
        self.index={frs.identity("Test Hospital","100 Main Street","Tampa","FL","33601"):[("hospital","FL","100001")]}
    def test_source_schema_and_private_restore(self):
        self.assertEqual(len(f.FIELDS),46)
        for width in (45,46):
            rows,pairs,screen=f.scan(source(width),self.index)
            self.assertEqual(len(rows),1);self.assertEqual(len(pairs),1)
            self.assertNotIn("discard this",repr(rows))
            self.assertEqual(screen["observed_columns"],width)
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/"projection.sqlite3";summary=f.project(rows,pairs,path,screen)
                self.assertEqual(f.recover(path,summary),1)
                self.assertEqual(summary["confirmed_current_compliance"],0)
                self.assertFalse(summary["public_promotion"])
    def test_fail_closed(self):
        for s in (source(44),source(45,rank="CEI"),source(46,insurance_expiry="12/31/2026"),source(45,business="Other Facility")):
            with self.assertRaises(ValueError):f.scan(s,self.index)
    def test_unknown_codes_preserved_as_unreviewed(self):
        r,p,s=f.scan(source(class_code="99",status_code="99"),self.index)
        self.assertEqual(s["source_class_code_buckets"],{"unreviewed_code":1})
        self.assertEqual(r[0][2:4],("99","99"))
