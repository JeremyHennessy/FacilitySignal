import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import audit_hospital_alpha_recovery as a


class RecoveryTests(unittest.TestCase):
    def test_selector_ambiguity_and_non_disclosure(self):
        rows = [["1", "A000000", "00600", "00000", "00600example"],
                ["1", "A000000", "00601", "00000", "00700example"],
                ["2", "A000000", "00600", "00000", " "],
                ["2", "A000000", "00700", "00000", "00700example"],
                ["2", "A000000", "00700", "00000", "00700example"],
                ["2", "S200001", "00300", "00200", "example"]]
        profile = a.selector.profile({"1": ("a",), "2": ("b",)}, rows, 6)
        self.assertNotIn("example", json.dumps(profile))
        self.assertFalse(profile["public_serving_allowed"])
        self.assertEqual(profile["labels_by_line"]["00600"],
                         {"matching_standard_code_candidate": 1, "blank": 1, "absent": 0})
        self.assertEqual(profile["labels_by_line"]["00601"]["different_target_standard_code_candidate"], 1)
        self.assertEqual(profile["labels_by_line"]["00700"]["multiple"], 1)
        self.assertEqual(profile["header_fields"]["ccn"]["header_conflict"], 1)
        for bad in (rows[:-1], rows + [rows[0]], [["bad", *rows[0][1:]], *rows[1:]]):
            with self.assertRaises(ValueError):
                a.selector.profile({"1": ("a",), "2": ("b",)}, bad, 6)

    def test_period_and_identity_match_are_exact(self):
        rec = dict(report_key="12", ccn="001234", state="MA",
                   period_begin="2024-01-02", period_end="2024-12-31")
        rpt = {"12": ("001234", "", "1/2/2024", "12/31/2024")}
        fields = dict(ccn=["001234"], state=["MA"], begin=["2024-01-02"], end=["2024-12-31"])
        puf = {"12": ("001234", "MA", "2024-01-02", "12/31/2024")}
        self.assertEqual(a.capacity_match([rec], rpt, {"12": fields}, puf), 1)
        for bad in (dict(ccn=["1234"]), dict(begin=["2/1/2024"]), dict(end=[""]),
                    dict(state=["NY"]), dict(begin=fields["begin"] * 2)):
            with self.assertRaises(ValueError):
                a.capacity_match([rec], rpt, {"12": {**fields, **bad}})
        with self.assertRaises(ValueError):
            a.capacity_match([rec], rpt, {"12": fields}, {})

    def test_wrong_bytes_stop_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(a.zipfile, "ZipFile") as opener:
            source = Path(tmp) / "source.zip"
            source.write_bytes(b"not the sealed input")
            with self.assertRaises(ValueError):
                a.recover(source, None, None, None, None, None, [])
            opener.assert_not_called()

    def test_no_label_inference_or_silent_profile_downgrade(self):
        states = {}
        for n, line, value in [("r", "00601", "00600subline"), ("a", "00600", "00600text"),
                               ("b", "00600", "00700text"), ("c", "00600", "00600"),
                               ("d", "00600", ""), ("e", "00600", "00600one"), ("e", "00600", "00600two")]:
            a.note_label(states, [n, "A000000", line, "00000", value])
        self.assertNotIn(("r", "00601"), states)
        self.assertEqual(list(states.values()), ["standard_code_candidate", "other_or_unresolved",
                                                "other_or_unresolved", "blank_label", "multiple_labels"])
        with self.assertRaisesRegex(ValueError, "identity inputs"):
            a.recover(None, None, None, None, None, None, [], profile_numeric=True)
