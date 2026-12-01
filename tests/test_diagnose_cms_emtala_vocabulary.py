import unittest
from scripts import diagnose_cms_emtala_vocabulary as d


class VocabularyDiagnosticTests(unittest.TestCase):
    def row(self, **fields):
        values = [None] * len(d.source.HEADER)
        values[0] = "123456"
        for name, value in fields.items():
            values[d.FIELDS[name][0]] = value
        return tuple(values)

    def test_aggregate_only_exact_membership_and_joint_failures(self):
        vocab = {3: {"Complaint"}, 4: {"A2400"}, 6: {"Standard"}, 8: {"Short Term"}}
        good = self.row(survey_type="Complaint", deficiency_tag="a2400", tag_type="Standard", hospital_subtype="Short Term")
        unknown = self.row(survey_type="Complaint", deficiency_tag="A2411", tag_type="unqualified value", hospital_subtype="")
        result = d.diagnose([good, unknown], vocab, 2)
        self.assertEqual(result["source_rows"], 2)
        self.assertEqual(result["field_membership"]["deficiency_tag"]["unknown_nonblank"], 1)
        self.assertEqual(result["field_membership"]["deficiency_tag"]["tag_grammar_match"], 2)
        self.assertEqual(result["joint_vocab_failure_counts"], {"all_four_known": 1, "deficiency_tag+tag_type+hospital_subtype": 1})
        self.assertNotIn("unqualified value", str(result))
        self.assertNotIn("A2411", str(result))
        self.assertFalse(result["publication_qualification"])

    def test_invalid_and_known_blank_distinct(self):
        v = {3: {""}, 4: {""}, 6: {""}, 8: {""}}
        row = self.row(survey_type="x" * 151)
        out = d.diagnose([row], v, 1)
        self.assertEqual(out["field_membership"]["survey_type"]["invalid"], 1)
        self.assertEqual(out["field_membership"]["deficiency_tag"]["known_blank"], 1)
        self.assertEqual(out["joint_vocab_failure_counts"], {"survey_type": 1})

    def test_exact_row_count_and_shape(self):
        v = {3: {""}, 4: {""}, 6: {""}, 8: {""}}
        with self.assertRaises(ValueError):
            d.diagnose([self.row()], v, 2)
        with self.assertRaises(ValueError):
            d.diagnose([("short",)], v, 1)


if __name__ == "__main__":
    unittest.main()
