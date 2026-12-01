import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import build_regulatory_pages_bundle as m


class RegulatoryPagesBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.checkout = self.root / "checkout"
        self.restored = self.root / "restored"
        self.stage = self.root / "stage"
        self.manifest = self.root / "bundle.json"
        self.pin = self.root / "pin.json"
        self.receipt = self.root / "restore.json"
        self.pack = "fixture"
        raw = b'{"observations":[1,2]}\n'
        manifest = m.blob.a.encode({"shards":{"AA-0":{"bytes":len(raw),"sha256":m.blob.digest(raw)}}})
        self.patches = [
            patch.object(m.blob, "PACKS", {self.pack: (m.blob.digest(manifest), 2, "unused", "unused", 1)}),
            patch.object(m, "STATIC", {"product/index.html"}),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)
        p = self.restored / "web" / self.pack
        (p / "shards").mkdir(parents=True)
        (p / "manifest.json").write_bytes(manifest)
        (p / "shards/AA-0.json").write_bytes(raw)
        shutil.copytree(self.restored / "web", self.checkout / "web")
        (self.checkout / "product").mkdir()
        (self.checkout / "product/index.html").write_text("approved")
        idx = {"format_version":1,"domain":m.blob.DOMAIN,
               "scope":"overlapping source observations; not unique inspections, facilities or current compliance",
               "packs":{self.pack:{"archive":{"path":"fixture.zip","bytes":1,"sha256":"a"*64},
                                   "qualification":{"manifest_sha256":m.blob.digest(manifest),"source_observations":2,"shards":1,"summary":{}}}},
               "source_observations":2,"shards":1}
        b = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(b)
        rec = {"status":"PASS","release":m.blob.digest(b),"receipt_sha256":"b"*64,
               "source_observations":2,"shards":1,"public_promotion":False}
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore":rec}))

    def build(self):
        return m.build(self.restored,self.receipt,self.stage,self.manifest,self.checkout,self.pin)

    def test_exact_stage_and_origin(self):
        result = self.build()
        self.assertEqual(result["regulatory_files"],2)
        self.assertEqual(result["runtime_files"],3)
        self.assertEqual({r["path"] for r in result["files"] if r["origin"]=="verified-regulatory-blob"},
                         {"web/fixture/manifest.json","web/fixture/shards/AA-0.json"})
        self.assertFalse((self.stage/"regulatory-release-index.json").exists())
        self.assertEqual(m.verify(self.stage,self.manifest),result)
        (self.stage/"product/index.html").write_text("changed")
        with self.assertRaises(ValueError):
            m.verify(self.stage,self.manifest)

    def test_reject_mirror_drift(self):
        (self.checkout/"web/fixture/shards/AA-0.json").write_text("different")
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse(self.stage.exists())

    def test_reject_extra_restored_content(self):
        (self.restored/"private.sqlite3").write_bytes(b"private")
        with self.assertRaises(ValueError):
            self.build()
        self.assertFalse(self.stage.exists())

    def test_reject_receipt_mismatch(self):
        rec = json.loads(self.receipt.read_text())
        rec["receipt_sha256"]="c"*64
        self.receipt.write_bytes(m.blob.a.encode(rec))
        with self.assertRaises(ValueError):
            self.build()


if __name__ == "__main__":
    unittest.main()
