"""In-memory delivery/readback contract tests; no real storage or publisher calls."""
import hashlib
import json
import unittest
from unittest.mock import Mock

from scripts import deliver_snf_contract_labor as d
from scripts import qualify_snf_contract_labor_projection as q


class MemoryStore:
    def __init__(self):
        self.objects = {}
        self.writes = []
        self.is_private = True

    def private(self):
        if not self.is_private:
            raise ValueError("public container")

    def exists(self, name):
        return name in self.objects

    def head(self, name):
        data = self.objects[name]
        return {"bytes": len(data), "etag": hashlib.sha256(data).hexdigest()}

    def chunks(self, name, etag):
        if self.head(name)["etag"] != etag:
            raise ValueError("ETag changed")
        yield self.objects[name]

    def create(self, name, stream, size, kind):
        d.safe(name)
        if name in self.objects:
            raise ValueError("overwrite")
        data = stream.read()
        if len(data) != size:
            raise ValueError("size")
        self.objects[name] = data
        self.writes.append(name)
        return self.head(name)["etag"]

    def list(self, prefix):
        for name in self.objects:
            if name.startswith(prefix + "/"):
                yield {"name": name, **self.head(name), "folder": False}


class FinancialDeliveryTest(unittest.TestCase):
    def setUp(self):
        r = {"report_key": "10", "ccn": "010001", "state": "AL",
             "period_begin": "2023-01-01", "period_end": "2023-12-31"}
        self.capacity = {"form": "snf", "records": [r]}
        self.raw = (json.dumps({"version": 1, "form": "snf", "scope": q.SCOPE,
                                "records": [{**r, "contract_labor_usd": 42}]},
                               sort_keys=True, separators=(",", ":")) + "\n").encode()
        self.pin = {"projection_bytes": len(self.raw),
                    "projection_sha256": hashlib.sha256(self.raw).hexdigest(),
                    "source_sha256": "a" * 64, "capacity_sha256": "b" * 64,
                    "publisher_version": "fixture", "reports": 1,
                    "counts": {"equal_positive_integer": 1}}
        self.store = MemoryStore()
        self.materialize = Mock(return_value=self.raw)

    def deliver(self):
        return d.deliver(self.store, self.pin, self.capacity, self.materialize,
                         "bootstrap-123-1", "a" * 40)

    def test_new_delivery_fresh_readback_and_idempotent_reuse(self):
        result = self.deliver()
        self.assertEqual(self.store.writes, [d.OBJECT, d.COMPLETE])
        self.assertEqual(result["publisher_downloads"], 1)
        self.assertEqual(result["new_objects"], 2)
        read = d.readback(self.store, self.pin, self.capacity, result["receipt_sha256"])
        self.assertFalse(read["public_serving"])
        self.assertEqual(read["files"], result["files"])
        self.assertEqual(self.deliver()["new_objects"], 0)
        self.materialize.assert_called_once()

    def test_partial_payload_reused_only_if_exact(self):
        self.store.objects[d.OBJECT] = self.raw
        self.assertEqual(self.deliver()["publisher_downloads"], 0)
        self.assertEqual(self.store.writes, [d.COMPLETE])
        self.materialize.assert_not_called()

    def test_drift_fails_closed_without_overwrite_or_retrieval(self):
        self.store.objects[d.OBJECT] = self.raw + b" "
        with self.assertRaises(ValueError):
            self.deliver()
        self.assertEqual(self.store.writes, [])
        self.materialize.assert_not_called()

    def test_readback_rejects_changed_receipt_and_unexpected_inventory(self):
        result = self.deliver()
        self.store.objects[d.PAYLOAD + "/unexpected.json"] = b"extra"
        with self.assertRaises(ValueError):
            d.readback(self.store, self.pin, self.capacity, result["receipt_sha256"])
        del self.store.objects[d.PAYLOAD + "/unexpected.json"]
        with self.assertRaises(ValueError):
            d.readback(self.store, self.pin, self.capacity, "0" * 64)

    def test_public_container_and_foreign_names_refused(self):
        self.store.is_private = False
        with self.assertRaises(ValueError):
            self.deliver()
        self.materialize.assert_not_called()
        for name in (d.PAYLOAD, d.OBJECT + ".bak", "CMS Facility Demo/pointers/national-current.json"):
            with self.assertRaises(ValueError):
                d.safe(name)
