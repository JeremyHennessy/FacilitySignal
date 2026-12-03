import unittest

from scripts import profile_cms_update_metadata_guard as p


class UpdateMetadataGuardTests(unittest.TestCase):
    def test_fixed_counts_and_no_literals(self):
        rows = [p.SAFE, ("", "Hospital: update.csv", "12-Nov-26"),
                ("https://example.invalid", "Hospital.csv", "bad date"),
                ("", "Hospital..csv", "12-Nov-26"),
                ("", "hidden@example.invalid", "12-Nov-26")]
        result = p.profile(rows)
        self.assertEqual(result["rows"], 5)
        self.assertEqual(result["whole_guard_counts"], {"pass": 1, "fail": 4})
        self.assertEqual(result["field_guard_counts"]["filename"], {"pass": 2, "fail": 3})
        self.assertEqual(result["field_guard_counts"]["location"], {"pass": 4, "fail": 1})
        self.assertEqual(result["field_guard_counts"]["date"], {"pass": 4, "fail": 1})
        self.assertEqual(result["filename_failure_reason_counts"]["character_colon"], 1)
        self.assertEqual(result["filename_failure_reason_counts"]["consecutive_periods"], 1)
        self.assertEqual(result["filename_failure_reason_counts"]["pattern_email_shape"], 1)
        self.assertNotIn("hidden@example.invalid", str(result))
        self.assertNotIn("Hospital: update.csv", str(result))

    def test_source_guard_is_not_relaxed(self):
        for bad in ("", "A" * 241, "data@example.invalid", "data: revised.csv",
                    "data..csv", "data\nnew.csv", "data\u2013new.csv"):
            self.assertFalse(p.accepted(("", bad, "12-Nov-26")))
            self.assertTrue(p.filename_reasons(bad))
        self.assertTrue(p.accepted(p.SAFE))
        self.assertEqual(p.filename_reasons("Hospital.csv"), set())
