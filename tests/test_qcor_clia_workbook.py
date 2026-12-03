import json
import tempfile
import unittest
from pathlib import Path

import openpyxl

from scripts import qualify_qcor_clia_workbook as q


class CLIAWorkbookContractTests(unittest.TestCase):
    def test_official_link_only(self):
        html = b'<a href="/downloadCLIA2567">Download full CLIA 2567 dataset (Excel/XLSX)</a>'
        self.assertEqual(q.resolve_download(html), q.WORKBOOK)
        for value in (
            html.replace(b"/downloadCLIA2567", b"https://other.example/downloadCLIA2567"),
            html.replace(b"/downloadCLIA2567", b"/downloadESRD2567"),
            html + html.replace(b"/downloadCLIA2567", b"/downloadOther2567"),
            html.replace(b"CLIA 2567 dataset", b"ESRD 2567 dataset"),
        ):
            with self.assertRaises(ValueError):
                q.resolve_download(value)

    def fixture(self, path, identifier_header, rows):
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append([identifier_header, "Facility Name", "Survey Event ID", "Survey Date",
                      "Deficiency Tag", "Deficiency Tag Type", "Statement of Deficiency Text"])
        for row in rows:
            sheet.append(row)
        book.save(path)
        book.close()

    def test_reconcile_only_aggregate_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.xlsx"
            self.fixture(path, "CLIA ID", [
                ["01D0001001", "Synthetic Site", "ABC123", "2025-01-01", "D0000", "Memo", "PRIVATE EXAMPLE"],
                ["01D0001001", "Synthetic Site", "ABC123", "2025-01-01", "D5411", "Standard", "PRIVATE EXAMPLE"],
                ["01D0001002", "Synthetic Site", "ABC124", "2025-01-02", None, None, None],
                ["010001", "Synthetic Site", "ABC124", "2025-01-02", "D5411", "Standard", None],
            ])
            a = q.inspect(path)
            self.assertEqual(a["identifier_namespace"], "CLIA")
            self.assertEqual((a["input_rows"], a["qualified_in_memory_rows"], a["rejected_rows"]), (4, 3, 1))
            self.assertEqual(a["row_kinds"], {"memo": 1, "nonmemo_tag": 1, "no_tag_reported": 1})
            self.assertEqual(a["source_scoped_event_keys"], 2)
            self.assertEqual(a["event_keys_with_nonmemo_tags"], 1)
            self.assertEqual(a["field_presence_nonblank"][-1], 2)
            self.assertEqual(a["status"], "OPEN")
            self.assertEqual(a["retained_row_level_records"], 0)
            for value in ("Synthetic Site", "PRIVATE EXAMPLE", "01D0001001", "ABC123", "D5411"):
                self.assertNotIn(value, json.dumps(a))

    def test_ccn_header_does_not_authorize_clia_identifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.xlsx"
            self.fixture(path, "CCN", [["01D0001001", "Synthetic", "ABC123", "2025-01-01",
                                         "D5411", "Standard", None]])
            result = q.inspect(path)
            self.assertFalse(result["mapping_complete"])
            self.assertEqual(result["qualified_in_memory_rows"], 0)
            self.assertEqual(result["reject_reasons"], {"explicit_clia_identifier_header_unresolved": 1})

    def test_ambiguous_identifier_header_rejected(self):
        with self.assertRaises(ValueError):
            q.header_mapping(["CLIA ID", "CLIA Number", "Survey Event ID"])

    def test_exact_valid_laboratory_identifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.xlsx"
            self.fixture(path, "CLIA Number", [["01D0001001", "Synthetic", "ABC123", "2025-01-01",
                                                 "D5411", "Standard", None]])
            a = q.inspect(path)
            self.assertEqual(a["status"], "STRUCTURED_CONTRACT_QUALIFIED")
            self.assertEqual(a["distinct_clia_identifiers"], 1)
            self.assertEqual(a["confirmed_facility_associations"], 0)
