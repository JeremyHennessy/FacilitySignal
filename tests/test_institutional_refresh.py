"""Private replay checks. Synthetic rows only. No publisher or storage access."""
import io
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from scripts import institutional_refresh as r
from scripts import deliver_institutional_refresh as delivery
from test_deliver_hospital_periods import Memory


class Store(Memory):
    bind = delivery.Store.bind


BIN, LOT = "1234567", "1000100001"
KEY = BIN + "/" + LOT


class TestRefresh(unittest.TestCase):
    def test_no_address_fallback(self):
        for sid in r.TARGETS:
            row = dict(bin=BIN, bbl=LOT, bin_number=BIN, borough="MANHATTAN", block="10", lot="1")
            self.assertEqual(r.select(sid, row, {KEY:{}}, {BIN:KEY}), KEY, sid)
            row.update(bbl="1000100002", lot="2")
            if sid != "FS-191":
                self.assertFalse(r.select(sid, row, {KEY:{}}, {BIN:KEY}))
            if sid in ("FS-191","FS-192"):
                self.assertFalse(r.select(sid, row, {KEY:{}}, {}))

    def test_scope_and_pages(self):
        for sid in r.TARGETS:
            rule = r.rules()[sid]
            path = r.request(sid,rule,[BIN],0)
            self.assertIn(rule["dataset"], path)
            self.assertIn(BIN, path)
            for bad in ([], [dict(source_row="row-1",bin="1234568",bin_number="1234568")],
                        [dict(source_row="row-1",bin=BIN,ownername="held")],
                        [dict(source_row="row-1",**{r.p.nyc.KEY.get(sid,"bin"):BIN})]*2):
                with self.assertRaises(ValueError):
                    list(r.stream(sid,rule,{KEY:{}},lambda *_:r.w.encode(bad)))

    def test_replay(self):
        fields = {**r.review.projection.HEADERS, **r.review.history.HEADERS}
        rules = r.rules()
        doc = dict(properties={KEY:{"FS-188":[["original"]]}},
                   summary=dict(records={},verified_building_lots=1),
                   columns={},sources={})
        fixtures = {}
        for sid in r.TARGETS:
            rule = rules[sid]
            doc["columns"][sid] = ["row",*fields[sid]]
            doc["sources"][sid] = dict(dataset=rule["dataset"],rows_updated_utc="2020-01-01T00:00:00+00:00")
            data = dict(bin=BIN,bin_number=BIN,bbl=LOT,borough="MANHATTAN",block="10",lot="1",
                        requestid="123",applicationid="A",system_id="12",job_filing_number="B",
                        sequence_number="1",device_number="private",boiler_id="private")
            fixtures[r.request(sid,rule,[BIN],0)] = r.w.encode([dict(source_row="row-1",
                **{k:v for k,v in data.items() if k in rule["selected"]})])
        def describe(sid):
            return dict(dataset=rules[sid]["dataset"],rowsUpdatedAt=1800000000)
        encoded = r.w.encode(doc)
        with patch.object(r.gate,"validate",side_effect=r.w.decode), patch.object(r,"check_view"), \
             patch.object(r.w.city,"describe",side_effect=describe), patch.object(r.p.nyc,"describe",side_effect=describe), \
             patch.object(r.w.city,"download",side_effect=lambda path,limit:fixtures[path]):
            raw = r.build_archive(encoded)
            linked, summary = r.reconcile(raw,encoded)
            self.assertEqual(summary["census"]["records"],dict.fromkeys(r.TARGETS,1))
            self.assertNotIn(b"private",linked)
            self.assertIn(b"original",linked)
            f = io.BytesIO(raw)
            with ZipFile(f,"a") as z:
                z.writestr("unapproved",b"extra")
            with self.assertRaises(ValueError):
                r.reconcile(f.getvalue(),encoded)
            store=Store()
            store.cohort=encoded
            store.writable=True
            proof,writes=delivery.publish(store,raw,"bootstrap-123-1","a"*40)
            self.assertEqual(writes,3)
            store.writable=False
            self.assertEqual(delivery.verify(store,proof["receipt_sha256"]),proof)
            store.objects[store.reserved]+=b" "
            with self.assertRaises(ValueError):
                delivery.verify(store,proof["receipt_sha256"])

    def test_edition_clock_and_definition(self):
        for sid in r.TARGETS:
            rule = r.rules()[sid]
            with self.assertRaises(ValueError):
                r.check_view(sid, dict(source=sid,dataset="wrong",rowsUpdatedAt=0), rule, {})
