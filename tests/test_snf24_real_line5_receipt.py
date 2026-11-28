"""Reconcile the actual FY2025 aggregate replay without accessing source rows.

The receipt is observed base cells before subscript gating; it must not be
interpreted as the exact qualified per-column population or as financial values.
"""
import json
from pathlib import Path
import unittest

RECEIPT = Path(__file__).resolve().parents[1] / "research/snf24_worksheet_a_line5_aggregate_20261128.json"
COLUMNS = ("employee_wages", "contract_labor", "labor_subtotal", "nonlabor", "unadjusted_subtotal")
EQUATIONS = {"eq12_to_3": "123", "eq34_to_5": "345", "eq124_to_5": "1245"}


class RealSNF24Line5ReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))

    def test_release_and_partition_accounting(self):
        r = self.receipt
        self.assertEqual(r["archive_sha256"], "d34ae917f2da83e25c668547589c6da0044fd5852eea8f6bb16567205371d253")
        self.assertEqual(r["rows"], {
            "A000000": 1665731, "alpha": 3581725, "numeric": 12357505,
            "line5_base_projected_rows": 50064, "line5_subscript_rows": 72,
        })
        self.assertEqual({k: v["report_count"] for k, v in r["line5"].items()},
                         {"identity_or_period_hold": 118, "pre_rev3": 11674, "rev3": 10})
        self.assertEqual(sum(v.get("subscript_held_reports", 0) for v in r["line5"].values()), 14)
        self.assertEqual(sum(v["report_count"] - v.get("subscript_held_reports", 0)
                             for k, v in r["line5"].items() if k != "identity_or_period_hold"), 11670)

    def test_independent_presence_and_observed_cell_marginals(self):
        count = 0
        for cohort, group in self.receipt["line5"].items():
            n = group["report_count"]
            patterns = group["presence"]
            self.assertEqual(sum(patterns.values()), n, cohort)
            for pattern in patterns:
                self.assertTrue(pattern == "none" or
                                (pattern == "".join(sorted(set(pattern))) and set(pattern) <= set("12345")))
            for idx, column in enumerate(COLUMNS, 1):
                states = group["cells"][column]
                self.assertEqual(sum(states.values()), n, (cohort, column))
                self.assertTrue(set(states) <= {"absent", "positive_integer_shape", "negative_integer_shape"})
                observed = sum(v for k, v in states.items() if k != "absent")
                self.assertEqual(observed, sum(v for k, v in patterns.items() if str(idx) in k))
                count += observed
        self.assertEqual(count, self.receipt["rows"]["line5_base_projected_rows"])

    def test_complete_equations_respect_subscript_and_identity_holds(self):
        totals = dict.fromkeys(EQUATIONS, 0)
        for cohort, group in self.receipt["line5"].items():
            held = group.get("subscript_held_reports", 0)
            for label, required in EQUATIONS.items():
                outcomes = group[label]
                if cohort == "identity_or_period_hold":
                    self.assertEqual(outcomes, {})
                    continue
                self.assertEqual(sum(outcomes.values()), group["report_count"] - held)
                self.assertEqual(outcomes.get("unequal", 0), 0)
                before_hold = sum(v for p, v in group["presence"].items()
                                  if set(required) <= set(p))
                exact = outcomes.get("exact", 0)
                self.assertLessEqual(exact, before_hold)
                self.assertGreaterEqual(exact, before_hold - held)
                totals[label] += exact
        self.assertEqual(totals, {"eq12_to_3": 3851, "eq34_to_5": 11329, "eq124_to_5": 3687})

    def test_missing_contract_labor_is_not_an_observed_zero(self):
        old = self.receipt["line5"]["pre_rev3"]
        new = self.receipt["line5"]["rev3"]
        self.assertEqual(old["cells"]["contract_labor"]["absent"], 7633)
        self.assertEqual(new["cells"]["contract_labor"], {"absent": 9, "positive_integer_shape": 1})
        self.assertEqual(old["eq12_to_3"]["incomplete_parts_residual_zero"], 7635)
        self.assertEqual(new["eq12_to_3"]["incomplete_parts_residual_zero"], 9)
        # Residual arithmetic with an absent component is not a complete equation.
        self.assertNotEqual(old["eq12_to_3"]["exact"], sum(old["eq12_to_3"].values()))


if __name__ == "__main__":
    unittest.main()
