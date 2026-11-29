"""Aggregate-only regression checks for the FY2024 HHA visit cohort.

No source fetch, Azure call or row-level parity claim.
"""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    return json.loads((ROOT / "research" / name).read_text())

def intersection_bounds(n, *counts):
    if not counts or n < 0 or any(c < 0 or c > n for c in counts):
        raise ValueError("invalid marginal counts")
    return max(0, sum(counts) - (len(counts)-1)*n), min(counts)

class HhaVisitCohortTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e = load("hha_visit_cohort_20261129.json")
        cls.a = cls.e["receipt_summary"]
        cls.ledger = load("azure_archive_inventory_20261126.json")
        cls.coverage = load("coverage_status.json")

    def test_archive_receipt_pins(self):
        e = self.e
        for name, sha in (("hha-selected-cost-2024", e["source_sha256"]),
                          ("hcris-hha-2024", self.coverage["hcris_hha_structural_baseline"]["audit"]["publisher"]["sha256"])):
            rows = [x for x in self.ledger["receipts"] if x["key"] == name]
            self.assertEqual(len(rows), 1)
            rec = rows[0]
            self.assertEqual(rec["source_sha256"], sha)
            self.assertEqual(rec["base_receipt_sha256"], e["base_receipt_sha256"])
            if name == "hha-selected-cost-2024":
                self.assertEqual(rec["files"], e["files"])
                self.assertEqual(rec["run"], e["source_run"])
                self.assertEqual(rec["job"], e["source_job"])
                self.assertEqual(rec["observations"], self.a["stored_rows"])
            else:
                self.assertEqual(next(f["sha256"] for f in rec["files"] if f["path"] == "projection.sqlite3"), e["hcris_projection_sha256"])
                self.assertEqual(rec["observations"], sum(t["rows"] for t in self.coverage["hcris_hha_structural_baseline"]["audit"]["tables"].values()))

    def test_report_and_date_counts(self):
        a = self.a
        n = a["input_rows"]
        self.assertEqual(n, 10970)
        self.assertEqual(n, a["stored_rows"] + a["rejected_rows"])
        self.assertEqual(a["rejected_rows"], 0)
        self.assertEqual(a["exact_duplicate_rows"], 0)
        self.assertEqual(a["distinct_ccns"], 10794)
        self.assertEqual(a["ccns_with_multiple_reports"], 174)
        self.assertEqual(sum(a["link_counts"].values()), n)
        self.assertEqual(sum(a["hcris_exact_report_key_candidates"].values()), n)
        for prefix in ("begin_", "end_"):
            self.assertEqual(sum(v for k,v in a["fiscal_date_shape_counts"].items() if k.startswith(prefix)), n)
        self.assertEqual(a["fiscal_date_shape_counts"]["begin_ambiguous"], 1315)
        self.assertEqual(a["fiscal_date_shape_counts"]["end_ambiguous"], 61)

    def test_documented_measure_coordinates_and_missingness(self):
        a = self.a
        self.assertEqual(a["columns"], 201)
        self.assertEqual(a["projected_measure_count"], 4)
        self.assertEqual([m["name"] for m in self.e["measures"]], a["projected_measure_names"])
        self.assertEqual([m["line"] for m in self.e["measures"]], [1,11,2,3])
        for m in self.e["measures"]:
            self.assertEqual((m["worksheet"], m["column"]), ("S3-Part1", 1))
            self.assertEqual(m["value_states"], a["measure_value_states"][m["name"]])
            self.assertEqual(set(m["value_states"]), {"blank","positive"})
            self.assertEqual(sum(m["value_states"].values()), a["input_rows"])

    def test_bounds_not_joint_measurement(self):
        a = self.a
        n = a["input_rows"]
        s = a["link_counts"]["same_state"]
        k = a["hcris_exact_report_key_candidates"]["exact_report_key"]
        self.assertEqual(intersection_bounds(n,s,k), (10483,10489))
        self.assertEqual(tuple(self.e["report_with_both_candidate_links_bounds"]), intersection_bounds(n,s,k))
        for m in self.e["measures"]:
            self.assertEqual(tuple(m["positive_with_both_candidate_links_bounds"]), intersection_bounds(n,s,k,m["value_states"]["positive"]))
        self.assertEqual(intersection_bounds(10,2,3), (0,2))
        with self.assertRaises(ValueError):
            intersection_bounds(10,11)
        self.assertFalse(self.e["row_level_value_parity"])
        self.assertFalse(self.e["public_promotion"])
        self.assertFalse(a["public_promotion"])
