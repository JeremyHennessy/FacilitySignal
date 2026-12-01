import io
import unittest
from unittest.mock import patch
import openpyxl
from scripts import qualify_samhsa_directories as x

def workbook(rows):
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "DO NOT EMIT SHEET NAME"
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    book.close()
    return buffer.getvalue()

class SAMHSADirectoryTests(unittest.TestCase):
    def test_aggregate_only_and_heading_scope(self):
        raw = workbook([["Facility Name", "State", "Address", "unreviewed value"],
                        ["DO NOT EMIT FACILITY", "AL", "DO NOT EMIT ADDRESS", "12345"],
                        ["Code", "Description", "unreviewed legend value"]])
        report = x.screen(raw)
        self.assertEqual(report["iterated_worksheet_rows"], 3)
        self.assertEqual(report["retained_database_rows"], 0)
        self.assertEqual(report["worksheets"][0]["heading_candidates"][0]["recognized_heading_cells"],
                         [{"column":1,"heading":"facility name"},{"column":2,"heading":"state"},{"column":3,"heading":"address"}])
        self.assertNotIn("DO NOT EMIT", str(report))
        self.assertNotIn("unreviewed", str(report))
    def test_bounds(self):
        with patch.object(x, "MAX_ROWS", 1):
            with self.assertRaisesRegex(ValueError, "dimensions"):
                x.screen(workbook([["State"], ["AL"]]))
    def test_transport_drift(self):
        head = {"etag":'"a"', "last_modified":"fixed", "content_length":10}
        x.stable(head, {**head,"content_length":None}, head, 10)
        with self.assertRaisesRegex(ValueError, "changed"):
            x.stable(head, {**head,"etag":'"b"'}, head, 10)
        with self.assertRaisesRegex(ValueError, "length"):
            x.stable(head, head, head, 9)
    def test_no_unreviewed_destination(self):
        with self.assertRaisesRegex(ValueError, "scope"):
            x.response("https://example.org/unknown", "GET")
