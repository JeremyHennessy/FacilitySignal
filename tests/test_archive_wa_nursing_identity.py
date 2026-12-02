import pathlib
import sqlite3
import tempfile
import unittest
from contextlib import closing
from scripts import archive_wa_nursing_identity as a

class ArchiveTests(unittest.TestCase):
    def fixture(self,path):
        rows=[(1,"NF",11,"123456","six_digit_literal",None,"single_directory_candidate"),
              (2,"IM",12,None,"other_format_omitted",None,"other_provider_type")]
        return rows,a.q.write_and_read(rows,path)
    def test_restore_exact(self):
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/"projection.sqlite3"; rows,summary=self.fixture(path)
            self.assertEqual(a.read(path,summary),rows)
            with self.assertRaises(ValueError): a.read(path)
    def test_row_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/"projection.sqlite3"; _,summary=self.fixture(path)
            with closing(sqlite3.connect(path)) as db:
                db.execute("UPDATE observations SET license_literal=13 WHERE source_oid=1");db.commit()
            with self.assertRaises(ValueError): a.read(path,summary)
    def test_table_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/"projection.sqlite3"; _,summary=self.fixture(path)
            with closing(sqlite3.connect(path)) as db:
                db.execute("CREATE TABLE unexpected(n INTEGER)");db.commit()
            with self.assertRaises(ValueError): a.read(path,summary)
    def test_storage_scope(self):
        p=a.storage.prefix_for(a.KEY,a.DIGEST)
        self.assertTrue(p.endswith("/wa-dshs-nursing-institutional-identity/v1/"+a.DIGEST))
        with self.assertRaises(ValueError):a.storage.safe(p+"/files/raw.json")
        self.assertEqual(a.SUMMARY["counts"]["rows"],198)
        self.assertEqual(a.SUMMARY["projected_rows_sha256"],a.ROW_DIGEST)

if __name__=="__main__":
    unittest.main()
