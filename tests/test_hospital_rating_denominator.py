"""Actual aggregate publisher table versus pinned directory profile; no network or row values."""
import copy
import hashlib
import json
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "research/hospital_rating_denominator_20261129.json"

def screen(data):
    rows = data["rows"]
    if len(rows) != 5 or {x["stars"] for x in rows} != set(range(1, 6)):
        raise ValueError("rating category domain")
    if any(type(x["count"]) is not int or x["count"] < 0 for x in rows):
        raise ValueError("invalid category counts")
    declared = data["declared_total"]
    observed = sum(x["count"] for x in rows)
    if type(declared) is not int or min(declared, observed) <= 0:
        raise ValueError("invalid denominator")
    def matches(n):
        return all((Decimal(x["count"]) * 100 / n).quantize(
            Decimal("0.1"), rounding=ROUND_HALF_UP) == Decimal(x["pct"]) for x in rows)
    return {"category_sum": observed, "declared_minus_sum": declared - observed,
            "percentages_match_category_sum": matches(observed),
            "percentages_match_declared_total": matches(declared),
            "publication_gate": "held" if declared != observed or not matches(declared) else "arithmetic_only"}

class HospitalRatingDenominatorTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(RECEIPT.read_text(encoding="utf-8"))

    def test_actual_publisher_denominator_conflict(self):
        self.assertEqual(screen(self.data), {
            "category_sum": 3203, "declared_minus_sum": 1406,
            "percentages_match_category_sum": True,
            "percentages_match_declared_total": False, "publication_gate": "held"})
        self.assertFalse(self.data["application_clearance"])

    def test_pinned_directory_separate_grain_and_release(self):
        d = self.data["directory"]
        raw = (ROOT / d["profile_path"]).read_bytes()
        self.assertEqual(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                         d["profile_git_blob"])
        hospital = next(x for x in json.loads(raw)["sources"] if x["source"] == "hospital")
        field = next(x for x in hospital["fields"] if x["field"] == "Hospital overall rating")
        self.assertEqual(hospital["source_sha256"], d["source_sha256"])
        self.assertEqual(hospital["period"], d["release"])
        self.assertEqual(hospital["profiled_rows"], d["source_rows"])
        self.assertEqual(field["states"], {"not_available": d["not_available"],
                                           "other_nonblank": d["nonblank_integer_shape"]})
        self.assertEqual(field["lexical_shapes"], {"unsigned_integer_text": d["nonblank_integer_shape"]})
        self.assertEqual(d["source_rows"], d["not_available"] + d["nonblank_integer_shape"])
        self.assertNotEqual(d["release"][:7], self.data["calculation_edition"])

    def test_duplicate_or_missing_category_fails_closed(self):
        bad = copy.deepcopy(self.data)
        bad["rows"][-1]["stars"] = 4
        with self.assertRaises(ValueError):
            screen(bad)

    def test_corrected_denominator_still_not_release_clearance(self):
        candidate = copy.deepcopy(self.data)
        candidate["declared_total"] = 3203
        self.assertEqual(screen(candidate)["publication_gate"], "arithmetic_only")
        self.assertFalse(candidate["application_clearance"])

if __name__ == "__main__":
    unittest.main()
