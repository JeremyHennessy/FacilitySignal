import csv, io, sqlite3, tempfile, unittest
from pathlib import Path
from contextlib import closing
from scripts import archive_echo_air_emissions_institutional as e

RID="123456789012"
OTHER="234567890123"
def make_row(rid=RID,year="2023",program="EIS",value="2.5",unit="LB",pollutant="Carbon Monoxide"):
    return [year,rid,program,"DO_NOT_RETAIN_PROGRAM_ID",pollutant,value,unit,"CAP",""]
def make_reader(rows, fields=e.FIELDS):
    s=io.StringIO(newline="")
    w=csv.writer(s);w.writerow(fields);w.writerows(rows);s.seek(0)
    return csv.reader(s,strict=True)

class ProjectionFixture(unittest.TestCase):
    def test_native_grain_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"projection.sqlite3"
            rows=[make_row(),make_row(),make_row(value="0"),make_row(value="-0.5"),
                  make_row(value="",year="",unit=""),make_row(program="E-GGRT",unit="MTCO2e/year"),
                  make_row(unit="unknown"),make_row(rid=OTHER),make_row(rid=""),
                  make_row(program="UNKNOWN"),make_row(value="text"),
                  make_row(pollutant="email@example.invalid")]
            with closing(sqlite3.connect(p)) as db:
                e.create_schema(db);s=e.scan(make_reader(rows),{RID},db)
                self.assertEqual(s["stored_rows"],7)
                self.assertEqual(s["source_rows_screened"],12)
                self.assertEqual(s["distinct_matched_registry_keys"],1)
                self.assertEqual(s["numeric_states"],{"positive":4,"zero":1,"negative":1,"missing":1})
                self.assertEqual(s["unit_states"],{"documented":5,"missing":1,"unqualified":1})
                self.assertEqual(s["dispositions"]["matched_unqualified_or_unsafe_scalar"],2)
                self.assertEqual([r[0] for r in db.execute(e.SELECT)],[1,2,3,4,5,6,7])
                self.assertNotIn("DO_NOT_RETAIN_PROGRAM_ID",repr(db.execute(e.SELECT).fetchall()))
                self.assertNotIn(RID,repr(s))
            self.assertEqual(e.recover(p,s,{RID}),7)
            with closing(sqlite3.connect(p)) as db:
                db.execute("UPDATE emissions SET annual_emission='99' WHERE source_ordinal=1");db.commit()
            with self.assertRaisesRegex(ValueError,"reconciliation"):
                e.recover(p,s,{RID})
    def test_header_and_width_drift(self):
        for reader in (make_reader([make_row()],fields=e.FIELDS[::-1]),
                       make_reader([make_row()[:-1]])):
            with closing(sqlite3.connect(":memory:")) as db:
                e.create_schema(db)
                with self.assertRaises(ValueError):e.scan(reader,{RID},db)
    def test_no_matches(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"projection.sqlite3"
            with closing(sqlite3.connect(p)) as db:
                e.create_schema(db);s=e.scan(make_reader([make_row(rid=OTHER)]),{RID},db)
            self.assertEqual(e.recover(p,s,{RID}),0)
    def test_domains_and_no_conversion(self):
        self.assertEqual(e.numeric_state("1.23E-6"),"positive")
        self.assertEqual(e.numeric_state("NaN"),"unqualified")
        self.assertEqual(e.numeric_state("Infinity"),"unqualified")
        self.assertEqual(e.year_state("2023"),"qualified_calendar_year")
        self.assertEqual(e.year_state("2023.0"),"unqualified")
        self.assertEqual(e.unit_state("EIS","TON"),"unqualified")
        self.assertEqual(e.unit_state("E-GGRT","LB"),"unqualified")
    def test_archive_scope(self):
        key=e.KEY;digest="0"*64
        path=e.storage.prefix_for(key,digest)
        self.assertEqual(e.storage.safe(path+"/files/projection.sqlite3"),path+"/files/projection.sqlite3")
        with self.assertRaises(Exception):e.storage.safe(path+"/files/publisher.zip")
if __name__=="__main__":unittest.main()
