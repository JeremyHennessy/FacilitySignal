import unittest
from datetime import date
from scripts.qualify_renal_a7_cost_cells import cell, PARENT, WATER, TARGETS, equations, evaluate_report

def fixture():
    result = []
    for line, multiplier in ((1, 1), (2, 2), (3, 3)):
        for col, value in enumerate((1, 2, 3, 6, 4, 5, 6, 15, 21), 1):
            result.append((*cell(line, col), str(value * multiplier)))
    result.append((*PARENT, "63"))
    return result

def check(rows, **kwargs):
    return evaluate_report(rows, period_start=kwargs.pop("period_start", date(2024,1,1)),
                           period_end=kwargs.pop("period_end", date(2024,12,31)),
                           period_verified=kwargs.pop("period_verified", True), **kwargs)

class RenalA7CostTests(unittest.TestCase):
    def test_grid_and_accounting(self):
        self.assertEqual(len(TARGETS), 28)
        self.assertEqual(len(WATER), 6)
        self.assertEqual(WATER, {( "A700002", f"{n:03d}00", f"{c:03d}00") for n in (1,2,3) for c in (3,7)})
        self.assertEqual(len(equations()), 19)
        actual = check(fixture())
        self.assertEqual(set(actual["equations"].values()), {"exact"})
        self.assertEqual(set(actual["cells"].values()), {"positive"})

    def test_missing_blank_duplicate_zero_and_negative(self):
        rows = [r for r in fixture() if r[:3] not in (cell(1,3),cell(2,3),cell(2,7),cell(3,7))]
        rows += [(*cell(2,3)," "), (*cell(2,7),"0.00"), (*cell(3,7),"-3"), (*cell(1,7),"6")]
        result = check(rows)
        cells = result["cells"]
        self.assertEqual([cells["/".join(c)] for c in (cell(1,3),cell(2,3),cell(2,7),cell(3,7),cell(1,7))],
                         ["absent","blank","zero","negative","duplicate"])
        self.assertEqual(result["equations"]["row1_col4"], "incomplete")
        self.assertEqual(result["equations"]["row1_col8"], "incomplete")
        self.assertEqual(result["equations"]["col7_total"], "incomplete")

    def test_exact_parent_reconciliation_and_fractional_review(self):
        rows = [r for r in fixture() if r[:3] != PARENT]
        result = check(rows + [(*PARENT,"64")])
        self.assertEqual(result["equations"]["worksheet_a_line6"], "unequal")
        result = check(rows + [(*PARENT,"63.10")])
        self.assertEqual(result["equations"]["worksheet_a_line6"], "incomplete")
        self.assertEqual(result["cells"]["/".join(PARENT)], "numeric_review")

    def test_no_annual_partition_date_inference(self):
        for kwargs, status in (
            ({"period_verified": False}, "unverified"),
            ({"period_start": None}, "unverified"),
            ({"period_start": date(2022,12,31)}, "pre_cutover"),
            ({"period_end": date(2024,1,1)}, "unverified"),
        ):
            self.assertEqual(check(fixture(), **kwargs), {"period":status,"cells":{},"equations":{}})

if __name__ == "__main__":
    unittest.main()
