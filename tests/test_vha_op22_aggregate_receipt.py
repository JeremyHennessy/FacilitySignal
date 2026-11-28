"""Offline regression for the admitted aggregate CMS VA OP-22 receipt.

No source retrieval or result rows. Coverage is not a quality score or site count.
"""
import json
import unittest
from pathlib import Path
from scripts.audit_cms_vha_op22_national import value_shape, period

RECEIPT = Path(__file__).resolve().parents[1] / "research/cms_vha_op22_national_coverage_20261128.json"

class VhaOP22ReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = json.loads(RECEIPT.read_text(encoding="utf-8"))

    def test_complete_release_and_scope(self):
        r = self.r
        for key in ("publisher_reported_match_count", "returned_rows",
                    "unique_literal_facility_ids", "unit_percentage_rows"):
            self.assertEqual(r[key], 132)
        self.assertEqual(r["source"]["release"], "2026-11-12")
        self.assertEqual(r["date_windows"], {"2024-01-01 to 2024-12-31": 132})
        self.assertEqual(r["join_scope"], {
            "VA_cohort_exact_state": 132, "typed_va_directory_ids": 132,
            "VA_cohort_state_mismatch": 0, "directory_non_VA_cohort": 0,
            "op22_ids_not_in_typed_va_cohort": 0, "outside_directory": 0,
            "typed_va_ids_not_in_op22": 0,
        })

    def test_cross_table_marginals_and_missingness(self):
        r = self.r
        cross = r["lexical_states_by_footnote"]
        self.assertEqual(sum(x["rows"] for x in cross), 132)
        self.assertEqual(len({(x["footnote"], x["score"], x["sample"]) for x in cross}), len(cross))
        for dimension, marginal in (("footnote", "literal_footnotes"),
                                    ("score", "score_lexical_states"),
                                    ("sample", "sample_lexical_states")):
            self.assertTrue(all(x[dimension] in r[marginal] for x in cross))
            for key, count in r[marginal].items():
                self.assertEqual(sum(x["rows"] for x in cross if x[dimension] == key), count)
        for key in ("score_lexical_states", "sample_lexical_states"):
            self.assertEqual(r[key], {"numeric": 128, "not_available": 4, "blank": 0})

    def test_combined_admin_reporting_not_standalone(self):
        r = self.r
        rows = [x for x in r["lexical_states_by_footnote"] if x["footnote"] in ("24", "5_and_24")]
        self.assertEqual(sum(x["rows"] for x in rows), r["footnote_24_rows_including_additional_codes"])
        self.assertEqual(r["footnote_24_rows_including_additional_codes"], 4)
        for state, expected in (("numeric", 3), ("not_available", 1)):
            self.assertEqual(sum(x["rows"] for x in rows if x["score"] == state), expected)
            self.assertEqual(r["footnote_24_" + state + "_score_rows"], expected)
        self.assertEqual(r["literal_footnotes"]["blank"], 125)

    def test_value_and_date_boundaries(self):
        self.assertEqual(value_shape("0"), "numeric")
        self.assertEqual(value_shape("Not Available"), "not_available")
        self.assertEqual(value_shape(""), "blank")
        self.assertEqual(value_shape("100"), "numeric")
        for bad in ("100.1", "-1", "NaN", " 1", "1e2"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                value_shape(bad)
        with self.assertRaises(ValueError):
            value_shape("1.5", sample=True)
        self.assertEqual(period("02/29/2024"), "2024-02-29")
        for bad in ("02/29/2023", "2024-01-01", "1/1/2024"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                period(bad)
