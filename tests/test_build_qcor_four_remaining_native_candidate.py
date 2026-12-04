import tempfile
import unittest
from pathlib import Path
from scripts import build_qcor_four_remaining_native_candidate as m

class Lookup:
    def __init__(self, items):
        self.items = items
    def get(self, registry, ident):
        return self.items.get((registry, ident))

def item(o, st, code, directory=None):
    return {"record": [o, st, code], "directory_candidates": directory or []}

def row(o, ident, state="AL"):
    return [o, ident, "EVENT1", "2026-01-01", state, "qualified_postal_code",
            "Complaint", "recognized_literal", "J0043", "Standard", "recognized_literal", "nonmemo_tag", "nonmemo_tag"]

class NativeCandidateTests(unittest.TestCase):
    def test_exact_source_pins_and_type_mappings(self):
        for family, n, code in (("fqhc",880,"15"),("xray",753,"5"),("prtf",3467,"4"),("corf",1104,"10")):
            with self.subTest(family=family):
                pin, expected = m.proof(family)
                self.assertEqual(pin["source_observations"], n)
                self.assertEqual(expected["source_observations"], n)
                self.assertEqual(m.type_code(family), code)

    def test_each_type_and_long_xray_identity(self):
        for family, ident, code in (("fqhc","011001","15"),("xray","01X0000001","5"),
                                     ("prtf","011002","4"),("corf","011003","10")):
            r = row(2, ident)
            lookup = Lookup({("iqies",ident):item(20,"AL",code)})
            projected = m.project(family,[r],lookup,{"01":"AL"})
            self.assertEqual(projected[0][:13],r)
            self.assertEqual(projected[0][13:],["iqies_registry_candidate",20])
        with self.assertRaises(ValueError):
            m.project("xray",[row(2,"010001")],Lookup({}),{"01":"AL"})

    def test_rejections_preserve_source_rows(self):
        keys = ["011001","011002","011003","011004","011005","011006","021007","991008","011009"]
        rows = [row(i,k) for i,k in enumerate(keys,2)]
        rows.append(row(11,keys[-1],"WA"))
        lookup = Lookup({("iqies",keys[0]):item(1,"AL","15"),
                         ("iqies",keys[1]):item(2,"AL","4"),
                         ("iqies",keys[2]):item(3,"WA","15"),
                         ("qies",keys[3]):item(4,"AL","15"),
                         ("iqies",keys[3]):item(5,"AL","15"),
                         ("iqies",keys[5]):item(6,"AL","15",[["hospital","AL","same_state"]])})
        out = m.project("fqhc",rows,lookup,{"01":"AL","02":"AK"})
        self.assertEqual([r[13] for r in out],["iqies_registry_candidate","registry_type_mismatch",
            "registry_state_mismatch","qies_namespace_collision","no_iqies_candidate","registry_directory_context_conflict",
            "source_prefix_state_conflict","unqualified_source_prefix","conflicting_source_states","conflicting_source_states"])
        self.assertEqual([r[:13] for r in out],rows)
        self.assertTrue(all(r[14] is None for r in out[1:]))

    def test_roundtrip_and_tamper(self):
        rows = m.project("xray",[row(2,"01X0000001"),row(3,"01X0000002")],
                         Lookup({("iqies","01X0000001"):item(5,"AL","05")}),{"01":"AL"})
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)/"pack"
            meta = {"source_sha256":"a"*64,"publication_status":"CANDIDATE_NOT_APPROVED"}
            m.write_pack("xray",root,meta,rows)
            receipt = m.verify_pack("xray",root,meta,rows)
            self.assertEqual(receipt["summary"]["field_presence"]["registry_candidate_ordinal"],{"null":1,"retained":1})
            self.assertEqual(receipt["summary"]["original_projection_sha256"],m.archive.row_digest([r[:13] for r in rows]))
            self.assertFalse(receipt["public_promotion"])
            (root/"shards"/"AL-000.json").write_text("{}")
            with self.assertRaises(ValueError):
                m.verify_pack("xray",root,meta,rows)
