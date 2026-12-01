import unittest
from scripts.qualify_ny_hfis_domains import summarize, edition, PINS

class TestDomains(unittest.TestCase):
    def test_state_unknown_is_not_disclosed(self):
        result = summarize([{"state": "New York", "n": "3"}, {"state": "unreviewed", "n": "2"}], ("state",), 5)
        self.assertNotIn("unreviewed", str(result))
        self.assertEqual(result["rows_reconciled"], 5)

    def test_measure_grain(self):
        result = summarize([{"attribute_type":"Bed", "sub_type":"Permanent","n":"4","measured":"3"},
                            {"attribute_type":"unreviewed","n":"2","measured":"0"}],
                           ("attribute_type","sub_type"), 6, True)
        self.assertIn({"categories":["Bed","non_null"],"rows":3}, result["measure_presence_by_safe_type"])
        self.assertNotIn("unreviewed", str(result))

    def test_invalid_groups(self):
        for rows in ([{"state":"NY","n":"3"},{"state":"NY","n":"3"}],
                     [{"state":"NY","n":"2"}],
                     [{"state":"NY","n":"6","fac_id":"1"}]):
            with self.assertRaises(ValueError):
                summarize(rows, ("state",), 6)
        with self.assertRaises(ValueError):
            summarize([{"attribute_type":"Bed","n":"1","measured":"2"}], ("attribute_type","sub_type"), 1, True)

    def test_edition_drift(self):
        with self.assertRaises(ValueError):
            edition({"id":"vn5v-hh5r","rowsUpdatedAt":0,"viewLastModified":0,"columns":[]}, PINS["general"])
