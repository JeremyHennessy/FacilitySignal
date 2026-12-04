import tempfile
import unittest
from pathlib import Path

from scripts import build_qcor_transplant_rhc_native_candidate as m


class Lookup:
    def __init__(self, items=None):
        self.items = items or {}
    def get(self, registry, key):
        return self.items.get((registry, key))


def item(ordinal, state, typ):
    return {"record": [ordinal, state, typ], "directory_candidates": []}


def row(ordinal, ident, state="AL"):
    return [ordinal, ident, "EVENT1", "2026-01-01", state, "qualified_postal_code",
            "Standard", "recognized_literal", "J0043", "Standard", "recognized_literal", "nonmemo_tag", "nonmemo_tag"]


class NativeCandidateTests(unittest.TestCase):
    def test_receipts_and_type(self):
        for family, count in (("transplant", 6634), ("rhc", 16481)):
            rec, q = m.proof(family)
            self.assertEqual(rec["summary"]["stored_rows"], count)
            self.assertEqual(q["source_observations"], count)
            self.assertFalse(rec["public_promotion"])
        self.assertEqual(m.rhc_type(), "9")

    def test_rhc_exact_match_and_rejections(self):
        keys = ["013801", "013802", "013803", "013804", "013805", "013806"]
        rows = [row(i, ident) for i, ident in enumerate(keys, 2)]
        lookup = Lookup({("iqies", keys[0]): item(11, "AL", "09"), ("iqies", keys[1]): item(12, "AL", "8"),
                         ("iqies", keys[2]): item(13, "WA", "9"), ("qies", keys[3]): item(14, "AL", "9"),
                         ("iqies", keys[3]): item(15, "AL", "9"), ("iqies", keys[5]): item(16, "AL", "9")})
        rows.append(row(8, keys[5], "WA"))
        projected = m.project("rhc", rows, lookup, {"01": "AL"})
        self.assertEqual([r[13] for r in projected], ["iqies_rhc_registry_candidate", "registry_type_mismatch",
            "registry_state_mismatch", "qies_namespace_collision", "no_iqies_candidate",
            "conflicting_source_states", "conflicting_source_states"])
        self.assertEqual(projected[0][14], 11)
        self.assertTrue(all(r[14] is None for r in projected[1:]))

    def test_prefix_and_transplant_namespace(self):
        rows = [row(2, "019801"), row(3, "013801"), row(4, "029801"), row(5, "A09801")]
        # Even an exact registry row cannot create an inferred transplant host.
        lookup = Lookup({("iqies", "019801"): item(11, "AL", "9")})
        out = m.project("transplant", rows, lookup, {"01": "AL", "02": "AK"})
        self.assertEqual([r[13] for r in out], ["transplant_program_crosswalk_required", "unqualified_transplant_series",
                                             "source_prefix_state_conflict", "unqualified_source_prefix"])
        self.assertTrue(all(r[14] is None for r in out))

    def test_pack_full_roundtrip_and_tamper(self):
        rows = m.project("rhc", [row(2, "013801"), row(3, "013802")],
                         Lookup({("iqies", "013801"): item(11, "AL", "9")}), {"01": "AL"})
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "pack"
            meta = {"source_sha256": "a" * 64, "publication_status": "CANDIDATE_NOT_APPROVED"}
            m.write_pack("rhc", root, meta, rows)
            receipt = m.verify_pack("rhc", root, meta, rows)
            self.assertEqual(receipt["source_observations"], 2)
            self.assertEqual(receipt["summary"]["field_presence"]["registry_candidate_ordinal"], {"retained": 1, "null": 1})
            self.assertFalse(receipt["public_promotion"])
            self.assertEqual(receipt["summary"]["original_projection_sha256"], m.archive.row_digest([r[:13] for r in rows]))
            (root / "shards" / "AL-000.json").write_text("{}")
            with self.assertRaises(ValueError):
                m.verify_pack("rhc", root, meta, rows)

    def test_transplant_candidate_rejected(self):
        bad = [row(2, "019801") + ["iqies_rhc_registry_candidate", 11]]
        with self.assertRaises(ValueError):
            m.summarize("transplant", bad, 1)


if __name__ == "__main__":
    unittest.main()
