import json
import unittest

from scripts.qcor_transplant_period_aggregate import aggregate, reconcile, PERIODS


def row(o, day, event="PRIVATE-EVENT", typ="Standard", status="recognized_literal"):
    return [o, "PRIVATE-CCN", event, day, "XX", "qualified_postal_code", typ, status,
            "X0001", "Health", "recognized_literal", "nonmemo_tag", "nonmemo_tag"]


class PeriodAggregateTests(unittest.TestCase):
    def test_boundaries_and_event_grain(self):
        dates = [d for _, start, end in PERIODS for d in (start, end)]
        rows = [row(i, d) for i, d in enumerate(dates, 2)]
        rows.append(row(10, dates[0], typ=None, status="unqualified_literal"))
        out = aggregate(rows)
        self.assertEqual([b["source_observations"] for b in out], [3, 2, 2, 2])
        self.assertEqual([b["source_scoped_event_keys"] for b in out], [2, 2, 2, 2])
        self.assertEqual(out[0]["survey_type"], {"Standard": 2, "not_retained": 1})
        self.assertNotIn("PRIVATE", json.dumps(out))
        reconcile(out, {"source_observations": 9, "source_scoped_event_keys": 8,
                        "field_status": {"survey_type": {"recognized_literal": 8, "unqualified_literal": 1}},
                        "enriched_row_kinds": {"nonmemo_tag": 9},
                        "recognized_literals": {"survey_type": {"Standard": 8}},
                        "field_presence": {"survey_type": {"retained": 8, "null": 1}}})

    def test_reject_out_of_scope_and_noncanonical_date(self):
        for day in ("2010-01-11", "2026-09-03", "20190101", "2019-02-30"):
            with self.subTest(day=day), self.assertRaises(ValueError):
                aggregate([row(2, day)])

    def test_reject_bad_ordinal_or_unknown_literal(self):
        with self.assertRaises(ValueError):
            aggregate([row(3, "2019-01-01")])
        with self.assertRaises(ValueError):
            aggregate([row(2, "2019-01-01", typ="Unknown")])

    def test_reconcile_reject_wrong_total(self):
        with self.assertRaises(ValueError):
            reconcile(aggregate([row(2, "2019-01-01")]), {"source_observations": 2})


if __name__ == "__main__":
    unittest.main()
