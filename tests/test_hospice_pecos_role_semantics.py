"""Pin the aggregate-only hospice role semantic reference to its reviewed receipt."""
import hashlib
import json
import unittest
from collections import Counter
from pathlib import Path
from scripts import qualify_hospice_pecos_bridge as bridge

ROOT = Path(__file__).resolve().parents[1]

class HospiceRoleSemanticsTests(unittest.TestCase):
    def test_exact_receipt_and_role_domain(self):
        evidence = json.loads((ROOT / "research/hospice_pecos_q4_2026_role_semantics.json").read_text())
        raw = (ROOT / evidence["input"]["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        self.assertEqual(blob, evidence["input"]["git_blob_sha"])
        receipt = json.loads(raw)
        self.assertEqual(receipt["publisher_period"], evidence["input"]["publisher_period"])
        counts = receipt["result"]["owner_rows"]["exact_candidate_org_role_codes"]
        self.assertEqual(set(evidence["role_dictionary"]), bridge.ROLES)
        self.assertTrue(set(counts) <= bridge.ROLES)
        groups = Counter()
        for code, item in evidence["role_dictionary"].items():
            self.assertEqual(item["eligible_role_rows"], counts.get(code, 0))
            groups[item["category"]] += item["eligible_role_rows"]
        self.assertEqual(dict(groups), evidence["category_counts"])
        self.assertEqual(sum(groups.values()), receipt["result"]["owner_rows"]["organization_disposition"]["exact_candidate"])
        self.assertEqual(sum(groups.values()), evidence["eligible_role_rows"])
        self.assertFalse(evidence["public_promotion"])

    def test_non_equity_roles_remain_separate(self):
        e = json.loads((ROOT / "research/hospice_pecos_q4_2026_role_semantics.json").read_text())
        roles = e["role_dictionary"]
        for code, category in {"34":"direct_equity", "35":"indirect_equity", "36":"mortgage_interest",
                               "37":"security_interest", "43":"operational_control"}.items():
            self.assertEqual(roles[code]["category"], category)
        self.assertEqual(e["category_counts"]["direct_equity"], 3031)
        self.assertEqual(e["category_counts"]["indirect_equity"], 13590)
        self.assertEqual(e["category_counts"]["operational_control"], 980)
        self.assertEqual(e["category_counts"]["mortgage_interest"], 217)
        self.assertEqual(e["category_counts"]["security_interest"], 137)

if __name__ == "__main__":
    unittest.main()
