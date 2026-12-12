import unittest
from unittest.mock import patch

from scripts import audit_nursing_original_field_reader as a


class OriginalFieldReaderAuditTests(unittest.TestCase):
    def test_exact_source_fields_and_association(self):
        family = "health_citations"
        fields = dict.fromkeys(a.field_order(family), "N")
        fields.update({"Provider Address": "1 Test Road", "ZIP Code": "01234",
                       "Survey Footnote": "", "Inspection Cycle": "2",
                       "Complaint Deficiency": "Y", "Standard Deficiency": "Y"})
        source = dict(fields, **{"CMS Certification Number (CCN)": "012345", "State": "MA"})
        record = {"canonical_position": 1, "source_ordinal": 17, "fields": fields}
        with patch.object(a, "verify_row") as verify:
            a.check_record(record, source, ["base"], 1, family, "012345", "MA")
            verify.assert_called_once()
            for bad in (dict(record, canonical_position=2),
                        dict(record, fields=dict(reversed(list(fields.items())))),
                        dict(record, fields=dict(fields, **{"Survey Footnote": "29"})),
                        dict(record, fields=dict(fields, **{"ZIP Code": "1234"}))):
                with self.assertRaises(ValueError):
                    a.check_record(bad, source, ["base"], 1, family, "012345", "MA")
            with self.assertRaises(ValueError):
                a.check_record(record, source, ["base"], 1, family, "012346", "MA")

    def test_family_specific_column(self):
        self.assertEqual(len(a.field_order("fire_citations")), 12)
        self.assertIn("Tag Version", a.field_order("fire_citations"))
        self.assertNotIn("Survey Footnote", a.field_order("fire_citations"))
        with self.assertRaises(ValueError):
            a.field_order("penalties")
