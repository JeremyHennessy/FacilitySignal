import hashlib
import unittest

from scripts.probe_oig_cia_enforcement_institutional import (
    ContractError, names_only, project, subject_candidates,
)

INDEX = {"example hospital": {("hospital", "123456")},
         "duplicate hospital": {("hospital", "234567"), ("hospital", "345678")},
         "dr. example": {("hospital", "456789")}}
def fixture(titles):
    rows = "".join("<h2>" + t + "</h2><p>Sept. 15, 2026</p><ul>"
                   "<li>CIA Reportable Events</li></ul>" for t in titles)
    return ("<html><body><p>Showing 1–20 of 101 actions</p>"
            "<p>Sorted by date</p>" + rows + "</body></html>").encode()

def run_fixture(raw):
    return project(raw, INDEX, pin=hashlib.sha256(raw).hexdigest(), expected_bytes=len(raw))

class InstitutionalEnforcementTests(unittest.TestCase):
    def test_exact_full_subject(self):
        state, c, verb = subject_candidates("Example Hospital Agreed to Pay $7,000 for an allegation", INDEX)
        self.assertEqual((state, c, verb), ("single_exact_name_candidate", (("hospital", "123456"),), "agreed_to_pay"))
    def test_no_partial_subject(self):
        self.assertEqual(subject_candidates("Example Hospital and Other Name Agreed to Pay $9,000 for an allegation", INDEX)[0], "no_exact_name_candidate")
    def test_person_marker(self):
        self.assertEqual(subject_candidates("Dr. Example Pays $1,000 for an allegation", INDEX)[0], "excluded_person_marker")
    def test_ambiguous(self):
        self.assertEqual(subject_candidates("Duplicate Hospital Pays $7,000 for an allegation", INDEX)[0], "multiple_exact_name_candidates")
        self.assertEqual(len(names_only({("same", "x", "WA"): {("hospital", "123456")}, ("same", "y", "NY"): {("hospital", "234567")}})["same"]), 2)
    def test_report_no_names_ids_amounts(self):
        titles = ["Example Hospital Agreed to Pay $91,000 for a claim"] + ["Unrelated PRIVATE PERSON Pays $17,000 for a claim"] * 19
        report = run_fixture(fixture(titles))
        self.assertEqual(report["classification_counts"], {"no_exact_name_candidate": 19, "single_exact_name_candidate": 1})
        self.assertEqual(report["in_memory_projection_rows"], 1)
        self.assertEqual(report["retained_rows"], 0)
        for literal in ("PRIVATE", "Example Hospital", "123456", "91,000"):
            self.assertNotIn(literal, str(report))
    def test_drift_and_missing_metadata(self):
        raw = fixture(["Example Hospital Pays $1,000 for an allegation"] * 20)
        with self.assertRaisesRegex(ContractError, "exact_edition_changed"):
            project(raw, INDEX, pin="0"*64, expected_bytes=len(raw))
        with self.assertRaises(ContractError):
            run_fixture(fixture(["Example Hospital Pays $1,000 for an allegation"] * 19))
    def test_unqualified_title(self):
        self.assertEqual(subject_candidates("Example Hospital Excluded for 10 Years", INDEX)[0], "unqualified_title_grammar")

if __name__ == "__main__":
    unittest.main()
