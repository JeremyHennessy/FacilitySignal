import tempfile
import unittest
from pathlib import Path
import zipfile

from scripts import qualify_cms_hospital_sept2026_archive as m


class HistoricalArchiveTests(unittest.TestCase):
    def test_exact_single_url(self):
        path = "/provider-data/fixture.zip"
        self.assertEqual(m.resolve_candidates([path]), "https://data.cms.gov" + path)
        for urls in ([], [path, "/other.zip"], ["https://elsewhere.example/a.zip"], [path + "?token=1"]):
            with self.assertRaises(ValueError):
                m.resolve_candidates(urls)

    def test_inventory_and_rows(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "archive.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("manifest.csv", "File,Version\nA,1\n")
                z.writestr("Hospital fixture.csv", "ID,Measure,Value\nPrivate Fixture,Measure A,1\nHidden,Measure B,\n")
            receipt = m.inspect(path)
            self.assertEqual(receipt["csv_members"], 2)
            self.assertEqual(receipt["publisher_manifest_members"], ["manifest.csv"])
            member = next(x for x in receipt["members"] if x["path"] == "Hospital fixture.csv")
            self.assertEqual(member["csv_shape"]["rows_after_header"], 2)
            self.assertEqual(member["csv_shape"]["blank_cells_by_column"], {"3": 1})
            self.assertNotIn("Private Fixture", str(receipt))
            self.assertNotIn("Measure A", str(receipt))
            self.assertFalse(receipt["public_promotion"])

    def test_reject_traversal_and_missing_manifest(self):
        for bad in ("../outside.csv", "/absolute.csv", "only.csv"):
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "bad.zip"
                with zipfile.ZipFile(p, "w") as z:
                    z.writestr(bad, "a,b\n1,2\n")
                with self.assertRaises(ValueError):
                    m.inspect(p)

    def test_csv_missingness_and_shape(self):
        result = m.csv_shape(b"A,B\nX,\nY,Z,W\n")
        self.assertEqual(result["row_widths"], {"2": 1, "3": 1})
        self.assertEqual(result["rectangular_rows"], 1)
        self.assertEqual(result["blank_cells_by_column"], {"2": 1})


if __name__ == "__main__":
    unittest.main()
