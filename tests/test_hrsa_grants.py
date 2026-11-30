import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from scripts.qualify_hrsa_grants import inspect_csv, inspect_dictionary

class GrantStructuralTests(unittest.TestCase):
    def test_profile_no_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"test.csv"
            p.write_text("Grant,Amount,Contact\n0001,0,PRIVATE\n0002,,\n", encoding="utf-8")
            r = inspect_csv(p)
            self.assertEqual(r["rows"], 2)
            self.assertEqual(r["fields"][1]["nonblank"], 1)
            self.assertNotIn("PRIVATE", str(r))
            self.assertNotIn("0001", str(r))
    def test_fail_width_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"test.csv"
            for data in ("A,B\nx\n", "A,a\nx,y\n", "A,B\n"):
                p.write_text(data, encoding="utf-8")
                with self.assertRaises(ValueError):
                    inspect_csv(p)
    def test_exact_trailing_empty_column_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"test.csv"
            header = ",".join("Field"+str(i) for i in range(29))
            row = ",".join("x" for _ in range(29))
            p.write_text(header+",\n"+row+",\n"+row+"\n", encoding="utf-8")
            r = inspect_csv(p)
            self.assertEqual(r["columns"], 30)
            self.assertEqual(r["named_columns"], 29)
            self.assertEqual(r["excluded_empty_trailing_ordinal"], 30)
            self.assertEqual(len(r["fields"]), 29)
            self.assertEqual(r["row_width_counts"], {"30": 1, "29": 1})
            for bad in (header+",\n"+row+",PRIVATE\n",
                        header+",\n"+",".join(row.split(",")[:-1])+"\n",
                        "A,,B\nx,,y\n", "A,B,\nx,y,\n"):
                p.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    inspect_csv(p)

    def test_dictionary_locations_not_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"test.xlsx"
            b = Workbook()
            b.active.append(["Grant", "a description"])
            b.active.append(["Grant", "another description"])
            b.active.append(["Amount", "PRIVATE"])
            b.save(p)
            b.close()
            r = inspect_dictionary(p, ["Grant", "Amount", "Missing"])
            self.assertEqual(r["matched_labels"], 2)
            self.assertEqual(r["ambiguous_labels"], 1)
            self.assertEqual(r["exact_label_candidates"]["Amount"], [[1,3,1]])
            self.assertNotIn("PRIVATE", str(r))
