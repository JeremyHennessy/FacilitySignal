import csv
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from scripts import audit_nursing_original_exports as nursing
from scripts import audit_qcor_public_private_boundaries as qcor


class SourceBoundaryTests(unittest.TestCase):
    def test_indicator_csv_retains_positions_and_rejects_scope_or_literal_drift(self):
        scope = dict(ccn="000123", criteria={"Complaint Deficiency": "Y"})
        expected = [["2", "54", "2", "Y", "Y", "N", "N", "N"]]
        header = [*scope, "canonical_position", "source_ordinal", *nursing.FIELDS]
        row = ["000123", '{"Complaint Deficiency":"Y"}', *expected[0]]

        def export(*rows):
            out = io.StringIO(newline="")
            csv.writer(out).writerows(rows)
            return dict(scope=scope, publication_authorized=False,
                        row_count=1, csv_bytes=out.getvalue().encode())

        nursing.check_export(export(header, row), scope, expected)
        for bad in (export(header), export(header, row, row), export(header + ["address"], row),
                    export(header, ["123", *row[1:]]), export(header, row[:-1]),
                    export(header, row[:2]+["1", "54"]+row[4:]),
                    export(header, row[:-1]+["Y"]), dict(export(header, row), publication_authorized=True)):
            with self.assertRaises(ValueError):
                nursing.check_export(bad, scope, expected)

    def test_reduced_events_do_not_collapse_identical_rows_or_same_date(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "shards").mkdir()
            ccn = "000123"
            bucket = "FS-025-%02d" % (sum(map(ord, ccn)) % 32)
            data = [[2, "A", "2024-01-01", "memo"], [3, "A", "2024-01-01", "memo"],
                    [4, "B", "2024-01-01", "memo"]]
            pack = dict(bucket=bucket, source_id="FS-025", source_sha256="test",
                        records={ccn: dict(directory_candidates=[], rows=data)})
            meta = dict(directory_candidate_family=None, source_sha256="test",
                        fields=["source_ordinal", "survey_event_id", "survey_date", "row_kind"],
                        expected=dict(ccns=1, rows=3, events=2, kinds={"memo": 3}))

            def read():
                raw = json.dumps(pack).encode()
                (root / "shards" / (bucket + ".json")).write_bytes(raw)
                pin = dict(rows=3, provider_keys=1, sha256=hashlib.sha256(raw).hexdigest())
                return qcor.reduced(root, dict(sources={"FS-025": meta}, shards={bucket: pin}), "FS-025")

            result = read()
            self.assertEqual(result["exact_event_groups"], 2)
            self.assertEqual(result["groups_lost_by_ignoring_event_id"], 1)
            self.assertEqual(result["rows_lost_if_ordinal_discarded_and_literals_deduplicated"], 1)
            for bad in (3, 5, "4", True):
                data[-1][0] = bad
                with self.assertRaises(ValueError):
                    read()
            data[-1][0] = 4
            pack["records"][ccn]["directory_candidates"].append("weak-match")
            with self.assertRaises(ValueError):
                read()

    def test_held_receipts_reject_changed_authority_or_admission(self):
        reg = json.loads((qcor.ROOT / qcor.REGISTER).read_bytes())
        total = 0
        for family, entry in reg["families"].items():
            receipt = qcor.held_receipt(entry, family)
            total += receipt["source_observations"]
            for bad in (dict(public_admission="ALLOW"), dict(authority_partition_verified=True),
                        dict(source_sha256="other"), dict(public_promotion=True)):
                with self.assertRaises(ValueError):
                    qcor.held_receipt(dict(entry, **bad), family)
        self.assertEqual(total, 476550)
