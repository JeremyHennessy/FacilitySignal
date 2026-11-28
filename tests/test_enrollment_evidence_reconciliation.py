import copy
import json
import unittest
from scripts import reconcile_enrollment_evidence as x

class EnrollmentEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.receipt = json.loads(x.RECEIPT.read_text(encoding="utf-8"))["receipt"]
        cls.inventory = json.loads(x.INVENTORY.read_text(encoding="utf-8"))

    def test_real_receipt(self):
        r = x.evaluate(self.receipt, self.inventory)
        self.assertEqual(r["dispositions"], {"exact_all_keys":40545,
            "exact_enrollment_id_conflict":8,"no_exact_enrollment_id":156,"key_shape_review":0})
        self.assertEqual(r["care_and_registry_region_bounds"], [37383,37439])
        self.assertEqual(r["care_region_and_owner_role_bounds"], [24797,27070])
        self.assertFalse(r["joint_counts_measured"])
        self.assertEqual(r["canonical_merges"], 0)

    def test_pin_mismatch(self):
        receipt = copy.deepcopy(self.receipt)
        receipt["files"][0]["sha256"] = "0"*64
        with self.assertRaises(ValueError):
            x.evaluate(receipt, self.inventory)

    def test_marginal_mismatch(self):
        receipt = copy.deepcopy(self.receipt)
        receipt["summary"]["by_family"]["hospital-enrollment"]["all_keys_region_same"] += 1
        with self.assertRaises(ValueError):
            x.evaluate(receipt, self.inventory)

    def test_bounds_not_exact(self):
        self.assertEqual(x.bounds(10,8,7,6), [1,6])
        self.assertEqual(x.bounds(10,10,7), [7,7])
        for args in ((10,11,1),(10,True,1),(10,-1,0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                x.bounds(*args)
