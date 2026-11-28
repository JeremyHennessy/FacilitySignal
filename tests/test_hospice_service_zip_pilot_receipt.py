from hashlib import sha256
import json
from pathlib import Path
import unittest

from scripts import qualify_hospice_office_service_zip as q


class HospiceServiceZipReleaseTest(unittest.TestCase):
    def test_exact_count_only_and_provider_scope(self):
        root=Path(__file__).resolve().parents[1]
        raw=(root/"web/hospice-service-zip-pilot-receipt.json").read_bytes()
        digest="150a3d75c0b8947490b6a337451c7d012eb19336b7bdb8ac6162dbcecae19923"
        self.assertEqual(sha256(raw).hexdigest(),digest)
        self.assertIn(digest,(root/"web/pages.js").read_text())
        o=q.json_body(raw)
        self.assertEqual(set(o),{"format_version","dataset","publisher_release","publisher_modified",
            "public_hospice_directory_sha256","public_provider_ccn","main_office_state","publisher_filtered_rows",
            "distinct_observed_service_zip5_count","source_response_sha256","source_response_bytes",
            "raw_zip_values_retained","coverage_scope"})
        self.assertEqual((o["format_version"],o["dataset"],o["publisher_release"],o["publisher_modified"]),
                         (1,q.DATASET,q.RELEASE,q.MODIFIED))
        self.assertEqual((o["public_provider_ccn"],o["main_office_state"],o["public_hospice_directory_sha256"]),
                         (q.CCN,q.OFFICE_STATE,q.DIRECTORY_SHA))
        self.assertEqual((o["publisher_filtered_rows"],o["distinct_observed_service_zip5_count"],o["raw_zip_values_retained"]),
                         (q.EXPECTED_COUNT,q.EXPECTED_COUNT,0))
        self.assertEqual((o["source_response_sha256"],o["source_response_bytes"]),
                         ("4aee52672006f1f11e785ac82548af35f82884572290f22be84388cac2aba069",7883))
        q.verify_directory((root/"web/public-directory/hospice.json").read_bytes())
