import hashlib
import io
from pathlib import Path
import sys
import unittest

from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from qualify_hrsa_metadata_only import inspect_metadata


class MetadataOnlyTests(unittest.TestCase):
    def sample(self):
        book = Workbook()
        sheet = book.active
        sheet.append(["Field Name", "Definition", "Valid Values"])
        sheet.append(["Field 1", "Example definition", "A/B"])
        sheet.append(["Field 2", None, None])
        sheet.append(["Field 3", "Other definition", None])
        sheet.append(["Field 3", "Conflicting definition", None])
        sheet.append(["Unrelated", "Field 4", None])
        buf = io.BytesIO()
        book.save(buf)
        book.close()
        raw = buf.getvalue()
        contract = {"pinned_dictionary_sha256": hashlib.sha256(raw).hexdigest(),
                    "fields": [{"ordinal": i, "header": f"Field {i}"} for i in range(1, 56)]}
        return raw, contract

    def test_positions_and_roles_without_disclosure(self):
        raw, contract = self.sample()
        result = inspect_metadata(raw, contract)
        self.assertEqual(result["label_matched_fields"], 4)
        self.assertEqual(result["unique_label_fields"], 3)
        self.assertEqual(result["unique_definition_candidates"], 1)
        self.assertEqual(result["dictionary_definition_verified_fields"], 0)
        self.assertEqual(result["source_records_retrieved"], 0)
        self.assertFalse(result["public_app_promotion"])
        self.assertNotIn("Example definition", str(result))
        self.assertTrue(result["fields"][0]["matches"][0]["domain_cell_present"])
        self.assertFalse(result["fields"][3]["matches"][0]["definition_cell_present"])

    def test_wrong_pin_fails_closed(self):
        raw, contract = self.sample()
        contract["pinned_dictionary_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "pinned release"):
            inspect_metadata(raw, contract)

    def test_ambiguous_schema_does_not_infer_definitions(self):
        book = Workbook()
        book.active.append(["Field Name", "Definition", "Description"])
        book.active.append(["Field 1", "a", "b"])
        buf = io.BytesIO()
        book.save(buf)
        book.close()
        raw = buf.getvalue()
        contract = {"pinned_dictionary_sha256": hashlib.sha256(raw).hexdigest(),
                    "fields": [{"ordinal": i, "header": f"Field {i}"} for i in range(1, 56)]}
        result = inspect_metadata(raw, contract)
        self.assertEqual(result["unique_label_fields"], 1)
        self.assertEqual(result["unique_definition_candidates"], 0)

    def test_unpaired_candidate_retains_both_hashes_without_qualification(self):
        raw, contract = self.sample()
        contract["pinned_dictionary_sha256"] = "0" * 64
        result = inspect_metadata(raw, contract, unpaired_candidate=True)
        self.assertFalse(result["pin_matched"])
        self.assertEqual(result["release_pairing"], "unpaired_candidate_only")
        self.assertEqual(result["expected_dictionary_sha256"], "0" * 64)
        self.assertEqual(result["dictionary_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(contract["pinned_dictionary_sha256"], "0" * 64)
        for key in ("dictionary_definition_verified_fields", "observed_domain_qualified_fields", "source_records_retrieved", "retained_institutional_rows"):
            self.assertEqual(result[key], 0)
        self.assertFalse(result["public_app_promotion"])
        self.assertNotIn("Example definition", str(result))
