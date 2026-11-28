from hashlib import sha256
import json
from unittest import TestCase

from test_national_hospice_service_zips import ZIPS, make
from scripts import pack_national_hospice_zip_counts as p


class NationalHospiceCountPackTest(TestCase):
    def data(self):
        raw, directory, proof, admission, pins = make(
            rows=ZIPS+[["CA","001501","12345"],["NY","009999","00123"]])
        expected={**p.COUNTS,"source_rows":98,"public_directory_clean_matched_providers":2,
                  "public_directory_clean_provider_unique_zip_rows":97,"public_directory_never_seen":4}
        return raw,directory,proof,admission,pins,expected

    def test_closed_count_only_candidate(self):
        raw,d,prior,a,pins,expected=self.data()
        digest=sha256(raw).hexdigest()
        result=p.build(raw,d,prior,a["before"],a["after"],pins=pins,body_sha=digest,expected=expected)
        obj=json.loads(result)
        self.assertEqual(obj["records"],{"001500":96,"001501":1})
        self.assertEqual(obj["unmatched_directory_count"],4)
        self.assertEqual((obj["qualified_provider_count"],obj["qualified_distinct_provider_zip_rows"]),(2,97))
        self.assertEqual(result,(json.dumps(obj,sort_keys=True,separators=(",",":"))+chr(10)).encode("ascii"))
        self.assertNotIn(b"12345",result)

    def test_known_source_body_and_cohort_checks_precede_release(self):
        raw,d,prior,a,pins,expected=self.data()
        with self.assertRaisesRegex(ValueError,"digest drift"):
            p.build(raw,d,prior,a["before"],a["after"],pins=pins)
        with self.assertRaisesRegex(ValueError,"cohort replay drift"):
            p.build(raw,d,prior,a["before"],a["after"],pins=pins,body_sha=sha256(raw).hexdigest())
        modified={**a["after"],"release":"2026-12-03"}
        with self.assertRaisesRegex(ValueError,"Edition or metadata drift"):
            p.build(raw,d,prior,a["before"],modified,pins=pins,body_sha=sha256(raw).hexdigest(),expected=expected)
