"""Regression checks for public-only HHA hosted diagnostics."""
import unittest

from hha_browser_fixture import national_hha_request_failures


class TestNationalHhaRequestFailures(unittest.TestCase):
    base = "https://example.org/FacilitySignal/product/"
    root = "https://example.org/FacilitySignal/web/cms-qcor-hha-factual/"

    def test_reports_only_admitted_public_paths_without_query_or_body(self):
        rows = [
            {"path": self.root + "shards/AL.json?v=token", "status": 503, "body": "not collected"},
            {"path": self.root + "manifest.json?key=secret", "failure": "net::ERR_TIMED_OUT"},
            {"path": self.root + "shards/AK.json", "failure": "sensitive exception text"},
            {"path": self.root + "shards/XY.json", "status": 503},
            {"path": self.root + "shards/AL.json", "status": 304},
            {"path": self.root.replace("example.org", "other.org") + "shards/AL.json", "status": 503},
            {"path": self.root.replace("FacilitySignal", "Other") + "shards/AL.json", "status": 503},
            {"path": self.root + "shards/../manifest.json", "status": 503},
            {"path": self.root + "private.json", "status": 503},
        ]
        self.assertEqual(national_hha_request_failures(rows, self.base, ["AK", "AL"]), [
            {"path": "shards/AL.json", "status": 503},
            {"path": "manifest.json", "failure": "net::ERR_TIMED_OUT"},
            {"path": "shards/AK.json", "failure": "request_failed"},
        ])

    def test_bounds_to_latest_twenty(self):
        rows = [{"path": self.root + "manifest.json", "status": 400 + i} for i in range(30)]
        out = national_hha_request_failures(rows, self.base, [])
        self.assertEqual([r["status"] for r in out], list(range(410, 430)))


if __name__ == "__main__":
    unittest.main()
