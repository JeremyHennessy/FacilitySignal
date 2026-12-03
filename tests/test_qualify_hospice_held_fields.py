import unittest
from scripts import qualify_hospice_held_fields as q
class HeldFieldTests(unittest.TestCase):
    def test_exact_pin(self):self.assertEqual(q.pinned()["summary"]["stored_rows"],89041)
    def test_masks(self):
        self.assertEqual(q.ccn_shape("01A123"),"two_digits_letter_three_digits")
        self.assertEqual(q.ccn_shape("A12345"),"documented_additional_prefix_shape")
        self.assertEqual(q.mask("abc / 123"),"AAASPS999")
        self.assertNotIn("abc",q.mask("abc / 123"))
    def test_closed_type_candidates(self):
        self.assertEqual(q.survey_type("Follow Up"),"follow up")
        self.assertEqual(q.survey_type("private arbitrary text"),"unknown_literal")
    def test_generic_and_regulation_shapes(self):
        self.assertEqual(q.generic_shape("PRIVATE"),"bounded_single_line_text")
        self.assertEqual(q.generic_shape("text\nmore"),"control_or_multiline")
        self.assertEqual(q.cfr_shape("42 CFR 418.54(d)"),"bounded_cfr_text_shape")
        self.assertEqual(q.cfr_shape("PRIVATE arbitrary"),"unqualified_text_shape")
