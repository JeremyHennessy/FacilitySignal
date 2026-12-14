import csv
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from scripts.nursing_original_field_projection import omitted_fields, pinned_json


class OriginalFieldProjectionTests(unittest.TestCase):
    def setUp(self):
        self.provider = {"address": "1 Test Road", "city": "Example", "state": "MA", "zip": "01234"}
        self.row = [17, "2", "Y", "Y", "N", "Y", "N"]

    def test_health_order_overlap_and_location(self):
        x = omitted_fields(self.provider, {17}, "health_citations", self.row)
        self.assertEqual(list(x), ["Provider Address", "City/Town", "ZIP Code",
            "Survey Footnote", "Inspection Cycle", "Standard Deficiency",
            "Complaint Deficiency", "Infection Control Inspection Deficiency",
            "Citation under IDR", "Citation under IIDR", "Location", "Processing Date"])
        self.assertEqual((x["Survey Footnote"], x["ZIP Code"], x["Standard Deficiency"],
                          x["Complaint Deficiency"], x["Citation under IDR"]),
                         ("29", "01234", "Y", "Y", "Y"))
        self.assertEqual(x["Location"], "1 Test Road,Example,MA,01234")

    def test_blank_not_negative(self):
        x = omitted_fields(self.provider, set(), "health_citations", self.row)
        self.assertEqual(x["Survey Footnote"], "")
        self.assertEqual(x["Processing Date"], "2026-10-01")

    def test_fire_version(self):
        x = omitted_fields(self.provider, {17}, "fire_citations", self.row)
        self.assertEqual(len(x), 12)
        self.assertEqual(x["Tag Version"], "New")
        self.assertNotIn("Survey Footnote", x)

    def test_rejects_invalid_rows(self):
        for family, row in [("penalties", self.row), ("health_citations", [0, *self.row[1:]]),
                            ("fire_citations", [200388, *self.row[1:]]),
                            ("health_citations", [True, *self.row[1:]]),
                            ("health_citations", [17, "4", *self.row[2:]]),
                            ("health_citations", [*self.row[:-1], ""]),
                            ("health_citations", self.row[:-1])]:
            with self.subTest(family=family, row=row):
                with self.assertRaises(ValueError):
                    omitted_fields(self.provider, set(), family, row)

    def test_pin_rejects_changed_or_reencoded_bytes(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "test.json"
            raw = b'{"x":1}'
            p.write_bytes(raw)
            pin = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            self.assertEqual(pinned_json(p, pin), {"x": 1})
            for changed in (b'{"x":2}', json.dumps({"x": 1}).encode()):
                p.write_bytes(changed)
                with self.assertRaises(ValueError):
                    pinned_json(p, pin)


class ProjectionReaderIntegrationTests(unittest.TestCase):
    def test_pinned_reader_scope_and_corruption(self):
        from unittest.mock import patch
        from scripts import nursing_original_field_projection as p
        from scripts import verify_nursing_original_indicator_candidate as verifier
        from scripts import qualify_nursing_original_context_reuse as cv

        def write(path, obj):
            raw = json.dumps(obj, sort_keys=True).encode()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
            return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            base = root / "web/cms-nursing-regulatory"
            private = root / "private"
            edition = "2026-10-28"
            provider = {"ccn": "012345", "address": "1 Test Road", "city": "Example",
                        "state": "MA", "zip": "01234"}
            other = {**provider, "ccn": "012346", "address": "2 Test Road"}
            d = write(root / "web/public-directory/nursing.json", {"records": [provider, other]})
            b = {"bucket": "MA-0", "release": edition, "records": {
                "012345": {"health_citations": [["a"], ["b"]], "fire_citations": [["c"]]},
                "012346": {"health_citations": [["d"]], "fire_citations": []}}}
            a = {"bucket": "MA-0", "edition": edition, "records": {
                "012345": {"health_citations": [[17, "2", "Y", "Y", "N", "N", "Y"],
                                               [3, "1", "N", "Y", "Y", "N", "N"]],
                           "fire_citations": [[17, "3", "Y", "N", "N", "N", "N"]]},
                "012346": {"health_citations": [[21, "1", "Y", "N", "N", "N", "N"]],
                           "fire_citations": []}}}
            bp = write(base / "shards/MA-0.json", b)
            ap = write(private / "shards/MA-0.json", a)
            bm = write(base / "manifest.json", {"release": edition, "directory_sha256": d["sha256"],
                       "provider_records": 2, "shards": {"MA-0": bp}})
            cm = write(private / "manifest.json", {"edition": edition, "directory_sha256": d["sha256"],
                       "base_pack_sha256": bm["sha256"], "published": False,
                       "original_fields": ["source_ordinal", *p.FIELDS], "shards": {"MA-0": ap}})
            sidecar = root / "sidecar.json"
            sc = write(sidecar, {"release": edition, "directory_sha256": d["sha256"],
                       "priority_companion_sha256": cm["sha256"], "health_survey_footnote_ordinals": [17]})
            with patch.multiple(p, ROOT=root, BASE=base, BASE_PIN=bm["sha256"], DIRECTORY_PIN=d["sha256"]), \
                 patch.object(verifier, "CANDIDATE_PIN", cm["sha256"]), \
                 patch.multiple(cv, CONTEXT_SIDECAR_PIN=sc["sha256"], CONTEXT_SIDECAR_BYTES=sc["bytes"]):
                reader = p.OriginalFieldProjection(private, sidecar)
                health = reader.rows("MA-0", "012345", "health_citations")
                self.assertEqual([(x["canonical_position"], x["source_ordinal"]) for x in health], [(1, 17), (2, 3)])
                self.assertEqual([x["fields"]["Survey Footnote"] for x in health], ["29", ""])
                self.assertEqual(health[0]["fields"]["Citation under IIDR"], "Y")
                fire = reader.rows("MA-0", "012345", "fire_citations")
                self.assertEqual((fire[0]["fields"]["Tag Version"], fire[0]["source_ordinal"]), ("New", 17))
                self.assertEqual(reader.rows("MA-0", "012346", "fire_citations"), [])
                self.assertEqual(reader.rows("MA-0", "012346", "health_citations")[0]["fields"]["Provider Address"], "2 Test Road")
                for bucket, ccn, family in [("MA-1", "012345", "health_citations"),
                                            ("MA-0", "000000", "health_citations"),
                                            ("MA-0", "012345", "penalties")]:
                    with self.assertRaises(ValueError):
                        reader.rows(bucket, ccn, family)
                # Closed-domain indicators are independent, not exclusive categories.
                selected = reader.select_indicators("MA-0", "012345", "health_citations",
                    {"Standard Deficiency": "Y", "Complaint Deficiency": "Y"})
                self.assertEqual(selected["rows"], [{"canonical_position": 1,
                    "source_ordinal": 17, "values": ["2", "Y", "Y", "N", "N", "Y"]}])
                self.assertEqual(selected["fields"], list(p.FIELDS))
                self.assertEqual(selected["base_pack_sha256"], bm["sha256"])
                self.assertEqual(selected["companion_manifest_sha256"], cm["sha256"])
                self.assertIs(selected["publication_authorized"], False)
                self.assertEqual(len(reader.select_indicators("MA-0", "012345",
                    "health_citations", {"Complaint Deficiency": "Y"})["rows"]), 2)
                self.assertEqual(reader.select_indicators("MA-0", "012345", "health_citations",
                    {"Standard Deficiency": "N", "Inspection Cycle": "2"})["rows"], [])
                self.assertEqual(reader.select_indicators("MA-0", "012346", "fire_citations", {})["rows"], [])
                self.assertEqual(reader.select_indicators("MA-0", "012345", "fire_citations",
                    {"Inspection Cycle": "3"})["rows"][0]["source_ordinal"], 17)
                for invalid in ({"Survey Footnote": "29"}, {"Provider Address": "1 Test Road"},
                                {"Complaint Deficiency": ""}, {"Complaint Deficiency": True},
                                {"Inspection Cycle": "4"}, None):
                    with self.assertRaises(ValueError):
                        reader.select_indicators("MA-0", "012345", "health_citations", invalid)
                export = reader.export_indicators_csv("MA-0", "012345", "health_citations",
                    {"Complaint Deficiency": "Y", "Standard Deficiency": "Y"})
                self.assertEqual(export["row_count"], 1)
                self.assertIs(export["publication_authorized"], False)
                scope = export["scope"]
                self.assertEqual(scope["dataset"], "r5ix-sfxw")
                self.assertEqual(scope["source_sha256"], p.MEMBERS["health_citations"][1])
                self.assertEqual(scope["edition"], edition)
                self.assertEqual(scope["ccn"], "012345")
                records = list(csv.reader(io.StringIO(export["csv_bytes"].decode("utf-8"))))
                self.assertEqual(records[0], [*scope, "canonical_position", "source_ordinal", *p.FIELDS])
                self.assertEqual(records[1], ["r5ix-sfxw", p.MEMBERS["health_citations"][1],
                    edition, bm["sha256"], cm["sha256"], "MA-0", "012345", "health_citations",
                    '{"Standard Deficiency":"Y","Complaint Deficiency":"Y"}',
                    "1", "17", "2", "Y", "Y", "N", "N", "Y"])
                self.assertEqual(len(records), 2)
                self.assertNotIn(b"1 Test Road", export["csv_bytes"])
                self.assertEqual(export, reader.export_indicators_csv("MA-0", "012345",
                    "health_citations", {"Standard Deficiency": "Y", "Complaint Deficiency": "Y"}))
                empty = reader.export_indicators_csv("MA-0", "012346", "fire_citations", {})
                self.assertEqual(empty["row_count"], 0)
                self.assertEqual(empty["scope"]["dataset"], "ifjz-ge4w")
                self.assertEqual(empty["scope"]["ccn"], "012346")
                self.assertEqual(len(list(csv.reader(io.StringIO(empty["csv_bytes"].decode())))), 1)
                with self.assertRaises(ValueError):
                    reader.export_indicators_csv("MA-0", "012345", "health_citations", {"Location": "x"})
                shard = private / "shards/MA-0.json"
                raw = shard.read_bytes()
                shard.write_bytes(raw.replace(b'"MA-0"', b'"MA-1"', 1))
                with self.assertRaises(ValueError):
                    reader.rows("MA-0", "012345", "health_citations")
                shard.write_bytes(raw)
                sidecar.write_bytes(sidecar.read_bytes() + b"\n")
                with self.assertRaises(ValueError):
                    p.OriginalFieldProjection(private, sidecar)
