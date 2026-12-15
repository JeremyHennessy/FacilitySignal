import unittest
from scripts import water_history_admission as admission


class Admission(unittest.TestCase):
    def test_inventory(self):
        files = admission.files()
        self.assertEqual(len(files), 12)
        policy = admission.rules()
        self.assertEqual(sum(i["rows"] for i in policy["FS-184"]["months"].values()), 224713)
        self.assertFalse(any("2026-09" in x["path"] for x in files))
        valid = dict(files=files, water_history=admission.PIN)
        self.assertTrue(admission.check_manifest(valid, required=True))
        for bad in [files[:-1], files + [files[0]], [dict(files[0], bytes=1), *files[1:]],
                    files + [dict(files[0], path="web/water-history/raw.json", origin="approved-checkout")]]:
            self.assertRaises(ValueError, admission.check_manifest, dict(valid, files=bad))
        self.assertFalse(admission.check_manifest(dict(files=[])))
        self.assertRaises(ValueError, admission.check_manifest, dict(files=[]), True)

    def test_refuse_unverified_counts(self):
        self.assertRaises(ValueError, admission.aggregate, dict(water_by_onset={}, area={}, etiology_status={}))
