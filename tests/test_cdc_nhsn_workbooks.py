import hashlib
import io
import json
import tempfile
import unittest
import urllib.error
from pathlib import Path
from openpyxl import Workbook
from scripts.qualify_cdc_nhsn_workbooks import profile, run, LIMIT

class TestCDCWorkbooks(unittest.TestCase):
    def setUp(self):
        w = Workbook()
        w.active.append(["state", "ratio"])
        w.active.append(["AA", 0])
        w.active.append(["BB", "suppressed"])
        f = io.BytesIO()
        w.save(f)
        self.data = f.getvalue()
        self.digest = hashlib.sha512(self.data).hexdigest()

    def test_profile(self):
        p = profile(self.data, self.digest)
        self.assertEqual(p["sheets"][0]["nonempty_rows"], 3)
        self.assertEqual(p["sheets"][0]["cell_types"]["n"], 1)
        self.assertEqual(p["retained_source_rows"], 0)

    def test_wrong_digest(self):
        with self.assertRaisesRegex(ValueError, "publisher_sha512_mismatch"):
            profile(self.data, "0"*128)

    def test_limit(self):
        with self.assertRaisesRegex(ValueError, "download_size"):
            profile(b"x"*(LIMIT+1), self.digest)

    def test_denial_defers_other_requests(self):
        calls = []
        def denied(url):
            calls.append(url)
            raise urllib.error.HTTPError(url, 403, "denied", {}, None)
        m = {"source_id":"FS-044", "reporting_year":2024, "publication_date":"2026-07-15",
             "files":[{"id":i, "metric":"SIR", "setting":"acute", "url":"https://example.invalid/"+str(i), "sha512":self.digest} for i in range(2)]}
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)/"audit.json"
            self.assertFalse(run(m, out, denied, lambda _:None))
            r=json.loads(out.read_text())
            self.assertEqual([x["status"] for x in r["results"]], ["FAIL","deferred_same_host"])
            self.assertEqual(len(calls), 1)
