import unittest
from scripts.diagnose_cms_hospital_archive_render import disposition


class RenderBoundaryTests(unittest.TestCase):
    def test_official_read_only(self):
        self.assertEqual(disposition("https://data.cms.gov/provider-data/archived-data/hospitals","document","GET"),"same_origin_read")
        self.assertEqual(disposition("https://data.cms.gov/provider-data/static/js/main.js","script","GET"),"same_origin_read")
        self.assertEqual(disposition("https://data.cms.gov/provider-data/api/metadata","xhr","GET"),"same_origin_read")

    def test_source_payloads_and_other_origins_blocked(self):
        for path in ("/a.zip","/a.ZIP?x=1","/a.csv","/a.xlsx","/a.tar.gz"):
            self.assertEqual(disposition("https://data.cms.gov"+path,"xhr","GET"),"blocked_payload")
        self.assertEqual(disposition("https://example.org/a.js","script","GET"),"blocked_other_origin")
        self.assertEqual(disposition("https://data.cms.gov.example.org/a.js","script","GET"),"blocked_other_origin")
        self.assertEqual(disposition("https://data.cms.gov/a","xhr","POST"),"blocked_method")


if __name__ == "__main__":
    unittest.main()
