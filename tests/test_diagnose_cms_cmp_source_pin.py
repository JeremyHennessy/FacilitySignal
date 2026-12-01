import unittest
from unittest.mock import patch
from scripts import diagnose_cms_cmp_source_pin as d

class PinDiagnosticTests(unittest.TestCase):
    def test_digest_drift_not_public_clearance(self):
        with patch.object(d.archive.structural,"qualify",return_value={
            "notice_index_rows":28,"action_date_mentions":29,"multi_action_date_rows":1,
            "under_review_marker_rows":1,"action_date_mentions_by_year":{},"effective_date_rows_by_year":{}}), patch.object(d.archive,"parse",return_value=[("private-fixture",)]):
            r=d.inspect(b"changed page")
        self.assertFalse(r["prior_digest_matches"])
        self.assertFalse(r["prior_edition_marker_present"])
        self.assertTrue(r["reference_contract_pass"])
        self.assertNotIn("private-fixture",str(r))
        self.assertEqual(r["retained_rows"],0)
        self.assertFalse(r["public_promotion"])
    def test_reason_is_allowlisted_not_exception_text(self):
        structural={"notice_index_rows":28,"action_date_mentions":29,"multi_action_date_rows":1,"under_review_marker_rows":1,"action_date_mentions_by_year":{},"effective_date_rows_by_year":{}}
        for message,expected in (("notice anchor date","anchor_date"),("secret fixture value","structural_or_other_guard")):
            with patch.object(d.archive.structural,"qualify",return_value=structural),patch.object(d.archive,"parse",side_effect=ValueError(message)):
                result=d.inspect(b"fixture")
            self.assertEqual(result["reference_stop_reason"],expected)
            self.assertFalse(result["reference_contract_pass"])
            self.assertNotIn("secret fixture value",str(result))
    def test_reference_shape_classes_do_not_emit_urls(self):
        raw=b'<table><tr><th>Date Action Taken</th><th>Hospital Name</th><th>Effective Date</th></tr><tr><td><a href="/files/document/example.pdf?fixture=private">2025-01-02 (PDF)</a></td><td>Fixture Hospital</td><td>2024-01-01</td></tr></table>'
        s=d.reference_shapes(raw)
        self.assertEqual(s["failed_existing_guard"],1)
        self.assertEqual(s["nonexclusive_failure_flags"],{"query_present":1})
        self.assertNotIn("private",str(s))
    def test_extensionless_route_scope(self):
        self.assertEqual(d.extensionless_document_url("/files/document/example-notice"),"https://www.cms.gov/files/document/example-notice")
        for href in ("https://example.test/files/document/example","/files/document/example.pdf","/files/document/a%2fb","/files/document/example?token=secret"):
            self.assertIsNone(d.extensionless_document_url(href))
        self.assertEqual(d.verify_extensionless_heads(b"changed")["head_requests"],0)
    def test_invalid_reference_is_not_accepted(self):
        r=d.inspect(b"not a report")
        self.assertFalse(r["reference_contract_pass"])
        self.assertFalse(r["public_promotion"])

if __name__=="__main__":unittest.main()
