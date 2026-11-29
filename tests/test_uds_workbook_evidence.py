import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "research"


class UdsWorkbookEvidenceTests(unittest.TestCase):
    def test_workbook_totals_and_private_boundary(self):
        a = json.loads((ROOT / "uds_workbook_structure_20261129.json").read_text())
        expected = {"awardee": (38, 211843, 211610, 29059572), "look_alike": (23, 24422, 24422, 3056182)}
        self.assertEqual(set(a["cohorts"]), set(expected))
        for k, (sheets, rows, nonempty, size) in expected.items():
            c = a["cohorts"][k]
            self.assertEqual(c["status"], "structural_screen_pass")
            self.assertEqual(c["bytes"], size)
            self.assertRegex(c["sha256"], r"^[0-9a-f]{64}$")
            w = c["worksheets"]
            self.assertEqual([x["worksheet_ordinal"] for x in w], list(range(1, sheets+1)))
            self.assertEqual(sum(x["iterated_rows"] for x in w), rows)
            self.assertEqual(sum(x["nonempty_rows_including_headers"] for x in w), nonempty)
            self.assertEqual(max(x["maximum_iterated_width"] for x in w), 739)
            self.assertTrue(all(0 <= x["nonempty_rows_including_headers"] <= x["iterated_rows"] for x in w))
        self.assertFalse(a["original_bytes_retained"])
        self.assertFalse(a["full_source_qualified"])
        self.assertFalse(a["public_app_promotion"])
        self.assertEqual(a["retained_institutional_rows"], 0)

    def test_source_ledger_does_not_inflate_institutional_coverage(self):
        l = json.loads((ROOT / "coverage_status.json").read_text())
        self.assertEqual(len(l["sources"]), 176)
        row = next(x for x in l["sources"] if x["id"] == "FS-010")
        self.assertEqual(row["status"], "partial_structural_qualification")
        self.assertEqual(row["retained_database_rows"], 0)
        self.assertNotIn("source_records", row)
        self.assertEqual(row["worksheet_count"], 61)
        self.assertEqual(row["nonempty_worksheet_rows_including_headers"], 236032)
        self.assertEqual(row["reuse_review"], "pending")
        for summary in row["national_summary_evidence"]:
            data = json.loads((ROOT.parent / summary["path"]).read_text())
            self.assertEqual(len(data["records"]), summary["records"])
            self.assertFalse(data["full_source_qualified"])
