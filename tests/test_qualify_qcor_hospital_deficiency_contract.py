import unittest
from scripts import qualify_qcor_hospital_deficiency_contract as m

class ReportContractTests(unittest.TestCase):
    def fixture(self):
        return b'<form action="/report" method="post"><input type="hidden" name="token" value="secret-fixture"><input type="checkbox" name="uncorrected" value="x">' + b''.join(('<select name="field%d"><option value="private-fixture">value</option></select>' % i).encode() for i in range(4)) + b'</form>'
    def test_safe_contract(self):
        r=m.qualify(self.fixture())
        self.assertEqual(r["same_origin_action_path"],"/report")
        self.assertEqual(r["hidden_input_count"],1)
        self.assertEqual(len(r["controls"]),5)
        self.assertNotIn("private-fixture",str(r))
        self.assertNotIn("secret-fixture",str(r))
        self.assertNotIn("token",str(r))
        self.assertEqual(r["query_submissions"],0)
        self.assertFalse(r["public_promotion"])
    def test_reject_off_origin_or_ambiguous(self):
        for x in (self.fixture().replace(b'/report',b'https://example.test/report'),
                  self.fixture().replace(b'/report',b'/report?token=secret'),
                  self.fixture()+self.fixture()):
            with self.assertRaises(ValueError):m.qualify(x)
    def test_reject_unbounded_control_name(self):
        with self.assertRaises(ValueError):m.qualify(self.fixture().replace(b'field0',b'x'*81))

if __name__=="__main__":unittest.main()
