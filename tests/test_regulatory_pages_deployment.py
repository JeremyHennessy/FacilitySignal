import json
import tempfile
import unittest
from pathlib import Path

from scripts import regulatory_pages_deployment as d


class PreparedDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"runtime"
        self.root.mkdir()
        self.manifest=Path(self.temp.name)/"manifest.json"
        (self.root/"index.html").write_text("approved")
        record=d.bundle.record(self.root/"index.html","index.html")
        self.manifest.write_bytes(d.bundle.blob.a.encode({
            "format_version":1,"status":"STAGED_BLOB_REGULATORY_CANDIDATE",
            "release":"a"*64,"receipt_sha256":"b"*64,"source_observations":2,
            "runtime_files":1,"regulatory_files":0,"runtime_bytes":record["bytes"],
            "files":[{**record,"origin":"approved-checkout"}],"public_promotion":False,"azure_writes":0
        }))

    def test_marker_exact_scope_and_lineage(self):
        marker,h=d.prepare(self.root,self.manifest,"c"*40,"123","1")
        self.assertEqual(d.verify_prepared(self.root,self.manifest,h),marker)
        self.assertEqual(marker["runtime_manifest_sha256"],d.sha(self.manifest))
        self.assertNotIn("payload_prefix",marker)
        self.assertNotIn("azure",json.dumps(marker).lower())
        with self.assertRaises((FileExistsError,ValueError)):
            d.prepare(self.root,self.manifest,"c"*40,"123","1")
        (self.root/"private.sqlite3").write_bytes(b"private")
        with self.assertRaises(ValueError):
            d.verify_prepared(self.root,self.manifest,h)

    def test_reject_modified_bytes(self):
        _,h=d.prepare(self.root,self.manifest,"c"*40,"123","1")
        (self.root/"index.html").write_text("changed")
        with self.assertRaises(ValueError):
            d.verify_prepared(self.root,self.manifest,h)
        with self.assertRaises(ValueError):
            d.verify_prepared(self.root,self.manifest,"d"*64)

    def test_reject_wrong_lineage(self):
        with self.assertRaises(ValueError):
            d.prepare(self.root,self.manifest,"bad","123","1")
        self.assertFalse((self.root/d.MARKER).exists())


if __name__=="__main__":
    unittest.main()
