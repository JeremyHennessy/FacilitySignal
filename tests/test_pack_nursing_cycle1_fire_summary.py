from collections import Counter
from hashlib import sha256
import json
import unittest

from test_nursing_cycle1_fire_summary import A, B, C, build
from scripts import pack_nursing_cycle1_fire_summary as p


class NursingCycleOneFirePackTest(unittest.TestCase):
    def test_exact_output_only_existing_public_key_and_one_token(self):
        raw, directory, admission, pins = build()
        counts = {"blank": 1, "reported_zero": 1, "reported_positive": 1}
        packed = p.build_addendum(raw, directory, admission, pins=pins, states=counts)
        obj = json.loads(packed)
        self.assertEqual(set(obj), {"format_version","dataset","release","processing_date","cycle",
                                   "field","source_sha256","public_nursing_sha256","records"})
        self.assertEqual(obj["records"], {A[0]: 0, B[0]: 4, C[0]: None})
        self.assertEqual(packed, (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode("ascii"))
        self.assertEqual(obj["source_sha256"], sha256(raw).hexdigest())
        self.assertEqual(obj["public_nursing_sha256"], sha256(directory).hexdigest())

    def test_cycle1_totals_and_exact_current_source_guards_precede_release(self):
        raw, directory, admission, pins = build()
        with self.assertRaisesRegex(ValueError,"cycle-1 count-state totals"):
            p.build_addendum(raw,directory,admission,pins=pins)
        with self.assertRaisesRegex(ValueError,"Publisher CSV digest"):
            p.build_addendum(raw+b"x",directory,admission,pins=pins)
        admission["after"]["released"]="2026-12-02"
        with self.assertRaisesRegex(ValueError,"Edition/count hold"):
            p.build_addendum(raw,directory,admission,pins=pins)

    def test_production_payload_is_exact_existing_public_cohort(self):
        root = p.q.ROOT
        raw = (root/"web/nursing-cycle1-fire-summary.json").read_bytes()
        pin = "7013f208cc98eee164bb67e52b53289012a8a9b004407fda88c5ced255dca5d8"
        self.assertEqual((len(raw),sha256(raw).hexdigest()),(163661,pin))
        self.assertIn(f'const nursingCycleFirePin="{pin}";',(root/"web/pages.js").read_text())
        data = json.loads(raw,object_pairs_hook=p.q.exact_json_keys)
        records=data.pop("records")
        self.assertEqual(data,{"format_version":1,"dataset":p.q.DATASET,"release":p.q.RELEASE,
            "processing_date":p.q.PROCESSING,"cycle":1,"field":p.q.FIELD,
            "source_sha256":p.q.SOURCE_SHA,"public_nursing_sha256":p.q.DIRECTORY_SHA})
        expected=p.q.directory_ids((root/"web/public-directory/nursing.json").read_bytes(),p.q.EXACT)
        self.assertEqual(set(records),set(expected))
        self.assertTrue(all(v is None or type(v) is int and v>=0 for v in records.values()))
        self.assertEqual(Counter("blank" if v is None else "reported_zero" if v==0 else "reported_positive" for v in records.values()),p.C1_STATES)
