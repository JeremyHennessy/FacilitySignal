import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts.nursing_original_field_projection import omitted_fields, pinned_json


class OriginalFieldProjectionTests(unittest.TestCase):
    def setUp(self):
        self.provider = {"address": "1 Test Road", "city": "Example", "state": "MA", "zip": "01234"}
        self.row = [17, "2", "Y", "Y", "N", "Y", "N"]

    def test_health_order_overlap_and_location(self):
        x = omitted_fields(self.provider, {17}, "health_citations", self.row)
        self.assertEqual(list(x), ["Provider Address", "City/Town", "ZIP Code",
            "Survey Footnote", "Inspection Cycle", "Standard Deficiency",
            "Complaint Deficiency", "Infection Control Inspection Deficiency",
            "Citation under IDR", "Citation under IIDR", "Location", "Processing Date"])
        self.assertEqual((x["Survey Footnote"], x["ZIP Code"], x["Standard Deficiency"],
                          x["Complaint Deficiency"], x["Citation under IDR"]),
                         ("29", "01234", "Y", "Y", "Y"))
        self.assertEqual(x["Location"], "1 Test Road,Example,MA,01234")

    def test_blank_not_negative(self):
        x = omitted_fields(self.provider, set(), "health_citations", self.row)
        self.assertEqual(x["Survey Footnote"], "")
        self.assertEqual(x["Processing Date"], "2026-10-01")

    def test_fire_version(self):
        x = omitted_fields(self.provider, {17}, "fire_citations", self.row)
        self.assertEqual(len(x), 12)
        self.assertEqual(x["Tag Version"], "New")
        self.assertNotIn("Survey Footnote", x)

    def test_rejects_invalid_rows(self):
        for family, row in [("penalties", self.row), ("health_citations", [0, *self.row[1:]]),
                            ("fire_citations", [200388, *self.row[1:]]),
                            ("health_citations", [True, *self.row[1:]]),
                            ("health_citations", [17, "4", *self.row[2:]]),
                            ("health_citations", [*self.row[:-1], ""]),
                            ("health_citations", self.row[:-1])]:
            with self.subTest(family=family, row=row):
                with self.assertRaises(ValueError):
                    omitted_fields(self.provider, set(), family, row)

    def test_pin_rejects_changed_or_reencoded_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test.json"
            raw = b'{"x":1}'
            p.write_bytes(raw)
            pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            self.assertEqual(pinned_json(p, pin), {"x": 1})
            for changed in (b'{"x":2}', json.dumps({"x": 1}).encode()):
                p.write_bytes(changed)
                with self.assertRaises(ValueError):
                    pinned_json(p, pin)
