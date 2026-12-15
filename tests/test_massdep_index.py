import unittest
from scripts.archive_massdep_index import contract, project, NoRedirect


class Index(unittest.TestCase):
    def test_contract(self):
        rule = contract()
        self.assertEqual(len(rule["objects"]), 24)
        self.assertFalse(rule["public_promotion"])
        for key, (size, digest) in rule["objects"].items():
            self.assertRegex(key, r"^[0-9]{7}$")
            self.assertRegex(digest, r"^[a-f0-9]{64}$")
            self.assertTrue(0 < size < 20000)

    def test_refuse_unpinned(self):
        self.assertRaises(ValueError, project, {})
        self.assertRaises(ValueError, project, {k: bytes(n) for k, (n, _) in contract()["objects"].items()})
        self.assertRaises(ValueError, NoRedirect().redirect_request)
