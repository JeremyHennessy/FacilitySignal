import unittest
from scripts.probe_fda_mqsa_action_index import qualify

FIXTURE = b'''<h2>Mammography Facilities with Revoked MQSA Certificates</h2>
<a href="/revoked">Revocation</a><h2>Safety Notifications</h2>
<a href="https://archive.example/old">Archived safety item</a>
<h2>Mammography Facility Adverse Event and Action Reports</h2>
<h3>2024</h3><a href="/report">Mammography Facility Adverse Event and Action Report - Example</a>
<a href="/2023">2023 Mammography Facility Adverse Event and Action Reports</a>
<h2>Other</h2><a href="/unrelated">Other link</a>'''

class MQSAIndexTests(unittest.TestCase):
    def test_grains(self):
        p = qualify(FIXTURE)
        self.assertEqual(p["section_link_occurrences"], {"revocation_index": 1, "safety_notification_index": 1, "action_index": 2})
        self.assertEqual(p["action_link_types"]["individual_report_links"], 1)
        self.assertEqual(p["action_link_types"]["annual_collection_links"], 1)
        self.assertEqual(p["external_link_occurrences"], 1)
        self.assertEqual(p["linked_reports_requested"], 0)
        self.assertEqual(p["retained_source_rows"], 0)
    def test_missing_section(self):
        with self.assertRaisesRegex(ValueError, "section_contract"):
            qualify(FIXTURE.replace(b"Safety Notifications", b"Changed heading"))
    def test_duplicate_section(self):
        with self.assertRaisesRegex(ValueError, "duplicate_section"):
            qualify(FIXTURE + b"<h2>Safety Notifications</h2>")
    def test_missing_annual_collection(self):
        with self.assertRaisesRegex(ValueError, "action_grain_contract"):
            qualify(FIXTURE.replace(b"2023 Mammography Facility Adverse Event and Action Reports", b"Unknown collection"))
    def test_byte_bound(self):
        with self.assertRaisesRegex(ValueError, "byte_bound"):
            qualify(b"x" * 2000001)

if __name__ == "__main__":
    unittest.main()
