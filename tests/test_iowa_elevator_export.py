import io
import unittest
import zipfile
from scripts.qualify_iowa_elevator_permits import unwrap_export

def zipped(entries):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",compression=zipfile.ZIP_DEFLATED) as z:
        for name,data in entries:
            z.writestr(name,data)
    return b.getvalue()

class IowaExportTest(unittest.TestCase):
    def test_plain_csv(self):
        self.assertEqual(unwrap_export(b"folder_rsn,permit\n"),(b"folder_rsn,permit\n",False))
    def test_zip(self):
        self.assertEqual(unwrap_export(zipped([("rows.csv",b"a,b\n1,2\n")])),(b"a,b\n1,2\n",True))
    def test_multiple_csv(self):
        with self.assertRaises(ValueError):
            unwrap_export(zipped([("rows.csv",b"a"),("other.csv",b"b")]))
    def test_path(self):
        with self.assertRaises(ValueError):
            unwrap_export(zipped([("../rows.csv",b"a")]))
    def test_unexpected_member(self):
        with self.assertRaises(ValueError):
            unwrap_export(zipped([("rows.csv",b"a"),("run.exe",b"b")]))
