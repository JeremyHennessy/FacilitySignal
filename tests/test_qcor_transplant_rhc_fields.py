import tempfile
import unittest
from pathlib import Path

import openpyxl
from scripts import qualify_qcor_transplant_rhc_fields as m


class FieldRecoveryTests(unittest.TestCase):
    def fixture(self, rows, header=m.HEADER):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = Path(td.name) / "source.xlsx"
        w = openpyxl.Workbook()
        w.active.append(header)
        for row in rows:
            w.active.append(row)
        w.save(path)
        w.close()
        return path

    def row(self, **kw):
        vals = ["013401", "Sensitive fixture", "Private street", "City", "AL", "00000", "Region", "AB12",
                "2026-01-01", "Standard", "J0043", "Private description", "Standard", "Private narrative", None]
        for key, value in kw.items():
            vals[int(key.removeprefix("c"))] = value
        return vals

    def test_exact_prior_pins(self):
        self.assertEqual(m.prior("transplant")["source_observations"], 6634)
        self.assertEqual(m.prior("rhc")["source_observations"], 16481)

    def test_source_specific_link_boundary(self):
        for key, name in (("transplant", "Transplant"), ("rhc", "RHC")):
            caption = "Download full " + name + " 2567 dataset (Excel/XLSX)"
            endpoint = "/download" + name + "2567"
            self.assertEqual(m.resolve(key, '<a href="' + endpoint + '">' + caption + '</a>'), m.BASE.rstrip("/") + endpoint)
            for bad in ("https://other.example" + endpoint, endpoint + "?x=1", "/downloadASC2567"):
                with self.assertRaises(ValueError):
                    m.resolve(key, '<a href="' + bad + '">' + caption + '</a>')

    def test_population_and_enriched_kind(self):
        rows = [self.row(), self.row(c10="J0000", c12="Standard"),
                self.row(c10="E0000", c12="Memo"), self.row(c4=None, c9=None, c8="2026-01-02")]
        for key in m.SPECS:
            r = m.qualify(key, self.fixture(rows))
            self.assertEqual(r["source_observations"], 4)
            self.assertEqual(r["source_scoped_event_keys"], 2)
            self.assertEqual(r["enriched_row_kinds"], {"nonmemo_tag": 2, "unresolved_tag_kind": 1, "memo": 1})
            self.assertEqual(r["field_presence"]["reported_state"], {"retained": 3, "null": 1})
            self.assertEqual(r["field_presence"]["survey_type"], {"retained": 3, "null": 1})
            self.assertFalse(r["source_authority_present"])
            self.assertFalse(r["public_promotion"])

    def test_unknown_and_private_text_not_emitted(self):
        r = m.qualify("rhc", self.fixture([self.row(c4="Secret state", c9="Unknown person", c12="Unknown type")]))
        self.assertEqual(r["unqualified_literal_counts"], {"reported_state": 1, "survey_type": 1, "tag_type": 1})
        for value in ("Secret state", "Unknown person", "Unknown type", "Sensitive fixture",
                      "Private street", "Private description", "Private narrative"):
            self.assertNotIn(value, str(r))
        self.assertEqual(r["retained_row_level_records"], 0)

    def test_header_and_tag_drift_fail_closed(self):
        with self.assertRaises(ValueError):
            m.qualify("transplant", self.fixture([self.row()], header=m.HEADER[:-1] + ("Unexpected",)))
        with self.assertRaises(ValueError):
            m.qualify("rhc", self.fixture([self.row(c10="BAD TAG")]))


if __name__ == "__main__":
    unittest.main()
