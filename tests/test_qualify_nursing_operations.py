import unittest

from scripts import qualify_nursing_operations as q


class NursingOperationsTests(unittest.TestCase):
    def test_mixed_periods_require_exact_keys(self):
        rows = [("STAFFING_TURNOVER","", "04/01/2025","03/31/2026","","20261001"),
                ("STAFFING_LEVELS","", "04/01/2026","06/30/2026","","20261001")]
        self.assertEqual(q.periods(rows),q.INTERVALS)
        for bad in (rows[:1], rows+rows, [rows[0], (*rows[1][:2],"06/01/2026",*rows[1][3:])]):
            with self.assertRaises(ValueError):
                q.periods(bad)

    def test_annotated_ratings_and_missingness(self):
        self.assertEqual(q.value_state(44,"1","24"),"reported_positive")
        self.assertEqual(q.value_state(52,"","6"),"not_reported")
        self.assertEqual(q.value_state(58,"0.0",""),"reported_zero")
        self.assertEqual(q.value_state(60,"0",""),"reported_zero")
        for args in [(52,"",""),(54,"0.2","6"),(44,"6",""),(56,"100.5",""),
                     (60,"0.12",""), (50,"-0.05",""),(55,"1e02","")]:
            with self.assertRaises(ValueError):
                q.value_state(*args)

    def test_exact_tag_not_broad_category(self):
        lookup = {"K0353":["K","0353","K-0353","example sprinkler","Smoke Deficiencies"]}
        row = ["2025-01-02","Fire Safety","K0353","Smoke Deficiencies","example sprinkler"]
        q.match("fire_citations",row,lookup)
        for bad in [[*row[:2],"K0351",*row[3:]], [*row[:3],"Other",row[-1]],
                    [*row[:4],"different"], ["2030-01-01", *row[1:]]]:
            with self.assertRaises(ValueError):
                q.match("fire_citations",bad,lookup)
        with self.assertRaises(ValueError):
            q.match("health_citations",row,lookup)

    def test_family_and_tag_prefixes(self):
        self.assertEqual(len(q.TAGS),sum(len(v) for v in q.TOPICS.values()))
        self.assertEqual(len(q.TAGS),20)
        self.assertNotEqual(q.TAGS["K0923"],q.TAGS["F0923"])
        self.assertNotIn("K0927",q.TAGS)

    def test_cycle_scope(self):
        r = [""]*42
        self.assertIsNone(q.fire_counts(r))
        r[9],r[11] = "2026-03-06","0"
        r[22:40] = ["0"]*18
        self.assertEqual(q.fire_counts(r),0)
        r[31] = "3"
        with self.assertRaises(ValueError):
            q.fire_counts(r)
        r[11] = "3"
        self.assertEqual(q.fire_counts(r),3)
        r[11] = ""
        with self.assertRaises(ValueError):
            q.fire_counts(r)
