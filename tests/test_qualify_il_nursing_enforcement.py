import json
import unittest
from scripts.qualify_il_nursing_enforcement import qualify

def fixture(body):
    return ("<h1>2nd Quarter Report April-June 2026</h1>" + body).encode()

def block(docket="NH 26-C0123", suffix=""):
    return ("<p>FACILITY NAME: Example institution</p><p>DOCKET NUMBER: " + docket
            + "</p><p>Survey Date – 04/10/2026</p><p>Type A violation. A fine of $25,000.00</p>"
            + suffix)

class Qualification(unittest.TestCase):
    def test_separate_markers(self):
        x = qualify(fixture(block(suffix="<p>Type C violation. No Fine</p><p>Total Fine: $25,000.00</p>")
                            + block("NH 26-CS0124")))
        self.assertEqual(x["facility_header_markers"], 2)
        self.assertEqual(x["docket_markers"], 2)
        self.assertEqual(x["violation_type_mentions"], {"A": 2, "C": 1})
        self.assertEqual(x["fine_amount_mentions"], 2)
        self.assertEqual(x["total_fine_mentions"], 1)
        self.assertEqual(x["explicit_no_fine_mentions"], 1)
        self.assertEqual(x["block_exceptions"], {})
        self.assertNotIn("Example institution", json.dumps(x))
        self.assertNotIn("NH 26-", json.dumps(x))

    def test_repeated_docket_not_removed(self):
        x = qualify(fixture(block() + block()))
        self.assertEqual((x["docket_markers"], x["distinct_docket_literals"]), (2, 1))

    def test_missing_date_and_type(self):
        x = qualify(fixture("<p>FACILITY NAME: Test</p><p>DOCKET NUMBER: NH 26-C0123</p>"))
        self.assertEqual(x["block_exceptions"], {"no_survey_date_marker": 1, "no_type_marker": 1})

    def test_unassigned_leading_marker(self):
        with self.assertRaises(ValueError):
            qualify(fixture("<p>DOCKET NUMBER: NH 26-C0123</p>" + block()))

    def test_wrong_edition(self):
        with self.assertRaises(ValueError):
            qualify(block().encode())

    def test_hidden_markers(self):
        x = qualify(fixture("<script>FACILITY NAME: do not count</script>" + block()))
        self.assertEqual(x["facility_header_markers"], 1)

if __name__ == "__main__":
    unittest.main()
