"""Reconcile three retained PECOS aggregate receipts without source downloads."""
import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research"

def load_pinned(name, sha):
    raw = (ROOT / name).read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    if actual != sha:
        raise ValueError("aggregate receipt changed: " + name)
    return json.loads(raw)

def group_codes(counts, domain, mapping):
    if not set(counts) <= set(domain) or not set(domain) <= set(mapping):
        raise ValueError("unqualified role code")
    if any(type(n) is not int or n < 0 for n in counts.values()):
        raise ValueError("invalid count")
    groups = Counter()
    for code in domain:
        groups[mapping[code]] += counts.get(code, 0)
    return dict(groups)

class CrossFamilyPecosTests(unittest.TestCase):
    def test_pinned_real_aggregate_reconciliation(self):
        e = json.loads((ROOT / "pecos_cross_family_role_reconciliation_20261129.json").read_text())
        a = load_pinned("pecos_role_semantic_audit_20261126.json", "4dd4b6fd1e2c17232f9119a1da51f9645da6f344")
        h = load_pinned("hospice_pecos_q4_2026_role_semantics.json", "8b4d770b21054dc60800b718b4fb2956ae54f14c")
        b = load_pinned("hospice_pecos_q4_2026_bridge_aggregate.json", "5612e7b3b9bbe22d11697823be48a9950055351d")
        total = 0
        for family in ("hospital", "snf", "hospice"):
            row = e["families"][family]
            if family == "hospice":
                counts = b["result"]["owner_rows"]["exact_candidate_org_role_codes"]
                domain = h["role_dictionary"]
                expected = b["result"]["owner_rows"]["organization_disposition"]["exact_candidate"]
                release = b["publisher_period"]
            else:
                owner = a["families"][family]["owner"]
                counts = owner["role_code_counts"]
                domain = a["role_domain"][family]
                expected = owner["counts"]["exact_enrollment_pac_candidate"]
                release = a["sources"][family + "-owner"]["release"]
            grouped = group_codes(counts, domain, e["role_code_crosswalk"])
            self.assertEqual(grouped, row["counts_by_category"])
            self.assertEqual(sum(grouped.values()), expected)
            self.assertEqual(row["role_rows"], expected)
            self.assertEqual(row["release"], release)
            self.assertEqual(row["allowed_code_count"], len(domain))
            self.assertEqual(row["observed_code_count"], len(counts))
            total += expected
        self.assertEqual(total, e["total_source_role_observations"])
        self.assertEqual(total, 141377)

    def test_threshold_and_other_roles_distinct(self):
        e = json.loads((ROOT / "pecos_cross_family_role_reconciliation_20261129.json").read_text())
        m = e["role_code_crosswalk"]
        self.assertEqual(len({m[c] for c in ("34", "35", "36", "37", "43", "71", "72", "85", "86")}), 9)
        self.assertEqual(e["families"]["snf"]["counts_by_category"]["direct_equity_no_threshold_in_label"], 2443)
        self.assertEqual(e["families"]["snf"]["counts_by_category"]["indirect_equity_no_threshold_in_label"], 6768)
        self.assertNotIn("additional_disclosable_party", e["families"]["hospice"]["counts_by_category"])

    def test_unknown_or_invalid_counts_fail_closed(self):
        for counts in ({"999": 1}, {"34": -1}, {"34": True}, {"34": 0.5}):
            with self.assertRaises(ValueError):
                group_codes(counts, ["34"], {"34": "direct_equity_threshold"})
