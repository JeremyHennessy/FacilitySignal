"""Release-specific aggregate HRSA dictionary diagnostic; never a site-data qualification.

The unpaired replacement has 34 unique labels, 8 multi-label fields with
one populated definition, one conflicting domain (BPHC Assigned Number),
one conflicting definition (Site Status Description), and 11 unmatched.
Blank definition cells are not competing definitions. These are candidate
positions/hashes only, not verified meanings or observed value domains.
"""
import json
import re
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class HrsaMetadataDriftTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drift = json.loads((ROOT / "research/hrsa_metadata_drift_20261129.json").read_text())
        cls.contract = json.loads((ROOT / "research/hrsa_site_field_contract_20261128.json").read_text())

    def test_release_pairing_fails_closed(self):
        d, c = self.drift, self.contract
        self.assertEqual(d["source_id"], c["source_id"])
        self.assertEqual(d["baseline_site_csv_sha256"], c["pinned_source_sha256"])
        self.assertEqual(d["expected_dictionary_sha256"], c["pinned_dictionary_sha256"])
        self.assertEqual(d["retrieval"]["sha256"], d["dictionary_sha256"])
        self.assertNotEqual(d["dictionary_sha256"], d["expected_dictionary_sha256"])
        self.assertIs(d["pin_matched"], False)
        self.assertEqual(d["release_pairing"], "unpaired_candidate_only")
        self.assertEqual(d["run_conclusion"], "failure_expected_historical_pin_mismatch")

    def test_all_fields_reconciled(self):
        d, c = self.drift, self.contract
        self.assertEqual([f["ordinal"] for f in d["fields"]], list(range(1, 56)))
        self.assertEqual([f["ordinal"] for f in c["fields"]], list(range(1, 56)))
        self.assertEqual(Counter(f["disposition"] for f in c["fields"]),
                         {"candidate": 30, "defer": 10, "exclude": 15})
        self.assertEqual(sum(bool(f["matches"]) for f in d["fields"]), d["label_matched_fields"])
        self.assertEqual(sum(len(f["matches"]) == 1 for f in d["fields"]), d["unique_label_fields"])
        self.assertEqual(d["label_matched_fields"], 44)
        self.assertEqual(d["unique_label_fields"], 34)

    def test_populated_hashes_distinguished_from_blank_cells(self):
        groups = Counter()
        for f in self.drift["fields"]:
            matches = f["matches"]
            if not matches:
                groups["unmatched"] += 1
                continue
            definitions = [m["definition_sha256"] for m in matches if m["definition_cell_present"]]
            domains = [m["domain_sha256"] for m in matches if m["domain_cell_present"]]
            for digest in definitions + domains:
                self.assertRegex(digest, r"^[0-9a-f]{64}$")
            if len(matches) == 1:
                self.assertEqual(len(definitions), 1)
                self.assertEqual(len(domains), 1)
                groups["unique"] += 1
            elif len(definitions) == 1 and len(domains) == 1:
                groups["one_populated"] += 1
            elif len(set(definitions)) == 1 and len(set(domains)) > 1:
                self.assertEqual(f["ordinal"], 4)
                self.assertEqual(self.contract["fields"][3]["header"], "BPHC Assigned Number")
                groups["domain_conflict"] += 1
            elif len(set(definitions)) > 1:
                self.assertEqual(f["ordinal"], 16)
                self.assertEqual(self.contract["fields"][15]["header"], "Site Status Description")
                groups["definition_conflict"] += 1
            else:
                self.fail("Unexpected ambiguity class")
        self.assertEqual(groups, {"unique": 34, "one_populated": 8, "unmatched": 11,
                                  "domain_conflict": 1, "definition_conflict": 1})

    def test_no_qualification_or_publication_upgrade(self):
        d, c = self.drift, self.contract
        for key in ("dictionary_definition_verified_fields", "observed_domain_qualified_fields",
                    "source_records_retrieved", "retained_institutional_rows"):
            self.assertEqual(d[key], 0)
        self.assertIs(d["public_app_promotion"], False)
        for f in c["fields"]:
            for key in ("dictionary_definition_verified", "observed_domain_qualified", "row_level_publication"):
                self.assertIs(f[key], False)


if __name__ == "__main__":
    unittest.main()
