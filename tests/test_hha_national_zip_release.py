"""Release-level checks for a count-only CMS home health public sidecar."""
from hashlib import sha256
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]

class HomeHealthZIPReleaseTest(unittest.TestCase):
    def test_exact_edition_count_and_directory_coverage(self):
        payload=(ROOT/"web/home-health-service-zip-counts.json").read_bytes()
        self.assertEqual(len(payload),148300)
        self.assertEqual(sha256(payload).hexdigest(),"e69a8ed6b73825728a958a2d877f670aca62b4495faf0922d79649fa0bdf47db")
        pack=json.loads(payload)
        directory=(ROOT/"web/public-directory/home-health.json").read_bytes()
        self.assertEqual(sha256(directory).hexdigest(),pack["public_home_health_directory_sha256"])
        manifest=json.loads(directory)
        self.assertEqual(manifest["release"],pack["publisher_release"])
        rows=pack["records"]
        self.assertEqual(len(rows),12409)
        self.assertEqual(len(rows),pack["qualified_provider_count"])
        self.assertEqual(pack["unmatched_directory_count"],0)
        self.assertEqual(set(rows),{r["ccn"] for r in manifest["records"]})
        self.assertEqual(sum(rows.values()),581387)
        self.assertEqual(pack["qualified_distinct_provider_zip_rows"],pack["source_rows"])
        self.assertEqual(rows["027002"],1)
        self.assertTrue(all(re.fullmatch(r"[0-9A-Z]{6}",k) and type(v) is int and v>0 for k,v in rows.items()))
        self.assertEqual(set(pack),{"format_version","dataset","publisher_release","publisher_modified","source_sha256",
                                    "public_home_health_directory_sha256","source_rows","qualified_provider_count",
                                    "qualified_distinct_provider_zip_rows","unmatched_directory_count","records"})
