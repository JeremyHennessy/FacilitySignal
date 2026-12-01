import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

from scripts import regulatory_blob_delivery as m


class MemoryStore:
    def __init__(self):
        self.data = {}
        self.writes = 0
        self.public = False
        self.bad_read = None

    def private(self):
        m.require(not self.public, "private container required")

    def exists(self, name):
        m.safe_name(name)
        return name in self.data

    def head(self, name):
        m.safe_name(name)
        raw = self.data[name]
        return {"bytes": len(raw), "etag": m.digest(raw)}

    def chunks(self, name, etag):
        m.require(self.head(name)["etag"] == etag, "conditional read")
        raw = self.data[name]
        if self.bad_read == name:
            raw = bytes([raw[0] ^ 1]) + raw[1:]
        yield raw

    def create(self, name, stream, size, kind):
        m.safe_name(name)
        m.require(name not in self.data, "create-only")
        raw = stream.read()
        m.require(len(raw) == size, "length")
        self.data[name] = raw
        self.writes += 1

    def list(self, prefix):
        m.safe_name(prefix, directory=True)
        for n in sorted(self.data):
            if n.startswith(prefix + "/"):
                yield {"name": n, **self.head(n), "folder": False}


class RegulatoryBlobTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.fixture = self.root / "fixture"
        self.fixture.mkdir()
        (self.fixture / "web").mkdir()
        self.pins = {}
        for name in m.PACKS:
            p = self.fixture / "web" / name
            p.mkdir()
            (p / "shards").mkdir()
            payload = m.a.encode({"fixture": name, "rows": [1, 2]})
            (p / "shards" / "AA-0.json").write_bytes(payload)
            raw = m.a.encode({"shards": {"AA-0": {"bytes": len(payload), "sha256": m.digest(payload)}}})
            (p / "manifest.json").write_bytes(raw)
            self.pins[name] = (m.digest(raw), 2, "unused", "unused", 1)
        self.patch = patch.object(m, "PACKS", self.pins)
        self.patch.start()
        self.addCleanup(self.patch.stop)

        def fixture_qualify(root, name):
            m.members_on_disk(root, name)
            return {"manifest_sha256": self.pins[name][0], "source_observations": 2,
                    "shards": 1, "summary": {"fixture_rows": 2}}
        self.qual = patch.object(m, "qualification", side_effect=fixture_qualify)
        self.qual.start()
        self.addCleanup(self.qual.stop)
        self.stage = self.root / "stage"
        self.index, self.release = m.build(self.fixture, self.stage)
        self.prefix = m.PREFIX + "/" + self.release
        self.store = MemoryStore()

    def publish(self, target="restored"):
        return m.publish(self.store, self.stage, self.index, self.release,
                         self.root / target, "bootstrap-123-1", "a" * 40)

    def test_publish_restore_replay_exact(self):
        first = self.publish()
        self.assertEqual(first["source_observations"], 8)
        self.assertEqual(first["shards"], 4)
        self.assertEqual(self.store.writes, 6)
        self.assertFalse(first["replayed_existing_release"])
        second = self.publish("replay")
        self.assertTrue(second["replayed_existing_release"])
        self.assertEqual(first["receipt_sha256"], second["receipt_sha256"])
        self.assertEqual(self.store.writes, 6)
        result = m.restore(self.store, self.release, self.root / "read-only")
        self.assertEqual(result["receipt_sha256"], first["receipt_sha256"])
        self.assertEqual(self.store.writes, 6)
        for name in self.pins:
            for rel in ("manifest.json", "shards/AA-0.json"):
                self.assertEqual((self.root / "read-only/web" / name / rel).read_bytes(),
                                 (self.fixture / "web" / name / rel).read_bytes())

    def test_partial_exact_recovery_and_conflicting_bytes(self):
        name = self.prefix + "/files/index.json"
        raw = (self.stage / "index.json").read_bytes()
        self.store.create(name, io.BytesIO(raw), len(raw), "application/json")
        self.publish()
        self.assertEqual(self.store.writes, 6)
        self.store = MemoryStore()
        self.store.data[name] = b"not exact"
        with self.assertRaises(ValueError):
            self.publish("conflict")
        self.assertNotIn(self.prefix + "/complete.json", self.store.data)
        self.assertEqual(self.store.data[name], b"not exact")

    def test_readback_corruption_blocks_receipt_and_restore(self):
        self.store.bad_read = self.prefix + "/files/index.json"
        with self.assertRaises(ValueError):
            self.publish()
        self.assertNotIn(self.prefix + "/complete.json", self.store.data)
        self.assertFalse((self.root / "restored").exists())
        self.store.bad_read = None
        self.publish("good")
        self.store.bad_read = self.prefix + "/files/cms-certification.zip"
        with self.assertRaises(ValueError):
            m.restore(self.store, self.release, self.root / "bad")
        self.assertFalse((self.root / "bad").exists())

    def test_privacy_and_storage_boundary(self):
        self.store.public = True
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.store.writes, 0)
        for name in (m.PREFIX + "/../complete.json", self.prefix + "/files/private.sqlite3",
                     self.prefix + "/files/../../x", "other/files/index.json",
                     self.prefix + "/files/other.zip"):
            with self.assertRaises(ValueError):
                m.safe_name(name)

    def test_unqualified_members_and_manifest(self):
        p = self.fixture / "web/cms-certification"
        (p / "private.sqlite3").write_bytes(b"private")
        with self.assertRaises(ValueError):
            m.members_on_disk(p, "cms-certification")
        (p / "private.sqlite3").unlink()
        (p / "shards/AA-0.json").write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            m.members_on_disk(p, "cms-certification")
        with self.assertRaises(ValueError):
            m.manifest_members(b'{}', "cms-certification")

    def test_zip_traversal_and_missing_receipt(self):
        z = self.root / "bad.zip"
        with zipfile.ZipFile(z, "w") as f:
            f.writestr("manifest.json", (self.fixture / "web/cms-certification/manifest.json").read_bytes())
            f.writestr("../private.json", b"private")
        with self.assertRaises(ValueError):
            m.unpack(z, "cms-certification", self.root / "bad-tree")
        self.assertFalse((self.root / "bad-tree").exists())
        with self.assertRaises(KeyError):
            m.restore(self.store, self.release, self.root / "not-complete")

    def test_summary_tampering_and_inventory(self):
        self.publish()
        self.store.data[self.prefix + "/files/extra.json"] = b"unexpected"
        with self.assertRaises(ValueError):
            m.restore(self.store, self.release, self.root / "unexpected")
        self.assertFalse((self.root / "unexpected").exists())
        idx = json.loads(json.dumps(self.index))
        idx["source_observations"] = 99
        with self.assertRaises(ValueError):
            m.validate_index(idx)


if __name__ == "__main__":
    unittest.main()
