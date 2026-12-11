"""Falsification fixtures for source-scoped hospital co-coverage, not facility status."""
import unittest

from scripts.audit_public_hospital_cms_co_coverage import Invalid, matrix


def action(number=1, state="NY", status="single_exact_candidate", candidates=None):
    if candidates is None:
        candidates = [["hospital", state, "012345"]]
    return state, [
        number, "x", "42", "name", "address", "city", state, "Warning Notice",
        "1/1/2024", "Warning Notice", "2024-01-01", "both_same", status, candidates,
    ]


class HospitalCoCoverage(unittest.TestCase):
    def setUp(self):
        self.d = [{"state": "NY", "ccn": "012345"}, {"state": "NJ", "ccn": "012345"}]
        self.n = [[
            1, "2026-01-01", "Hospital", "NY", "Termination Notice", "numeric_6",
            "registry_and_directory_candidate", ["qies", 1, "012345", "NY"],
            ["hospital", "NY", "012345"],
        ]]
        self.r = {("012345", 1): [1, "NY", "01"]}

    def audit(self, *actions):
        return matrix(self.d, self.n, actions, self.r)

    def test_same_candidate_does_not_merge_events_or_count_repeated_case_twice(self):
        e = self.audit(action(), action(2))
        self.assertEqual(e["same_directory_keys_both_sources"], 1)
        self.assertEqual(e["notice_hospital_actions"], {"Termination Notice": 1})
        self.assertEqual(e["hpt_single_candidate_hospital_actions"], {"Warning Notice": 2})
        self.assertEqual(e["hpt_single_candidate_hospital_provider_case_pairs"], 1)
        self.assertEqual(e["hpt_distinct_publisher_case_ids"], 1)
        self.assertEqual((e["legal_relationships_claimed"], e["current_status_claims"]), (0, 0))

    def test_same_literal_different_state_is_not_an_overlap(self):
        self.assertEqual(self.audit(action(state="NJ"))["same_directory_keys_both_sources"], 0)

    def test_ambiguous_hpt_is_counted_but_not_promoted(self):
        e = self.audit(action(status="multiple_exact_candidates", candidates=[
            ["hospital", "NY", "012345"], ["hospital", "NY", "023456"],
        ]))
        self.assertEqual(e["same_directory_keys_both_sources"], 0)
        self.assertEqual(e["hpt_excluded_counts"]["ambiguous_HPT_with_notice_candidate"], 1)

    def test_hpt_numeric_identity_refused(self):
        with self.assertRaisesRegex(Invalid, "HPT directory identity"):
            self.audit(action(candidates=[["hospital", "NY", 12345]]))

    def test_duplicate_hpt_and_notices_refused(self):
        with self.assertRaisesRegex(Invalid, "HPT source grain"):
            self.audit(action(), action())
        self.n.append(self.n[0].copy())
        with self.assertRaisesRegex(Invalid, "duplicate notice ordinal"):
            self.audit(action())

    def test_qies_wrong_ordinal_or_wrong_provider_type_refused(self):
        self.r[("012345", 1)] = [1, "NY", "02"]
        with self.assertRaisesRegex(Invalid, "notice QIES provider identity"):
            self.audit(action())
        self.r[("012345", 1)] = [2, "NY", "01"]
        with self.assertRaisesRegex(Invalid, "notice QIES provider identity"):
            self.audit(action())

    def test_cross_state_hpt_link_not_promoted(self):
        with self.assertRaisesRegex(Invalid, "HPT directory identity"):
            self.audit(action(state="NJ", candidates=[["hospital", "NY", "012345"]]))

    def test_unrecognized_date_state_refused(self):
        a = action()
        a[1][11] = "guessed"
        with self.assertRaisesRegex(Invalid, "HPT date classification"):
            self.audit(a)
