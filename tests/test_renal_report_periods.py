import csv
import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.qualify_renal_report_periods import BEGIN, END, period_state, run


def csv_bytes(rows):
    out = io.StringIO(newline="")
    csv.writer(out).writerows(rows)
    return out.getvalue().encode("latin-1")


def header(key, begin, end):
    row = [""] * 18
    row[0], row[5], row[6] = key, begin, end
    return row


class RenalReportPeriodTests(unittest.TestCase):
    def test_corroboration_and_distinct_failures(self):
        h = ("2023-01-01", "2023-12-31")
        b, e = ["01/01/2023"], ["12/31/2023"]
        self.assertEqual(period_state(h, b, e, "2023"), "corroborated_post_cutover")
        self.assertEqual(period_state(h, b, e, "2024"), "source_year_conflict")
        self.assertEqual(period_state(h, b, [], "2023"), "missing_worksheet_date")
        self.assertEqual(period_state(h, b * 2, e, "2023"), "duplicate_worksheet_date")
        self.assertEqual(period_state(h, ["2/30/2023"], e, "2023"), "invalid_or_blank_date")
        self.assertEqual(period_state(h, ["01/02/2023"], e, "2023"), "header_worksheet_conflict")
        self.assertEqual(period_state(("2022-12-31", h[1]), ["12/31/2022"], e, "2023"),
                         "corroborated_pre_cutover")
        self.assertEqual(period_state((h[1], h[0]), e, b, "2023"), "invalid_period_order")

    def test_pinned_zip_aggregate_only(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "source.zip"
            with zipfile.ZipFile(path, "w") as z:
                z.writestr("RNL11_2023_rpt.csv", csv_bytes([
                    header("101", "01/01/2023", "12/31/2023"),
                    header("102", "01/01/2023", "12/31/2023")]))
                z.writestr("RNL11_2023_alpha.csv", csv_bytes([
                    ("101", *BEGIN, "01/01/2023"), ("101", *END, "12/31/2023"),
                    ("102", *BEGIN, "01/01/2023"),
                    ("999", *END, "12/31/2023"),
                    ("101", "S000002", "00700", "00100", "DO_NOT_RETAIN")]))
                z.writestr("RNL11_2023_nmrc.csv", "")
            scope = {"publisher_archive_bytes": path.stat().st_size,
                     "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                     "annual": [{"year": "2023", "reports": 2}],
                     "full": {"report_keys": 2}}
            result = run(path, scope)
            self.assertEqual(result["period_states"], {"corroborated_post_cutover": 1,
                                                       "missing_worksheet_date": 1})
            self.assertEqual(result["orphan_date_cells"], 1)
            self.assertNotIn("DO_NOT_RETAIN", str(result))
            self.assertNotIn("01/01/2023", str(result))
            self.assertEqual(result["monetary_values_qualified"], 0)
            self.assertFalse(result["public_row_promotion"])
            with self.assertRaisesRegex(ValueError, "report count pin"):
                run(path, {**scope, "annual": [{"year": "2023", "reports": 3}]})
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                run(path, {**scope, "source_sha256": "0" * 64})
