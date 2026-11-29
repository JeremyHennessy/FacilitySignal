import copy
import json
import unittest
from scripts import reconcile_postacute_owner_bridge as x

class PostacuteOwnerBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = json.loads(x.INPUT.read_text(encoding="utf-8"))
        cls.receipt = json.loads(x.parent.RECEIPT.read_text(encoding="utf-8"))["receipt"]
        cls.inventory = json.loads(x.parent.INVENTORY.read_text(encoding="utf-8"))

    def test_retained_receipts(self):
        r = x.evaluate(self.inputs, self.receipt, self.inventory)
        h, p = r["families"]["hha"], r["families"]["hospice"]
        for row, expected in ((h,(11522,11505,11502,4580,4575,4573,5,7)),
                              (p,(5690,5684,5683,3083,3081,3080,2,3))):
            keys = ("source_enrollments","institutional_enrollments","exact_four_key_enrollments",
                    "owner_distinct_enrollment_ids","enrollment_ids_with_exact_owner_pair",
                    "enrollment_ids_with_exact_owner_pair_and_four_key_agreement",
                    "owner_ids_without_exact_pair_in_institutional_projection",
                    "owner_ids_without_both_exact_pair_and_four_key_agreement")
            self.assertEqual(tuple(row[k] for k in keys), expected)
        self.assertEqual(r["canonical_merges"], 0)
        self.assertEqual(h["non_four_key_marginals"]["owner"], {
            "exact_enrollment_pac":2, "no_exact_owner_candidate":1})

    def test_wrong_owner_reference(self):
        inputs = copy.deepcopy(self.inputs)
        inputs["families"]["hha"]["enrollment"]["summary"]["reference_db_sha256"]["owner"] = "0"*64
        with self.assertRaises(ValueError):
            x.evaluate(inputs,self.receipt,self.inventory)

    def test_marginal_shift_rejected(self):
        inputs = copy.deepcopy(self.inputs)
        s = inputs["families"]["hha"]["enrollment"]["summary"]
        s["owner_exact_enrollment_pac"] -= 3
        s["owner_no_exact_owner_candidate"] += 3
        with self.assertRaises(ValueError):
            x.evaluate(inputs,self.receipt,self.inventory)
