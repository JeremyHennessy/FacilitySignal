import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from openpyxl import Workbook
from scripts.qualify_uds_workbooks import inspect, run


class UdsWorkbookStructureTests(unittest.TestCase):
    def test_counts_without_values_or_titles(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "example.xlsx"
            book = Workbook()
            sheet = book.active
            sheet.title = "NEVER EMIT TITLE"
            sheet.append(["header", "other"])
            sheet.append(["NEVER EMIT VALUE", 0])
            book.create_sheet("empty")
            book.save(path)
            book.close()
            result = inspect(path)
            self.assertEqual(result[0]["nonempty_rows_including_headers"], 2)
            self.assertEqual(result[0]["maximum_iterated_width"], 2)
            self.assertEqual(result[1]["nonempty_rows_including_headers"], 0)
            self.assertNotIn("NEVER EMIT", str(result))

    def test_invalid_zip_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "bad.xlsx"
            path.write_bytes(b"<html>not workbook</html>")
            with self.assertRaises(Exception):
                inspect(path)

    def test_partial_failure_preserves_scope_and_other_cohort(self):
        def fake_download(url, path):
            if "H80" in url:
                raise OSError("NEVER EMIT ERROR")
            return {"bytes": 1, "sha256": "a" * 64}
        with patch("scripts.qualify_uds_workbooks.download", side_effect=fake_download), patch(
            "scripts.qualify_uds_workbooks.inspect", return_value=[{"worksheet_ordinal": 1}]
        ):
            result = run()
        self.assertEqual(result["cohorts"]["awardee"]["status"], "not_retrieved")
        self.assertEqual(result["cohorts"]["look_alike"]["status"], "structural_screen_pass")
        self.assertFalse(result["full_source_qualified"])
        self.assertFalse(result["public_app_promotion"])
        self.assertEqual(result["retained_institutional_rows"], 0)
        self.assertNotIn("NEVER EMIT", str(result))
