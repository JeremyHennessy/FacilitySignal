import tempfile
import unittest
from pathlib import Path
import openpyxl

from scripts import archive_qcor_transplant_rhc_fields as m
from scripts import qualify_qcor_transplant_rhc_fields as q


class ExactArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        p = self.root / "source.xlsx"
        w = openpyxl.Workbook()
        w.active.append(q.HEADER)
        w.active.append(["013401", "Private name", "Private address", "City", "AL", "00000", "Region",
                         "AB12", "2026-01-01", "Complaint", "J0043", "Private description", "Standard", "Private narrative", None])
        w.active.append(["013402", "Private name", "Private address", "City", "WA", "00000", "Region",
                         "AB13", "2026-01-02", "Unknown private text", "J0000", "Private description", "Memo", None, None])
        w.active.append(["013403", "Private name", "Private address", "City", "WA", "00000", "Region",
                         "AB14", "2026-01-03", "Standard", "J0088", "Private description", "N/A", None, None])
        w.save(p)
        w.close()
        self.rows = []
        self.expected = q.qualify("transplant", p, self.rows.append)

    def test_exact_candidate_pins(self):
        for family, count in [("transplant", 6634), ("rhc", 16481)]:
            x = m.proof(family)
            self.assertEqual(x["source_observations"], count)
            self.assertFalse(x["public_promotion"])
            self.assertTrue(m.storage.prefix_for(m.key_for(family), x["source"]["sha256"]).endswith(x["source"]["sha256"]))

    def test_sqlite_roundtrip_and_field_semantics(self):
        p = self.root / "projection.sqlite3"
        m.write(p, self.rows)
        rows = m.read(p)
        self.assertEqual(rows, self.rows)
        s = m.summary(rows, self.expected, m.reduced_rows(rows))
        self.assertEqual(s["enriched_row_kinds"], {"nonmemo_tag": 1, "memo": 1, "unresolved_tag_kind": 1})
        self.assertEqual(s["field_presence"]["survey_type"], {"retained": 2, "null": 1})
        self.assertEqual(s["historical_reduced_comparison"]["exact_reduced_tuple_multiset_overlap"], 3)
        self.assertFalse(s["public_promotion"])
        for value in ("Private name", "Private address", "Private description", "Private narrative", "Unknown private text"):
            self.assertNotIn(value, str(rows))

    def test_changed_projection_and_field_counts_rejected(self):
        rows = list(self.rows)
        rows[0] = rows[0][:4] + ("WA",) + rows[0][5:]
        with self.assertRaises(ValueError):
            m.validate(rows, self.expected)
        changed = dict(self.expected, distinct_provider_keys=999)
        with self.assertRaises(ValueError):
            m.validate(self.rows, changed)

    def test_multiset_not_ordinal_identity(self):
        prior = m.reduced_rows(self.rows)
        prior[0] = (10, *prior[0][1:])
        x = m.compare_prior(self.rows, prior)
        self.assertEqual(x["exact_reduced_tuple_multiset_overlap"], 3)
        self.assertEqual(x["same_ordinal_reduced_tuple_matches"], 2)
        self.assertFalse(x["same_reduced_ordinal_population"])

    def test_source_boundary(self):
        with self.assertRaises(ValueError):
            m.key_for("other")
        with self.assertRaises(ValueError):
            m.storage.prefix_for("unqualified-source", "a" * 64)


if __name__ == "__main__":
    unittest.main()
