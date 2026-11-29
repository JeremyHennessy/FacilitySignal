"""Pinned aggregate evidence and narrow CMS 2540-10 line 14 semantic boundary."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class SNFContractLaborScopeTests(unittest.TestCase):
    def setUp(self):
        self.e = json.loads((ROOT / "research/snf_contract_labor_scope_20261129.json").read_text())

    def test_pinned_measure_and_report_grain(self):
        p = self.e["prior_evidence"]
        raw = (ROOT / p["path"]).read_bytes()
        self.assertEqual(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(), p["git_blob"])
        form = json.loads(raw)["forms"]["snf"]
        self.assertEqual(form["archive_source_sha256"], p["source_sha256"])
        self.assertEqual(form["report_key_intersection"], p["report_intersection"])
        m = form["measures"][self.e["field"]]
        self.assertEqual(m["coordinate"], self.e["coordinate"])
        self.assertEqual(m["comparisons"], {"equal_decimal": p["equal_decimal"], "puf_missing_archive_absent": p["missing_both"]})
        self.assertEqual(p["equal_decimal"] + p["missing_both"], p["report_intersection"])
        self.assertEqual(m["archive_report_keys_with_coordinate"], p["archive_coordinate_rows"])
        self.assertEqual(m["archive_duplicate_coordinate_report_keys"], 0)
        self.assertEqual(p["archive_coordinate_rows"] - p["equal_decimal"], p["archive_only_with_coordinate"])

    def test_scope_and_missing_values_not_commercial_clearance(self):
        d = self.e["source_review"]
        self.assertEqual(self.e["form"], "CMS-2540-10")
        self.assertEqual((d["section"], d["line"], d["column"]), ("4105.1", 14, 3))
        self.assertEqual(d["scope_end_exclusive"], "2025-09-30")
        self.assertTrue({"housekeeping", "security", "unrelated_facility_services"}.issubset(d["excluded"]))
        self.assertIn("hours cannot be accurately determined", d["zero_caution"])
        self.assertTrue(self.e["gates"]["documented_scope"])
        self.assertTrue(all(v is False for k, v in self.e["gates"].items() if k != "documented_scope"))

if __name__ == "__main__":
    unittest.main()
