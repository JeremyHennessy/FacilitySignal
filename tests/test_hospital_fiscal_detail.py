"""Full-size synthetic source, immutable receipt, partition and rejection tests."""
import unittest
from unittest.mock import patch
from pathlib import Path
import sys

from scripts import hospital_fiscal_detail as fiscal

sys.path.insert(0, str(Path(__file__).parent))
try:
    from test_deliver_hospital_periods import Memory, fixture
finally:
    sys.path.pop(0)


class DetailMemory(Memory, fiscal.DetailStore):
    pass


class TestFiscalDetail(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = fiscal.scope()
        cls.original = fixture(cls.context)
        cls.parts = fiscal.select(cls.original, cls.context)

    def test_two_components(self):
        seen = set()
        reported = 0
        for name, raw in self.parts.items():
            validated = fiscal.validate(raw, name, self.context)
            reported += validated["reported"]
            self.assertNotIn(fiscal.HOLD.encode(), raw)
            self.assertNotIn(b'"checks"', raw)
            self.assertFalse(seen.intersection(validated["states"]))
            seen.update(validated["states"])
            for lines in validated["column_checks"].values():
                self.assertEqual(sum(lines.values()), 3561)
                self.assertGreater(lines["different"], 0)
                self.assertGreater(lines["partial"], 0)
        self.assertEqual((len(seen), reported), (21, 59579))
        self.assertEqual(seen, set(fiscal.hp.OTHER)-{fiscal.HOLD})

    def test_reject_wrong_period_amount_and_field(self):
        for name, raw in self.parts.items():
            for bad in ("period", "extra", "fraction", "unsafe", "amount", "short", "blank"):
                obj = fiscal.hp.decode(raw)
                row = obj["records"][0]
                if bad == "period":
                    row[0][-1] = "2026-12-14"
                elif bad == "extra":
                    obj["order"][-1] = fiscal.HOLD
                elif bad == "short":
                    row[1].pop()
                else:
                    row[1][0] = dict(fraction="3.25", unsafe="9007199254740992", amount="0", blank="")[bad]
                with self.assertRaises(ValueError, msg=bad):
                    fiscal.validate(fiscal.hp.encode(obj), name, self.context)

    def test_reuse_receipt_and_reject_tampering(self):
        store = Memory()
        store.writable = True
        proof, _ = fiscal.source.publish(store, self.context, self.original, "bootstrap-123-1", "a"*40)
        reader = Memory()
        reader.objects = store.objects
        with patch.object(fiscal.base, "RECEIPT", proof["receipt_sha256"]), \
             patch.object(fiscal.base, "PROJECTION", proof["projection_sha256"]), \
             patch.object(fiscal.base, "policy", return_value={"proofs":[None, proof]}):
            self.assertEqual(fiscal.parent(reader, self.context), self.parts)
            second = Memory()
            second.objects = store.objects
            second.objects[reader.reserved] += b"x"
            with self.assertRaises(ValueError):
                fiscal.parent(second, self.context)

    def test_private_immutable_delivery_and_independent_readback(self):
        def run(store, expected=None):
            return fiscal.deliver(store, self.parts, self.context, "bootstrap-123-1", "a"*40, expected)
        store = DetailMemory()
        store.writable = True
        proof = run(store)
        self.assertEqual((proof["new_objects"], proof["public_rows"], proof["publisher_downloads"]), (3, 0, 0))
        self.assertNotIn("records", str(proof))
        pins = proof["projection_sha256"], proof["receipt_sha256"]
        def read():
            fresh = DetailMemory()
            fresh.objects = store.objects.copy()
            return fresh
        self.assertEqual(run(read(), pins), dict(proof, new_objects=0))
        self.assertEqual(run(read()), dict(proof, new_objects=0))
        for bad in [(pins[0], "0"*64), ("f"*64, pins[1])]:
            with self.assertRaises(ValueError):
                run(read(), bad)
        for obj in (store.obj, store.reserved, store.complete, store.payload+"/extra.json"):
            reader = read()
            reader.objects[obj] = reader.objects.get(obj, b"")+b"x"
            with self.assertRaises(ValueError):
                run(reader, pins)
        reader = read()
        del reader.objects[store.complete]
        with self.assertRaises(ValueError):
            run(reader, pins)
        with self.assertRaises(ValueError):
            read().bind(fiscal.base.PROJECTION)
