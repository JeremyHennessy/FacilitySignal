"""Reconcile historical IRF directory, HCRIS and PSF aggregate receipts.

No raw records, Azure access, new parent links or application clearance.
The 810 candidate CCNs, 752 literal historical pairs, 751 companion-
corroborated candidate CCNs and 757 companion-corroborated report-end
assessments are different grains. The latter includes repeated reports.
"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "fs043_irf_parent_candidate_audit_20261128.json": "fb7f690158b8ffac04fd48b74b8d68e3322e463f",
    "irf_hcris_report_relationship_20261128.json": "5602b288bf0bbd25015cebfd08ea8de4e8496fd5",
    "irf_psf_payment_scope_20261128.json": "d8402d8420d1e4a0c06d12b90de53a86a91b954c",
}


class IrfCrossReceiptReconciliation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        receipts = []
        for name, pin in PINS.items():
            raw = (ROOT / "research" / name).read_bytes()
            blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            if blob != pin:
                raise AssertionError("Aggregate receipt pin changed: " + name)
            receipts.append(json.loads(raw))
        cls.directory, cls.hcris, cls.psf = receipts
        cls.all = cls.psf["cohorts"]["all_candidates"]
        cls.literal = cls.psf["cohorts"]["literal_hcris_pair"]
        cls.strong = cls.psf["cohorts"]["companion_corroborated_hcris_pair"]
        cls.missing = cls.psf["cohorts"]["no_literal_hcris_pair"]

    def test_directory_and_report_partitions(self):
        d = self.directory["aggregate"]
        h = self.hcris
        self.assertEqual(sum(d["shapes"].values()), d["rows"])
        self.assertEqual(sum(d["counts"].values()), d["rows"])
        q = h["candidate_comparisons"]["all_literal_identifier_candidates"]
        self.assertEqual(d["rows"] - d["counts"]["not_unit"], q["requested_candidates"])
        self.assertEqual(q["requested_candidates"], self.all["requested_ccns"])
        self.assertEqual(sum(h["report_outcomes"].values()), h["report_rows"])
        self.assertEqual(h["literal_pair_rows"] - h["literal_distinct_pairs"], h["repeated_pair_keys"])
        outcomes = q["outcomes"]
        self.assertEqual(outcomes["exact_pair_lettered_third"] + outcomes["exact_pair_lettered_third_fourth"],
                         self.literal["requested_ccns"])
        self.assertEqual(outcomes["companion_corroborated"], self.strong["requested_ccns"])
        self.assertEqual(outcomes["unit_not_returned_in_literal_pairs"], self.missing["requested_ccns"])
        # Companion-corroborated is a subset, not another additive partition.
        self.assertEqual(self.all["requested_ccns"], self.literal["requested_ccns"] + self.missing["requested_ccns"])

    def test_psf_lineage_and_cohort_marginals(self):
        self.assertEqual(self.psf["hcris_lineage"]["archive_sha256"], self.hcris["archive"]["sha256"])
        for key in ("requested_ccns", "any_exact_psf_ccn",
                    "any_literal_type50_with_effective_date_by_extract",
                    "inverted_source_intervals_across_all_versions"):
            with self.subTest(key=key):
                self.assertEqual(self.all[key], self.literal[key] + self.missing[key])
                self.assertLessEqual(self.strong[key], self.literal[key])

    def test_effective_date_checkpoint_partitions(self):
        for day in self.all["retrospective_checkpoint_counts"]:
            for cohort in self.psf["cohorts"].values():
                self.assertEqual(sum(cohort["retrospective_checkpoint_counts"][day].values()),
                                 cohort["requested_ccns"])
            a, l, s, m = [x["retrospective_checkpoint_counts"][day]
                          for x in (self.all, self.literal, self.strong, self.missing)]
            for label in set(a) | set(l) | set(s) | set(m):
                with self.subTest(day=day, label=label):
                    self.assertEqual(a.get(label, 0), l.get(label, 0) + m.get(label, 0))
                    self.assertLessEqual(s.get(label, 0), l.get(label, 0))

    def test_report_end_grain_and_scope(self):
        p = self.psf
        counts = p["at_hcris_report_end_reconstructed_from_october_2025_extract"]
        rows = p["at_hcris_report_end_assessment_rows"]
        for label, outcomes in counts.items():
            self.assertEqual(sum(outcomes.values()), rows[label])
        for label in set(counts["all_literal"]) | set(counts["companion_corroborated"]):
            self.assertLessEqual(counts["companion_corroborated"].get(label, 0),
                                 counts["all_literal"].get(label, 0))
        self.assertEqual(rows["all_literal"] - self.literal["requested_ccns"], 6)
        self.assertEqual(rows["companion_corroborated"] - self.strong["requested_ccns"], 6)
        self.assertEqual(counts["companion_corroborated"]["type_50_waiver_N"], 736)
        self.assertEqual(self.strong["retrospective_checkpoint_counts"]["2025-10-01"]["type_50_waiver_N"], 729)

    def test_no_publication_or_current_status_upgrade(self):
        self.assertEqual(self.directory["confirmed_parent_links"], 0)
        self.assertEqual(self.directory["canonical_property_matches"], 0)
        self.assertEqual(self.directory["new_retained_rows"], 0)
        self.assertEqual(self.hcris["raw_provider_rows_or_values_retained"], 0)
        self.assertEqual(self.psf["provider_rows_identifiers_or_values_retained"], 0)
        self.assertEqual(self.hcris["application_clearance"], "pending")
        self.assertEqual(self.psf["application_clearance"], "pending")


if __name__ == "__main__":
    unittest.main()
