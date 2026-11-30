"""Derive joint column availability from two pinned aggregate receipts only."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "research/snf24_line5_joint_availability_20261130.json"


def marginals(patterns):
    return tuple(sum(n for p, n in patterns.items() if str(i) in p)
                 for i in range(1, 6))


def feasible_holds(patterns, held_count, differences):
    """Enumerate bounded integer histograms, never identifiers or amounts."""
    keys = tuple(sorted(patterns))
    def visit(i, left, rem, selected):
        if i == len(keys):
            if left == 0 and not any(rem):
                yield dict(selected)
            return
        key = keys[i]
        for n in range(min(left, patterns[key]) + 1):
            tail = tuple(v - n * (str(j) in key)
                         for j, v in enumerate(rem, 1))
            if any(v < 0 or v > left - n for v in tail):
                continue
            yield from visit(i + 1, left - n, tail, (*selected, (key, n)))
    yield from visit(0, held_count, differences, ())


class SNF24JointAvailabilityTests(unittest.TestCase):
    def test_unique_held_histogram_and_joint_coverage(self):
        r = json.loads(RECEIPT.read_text())
        evidence = []
        for pin in r["evidence"]:
            raw = (ROOT / pin["path"]).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            self.assertEqual(blob, pin["git_blob"])
            evidence.append(json.loads(raw))
        a, b = evidence
        self.assertEqual(a["archive_sha256"], r["source_sha256"])
        self.assertEqual(b["source_sha256"], r["source_sha256"])
        before = Counter()
        for name, group in a["line5"].items():
            if name != "identity_or_period_hold":
                before.update(group["presence"])
        self.assertEqual(dict(before), r["before_hold"])
        self.assertEqual(sum(before.values()), b["cohort"]["identity_period_corroborated"])
        observed = tuple(b["observed_cells"][c] for c in r["column_order"])
        differences = tuple(x-y for x,y in zip(marginals(before), observed))
        held = b["cohort"]["subscript_held_within_corroborated"]
        self.assertEqual(held, r["held_reports"])
        solutions = list(feasible_holds(before, held, differences))
        self.assertEqual(solutions, [r["held"]])
        eligible = {p:n-r["held"][p] for p,n in before.items()}
        self.assertEqual(eligible, r["eligible"])
        self.assertEqual(sum(eligible.values()), r["eligible_reports"])
        self.assertEqual(r["eligible_reports"], b["cohort"]["eligible_base_line"])
        self.assertEqual(marginals(eligible), observed)
        self.assertEqual(sum(observed), r["eligible_observed_cells"])
        self.assertEqual(sum(differences), r["held_cells"])
        self.assertEqual(sum(observed) + sum(differences), a["rows"]["line5_base_projected_rows"])
        for name, required in (("labor","123"),("subtotal","345"),("direct_reconstructed","1245")):
            self.assertEqual(sum(n for p,n in eligible.items() if set(required)<=set(p)),
                             b["complete_exact_equations"][name])
        self.assertEqual(b["complete_unequal_equations"], 0)
        self.assertEqual(r["new_rows_ingested"], 0)
        self.assertFalse(r["private_retention_verified"])
        self.assertFalse(r["public_row_level_promotion"])

    def test_solver_does_not_force_unique_solution(self):
        self.assertEqual(len(list(feasible_holds({"1":1,"2":1,"12":1,"none":1},2,(1,1,0,0,0)))),2)
        self.assertEqual(list(feasible_holds({"1":1},1,(0,1,0,0,0))), [])
