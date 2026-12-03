import tempfile
import unittest
from pathlib import Path
import sqlite3
from contextlib import closing
import openpyxl
from scripts import archive_qcor_clia as a
from scripts import qualify_qcor_clia_workbook as source


class CLIAProjectionTests(unittest.TestCase):
    def fixture(self, path):
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(a.proof()["header"])
        sheet.append(["01D0001001","PRIVATE NAME","PRIVATE ADDRESS","PRIVATE CITY","NY","12345",
                      "E1","2025-01-01","Standard","A0000","PRIVATE DESCRIPTION","Memo","PRIVATE NARRATIVE",None,None])
        sheet.append(["01D0001001","PRIVATE NAME","PRIVATE ADDRESS","PRIVATE CITY","NY","12345",
                      "E1","2025-01-01","Standard","A1234","PRIVATE DESCRIPTION","Standard","PRIVATE NARRATIVE",None,None])
        sheet.append(["01D0001001","PRIVATE NAME","PRIVATE ADDRESS","PRIVATE CITY","not a state","12345",
                      "E1","2025-01-01","Standard","A1234","PRIVATE DESCRIPTION","Standard","PRIVATE NARRATIVE",None,None])
        book.save(path)
        book.close()
        return source.inspect(path)

    def test_projection_roundtrip_minimization(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"source.xlsx"; q = self.fixture(p)
            rows = a.project(p,q)
            self.assertEqual(len(rows),3)
            self.assertEqual(rows[0],(2,"01D0001001","E1","2025-01-01","A0000","memo","NY","qualified_postal_code"))
            self.assertEqual(rows[2][-2:],(None,"unqualified_literal"))
            self.assertNotIn("PRIVATE",repr(rows))
            db = Path(t)/"projection.sqlite3"; a.write(rows,db)
            restored, summary = a.read(db,q)
            self.assertEqual(rows,restored)
            self.assertEqual(summary["event_keys_with_nonmemo_tags"],1)
            self.assertEqual(summary["row_kinds"],{"memo":1,"nonmemo_tag":2})
            self.assertEqual(summary["source_rows_removed_as_duplicates"],0)
            self.assertNotIn(b"PRIVATE",db.read_bytes())

    def test_fail_closed_parity(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"source.xlsx"; q = self.fixture(p)
            q["qualified_in_memory_rows"] += 1
            with self.assertRaises(ValueError): a.project(p,q)

    def test_reject_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"source.xlsx"; q = self.fixture(p); rows = a.project(p,q)
            bad = list(rows); bad[0] = (9,)+bad[0][1:]
            with self.assertRaises(ValueError): a.validate(bad,q)
            bad = list(rows); bad[0] = (bad[0][0],"010001")+bad[0][2:]
            with self.assertRaises(ValueError): a.validate(bad,q)
            bad = list(rows); bad[0] = bad[0][:-2]+("arbitrary","qualified_postal_code")
            with self.assertRaises(ValueError): a.validate(bad,q)
            db = Path(t)/"projection.sqlite3"; a.write(rows,db)
            with closing(sqlite3.connect(db)) as con:
                con.execute("CREATE TABLE unexpected (n INTEGER)"); con.commit()
            with self.assertRaises(ValueError): a.read(db,q)

    def test_qualified_source_pin_and_namespace(self):
        self.assertEqual(a.proof()["input_rows"],187643)
        self.assertEqual(a.safe_state(None),(None,"missing"))
        self.assertEqual(a.safe_state("NY"),("NY","qualified_postal_code"))
        self.assertEqual(a.safe_state("new york"),(None,"unqualified_literal"))
        prefix = a.storage.prefix_for(a.KEY,a.DIGEST)
        self.assertTrue(prefix.endswith("/cms-qcor-clia-2567/v1/"+a.DIGEST))
        with self.assertRaises(ValueError): a.storage.safe(prefix+"/files/source.xlsx")


if __name__ == "__main__":
    unittest.main()
