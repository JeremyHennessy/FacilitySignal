"""Exercise the manifest-pinned HHA witness, independently of the site or Azure."""
import hashlib
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from scripts import hha_browser_fixture as hha


def _row(ordinal, kind, ccn, linked, state="SD"):
    out = [None] * 30
    out[0], out[1], out[4], out[24], out[27] = ordinal, state, ccn, kind, linked
    return out


class HomeHealthBrowserFixture(unittest.TestCase):
    def setUp(self):
        self.paths = []
        self.rows = [_row(88133, "nonmemo_tag", "437019", True),
                     _row(88112, "unresolved_tag_kind", "437003", True),
                     _row(130155, "memo", None, False)]
        self._reset()

    def _reset(self):
        self.shard = json.dumps({"rows": self.rows}).encode()
        self.manifest = {"shards": {**{str(i): {} for i in range(54)},
                                    "SD": {"bytes": len(self.shard), "rows": len(self.rows),
                                           "sha256": hashlib.sha256(self.shard).hexdigest()}},
                         "summary": {"source_observations": 134770},
                         "source": {"fields": list(range(30))}}

    def _read(self, mutate=None):
        manifest = json.dumps(self.manifest).encode()

        def read(path):
            self.paths.append(path)
            if path == "manifest.json":
                return manifest
            self.assertEqual(path, "shards/SD.json")
            return self.shard if mutate is None else mutate(self.shard)

        with patch.object(hha, "HHA_MANIFEST", hashlib.sha256(manifest).hexdigest()):
            return hha.read_hha_browser_fixture(read)

    def test_exact_state_without_search(self):
        manifest, state, rows, *sel = self._read()
        self.assertEqual((state, rows, sel), ("SD", self.rows, self.rows))
        self.assertEqual(self.paths, ["manifest.json", "shards/SD.json"])

    def test_new_manifest_fails_before_reading_shard(self):
        with self.assertRaisesRegex(ValueError, "edition changed"):
            hha.read_hha_browser_fixture(lambda path: self.paths.append(path) or b"{}")
        self.assertEqual(self.paths, ["manifest.json"])

    def test_http_503_stays_a_failure(self):
        def unavailable(data):
            raise HTTPError("https://example.invalid", 503, "Unavailable", None, None)
        with self.assertRaises(HTTPError) as error:
            self._read(unavailable)
        self.assertEqual(error.exception.code, 503)
        self.assertEqual(self.paths, ["manifest.json", "shards/SD.json"])

    def test_corruption_fails_even_at_same_size(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            self._read(lambda b: b.replace(b"437019", b"437018"))

    def test_rejects_ambiguous_or_missing_ordinal(self):
        for duplicate in (True, False):
            with self.subTest(duplicate=duplicate):
                self.rows[-1][0] = 88112 if duplicate else 999
                self._reset()
                with self.assertRaisesRegex(ValueError, "missing or duplicated"):
                    self._read()

    def test_rejects_wrong_jurisdiction_with_valid_hash(self):
        self.rows[-1][1] = "ND"
        self._reset()
        with self.assertRaisesRegex(ValueError, "jurisdiction changed"):
            self._read()

    def test_rejects_changed_witness_class_with_valid_hash(self):
        self.rows[1][24] = "memo"
        self._reset()
        with self.assertRaisesRegex(ValueError, "required cases"):
            self._read()
