"""Verify HHA archived aggregate role semantics against existing receipt pins."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research"

def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))

def group(counts, domain, mapping):
    if len(domain) != len(set(domain)) or not set(counts) <= set(domain) or not set(domain) <= set(mapping):
        raise ValueError("role domain")
    if any(type(v) is not int or v < 0 for v in counts.values()):
        raise ValueError("role count")
    out = {}
    for c in domain:
        k = mapping[c]
        out[k] = out.get(k, 0) + counts.get(c, 0)
    return out

class HhaArchivedRolesTest(unittest.TestCase):
    def test_receipt_and_population(self):
        e = load("hha_archived_role_semantics_20261129.json")
        a = e["historical_archive"]
        p, = [x for x in load("azure_archive_inventory_20261126.json")["receipts"] if x["key"] == a["key"]]
        self.assertEqual(p["source_sha256"], e["publisher"]["sha256"])
        for key in ("run", "job", "files", "base_receipt_sha256"):
            self.assertEqual(p[key], a[key])
        c = e["counts"]
        self.assertEqual(c["input_rows"], 102942)
        self.assertEqual(c["source_columns"], 38)
        self.assertEqual(c["input_rows"], c["organization_role_rows"] + c["excluded_individual_rows"] + c["rejected_rows"])
        self.assertEqual(c["organization_role_rows"], p["observations"])
        self.assertEqual(c["rejected_rows"], 0)
        self.assertEqual(c["individual_rows_retained"], 0)
        self.assertFalse(c["public_promotion"])

    def test_semantics(self):
        e = load("hha_archived_role_semantics_20261129.json")
        prev = load("pecos_cross_family_role_reconciliation_20261129.json")
        c = e["counts"]
        self.assertEqual(set(e["role_domain"]), set("01 03 25 34 35 36 37 38 39 40 41 42 43 44".split()))
        self.assertEqual(len(c["role_code_counts"]), 8)
        grouped = group(c["role_code_counts"], e["role_domain"], prev["role_code_crosswalk"])
        self.assertEqual(grouped, e["counts_by_category"])
        self.assertEqual(sum(grouped.values()), c["organization_role_rows"])
        self.assertEqual(e["previous_cross_family_total"], prev["total_source_role_observations"])
        self.assertEqual(e["combined_heterogeneous_role_observations"], 163111)
        self.assertEqual(e["combined_heterogeneous_role_observations"], e["previous_cross_family_total"] + c["organization_role_rows"])
        self.assertNotIn("direct_equity_no_threshold_in_label", grouped)

    def test_invalid_domain_or_counts(self):
        for counts in ({"85": 1}, {"34": True}, {"34": -1}, {"34": 1.5}):
            with self.assertRaises(ValueError):
                group(counts, ["34"], {"34": "direct_equity_threshold"})
