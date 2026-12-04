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


    def test_five_family_edition_requires_mirror_and_keeps_initial_pin(self):
        extra = self.restored / "web" / m.blob.EMTALA_NAME
        (extra / "shards").mkdir(parents=True)
        raw = b'{"observations":[3]}\n'
        (extra / "shards/AA-1.json").write_bytes(raw)
        manifest = m.blob.a.encode({"shards":{"AA-1":{"bytes":len(raw),"sha256":m.blob.digest(raw)}}})
        (extra / "manifest.json").write_bytes(manifest)
        idx = json.loads((self.restored/"regulatory-release-index.json").read_text())
        idx["packs"][m.blob.EMTALA_NAME] = {
            "archive":{"path":m.blob.EMTALA_NAME+".zip","bytes":1,"sha256":"a"*64},
            "qualification":{"manifest_sha256":m.blob.digest(manifest),"source_observations":1,"shards":1,"summary":{}}
        }
        idx["source_observations"]+=1
        idx["shards"]+=1
        encoded=m.blob.a.encode(idx)
        (self.restored/"regulatory-release-index.json").write_bytes(encoded)
        rec=json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded),source_observations=3,shards=2)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec,"independent_restore":rec}))
        with patch.object(m.blob,"EMTALA_SPEC",(m.blob.digest(manifest),1,"unused","unused",1)):
            with self.assertRaises((ValueError,FileNotFoundError)):
                self.build()
            self.assertFalse(self.stage.exists())
            shutil.copytree(extra,self.checkout/"web"/m.blob.EMTALA_NAME)
            out=self.build()
            self.assertEqual(out["regulatory_files"],4)
            self.assertEqual(out["source_observations"],3)
            self.assertEqual(m.verify(self.stage,self.manifest),out)
        self.assertNotEqual(m.edition_pin("initial"),m.edition_pin("emtala"))
        with self.assertRaises(ValueError):
            m.edition_pin("unknown")

    def test_cmp_edition_requires_complete_prior_families_and_exact_mirrors(self):
        idx = json.loads((self.restored / "regulatory-release-index.json").read_text())
        for name, attribute in ((m.blob.EMTALA_NAME, "EMTALA_SPEC"),
                                (m.blob.HPT_NAME, "HPT_SPEC"),
                                (m.blob.CMP_NAME, "CMP_SPEC")):
            extra = self.restored / "web" / name
            (extra / "shards").mkdir(parents=True)
            raw = m.blob.a.encode({"observations": [name]})
            (extra / "shards/AA-1.json").write_bytes(raw)
            manifest = m.blob.a.encode({"shards": {"AA-1": {"bytes": len(raw), "sha256": m.blob.digest(raw)}}})
            (extra / "manifest.json").write_bytes(manifest)
            idx["packs"][name] = {
                "archive": {"path": name + ".zip", "bytes": 1, "sha256": "a"*64},
                "qualification": {"manifest_sha256": m.blob.digest(manifest),
                                  "source_observations": 1, "shards": 1, "summary": {}}}
            idx["source_observations"] += 1
            idx["shards"] += 1
            p = patch.object(m.blob, attribute, (m.blob.digest(manifest), 1, "unused", "unused", 1))
            p.start()
            self.addCleanup(p.stop)
            if name != m.blob.CMP_NAME:
                shutil.copytree(extra, self.checkout / "web" / name)
        encoded = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(encoded)
        rec = json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded), source_observations=5, shards=4)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore": rec}))
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.build()
        self.assertFalse(self.stage.exists())
        shutil.copytree(self.restored / "web" / m.blob.CMP_NAME, self.checkout / "web" / m.blob.CMP_NAME)
        out = self.build()
        self.assertEqual(out["regulatory_files"], 8)
        self.assertEqual(out["source_observations"], 5)
        self.assertEqual(m.verify(self.stage, self.manifest), out)
        self.assertEqual(m.edition_pin("cmp"), m.CMP_PIN)
        self.assertNotEqual(m.edition_pin("cmp"), m.edition_pin("hpt"))
        del idx["packs"][m.blob.HPT_NAME]
        idx["source_observations"] -= 1
        idx["shards"] -= 1
        with self.assertRaises(ValueError):
            m.blob.validate_index(idx)

    def test_public_notice_edition_requires_complete_prior_families_and_exact_mirrors(self):
        idx = json.loads((self.restored / "regulatory-release-index.json").read_text())
        for name, attribute in ((m.blob.EMTALA_NAME, "EMTALA_SPEC"),
                                (m.blob.HPT_NAME, "HPT_SPEC"),
                                (m.blob.CMP_NAME, "CMP_SPEC"),
                                (m.blob.PUBLIC_NOTICE_NAME, "PUBLIC_NOTICE_SPEC")):
            extra = self.restored / "web" / name
            (extra / "shards").mkdir(parents=True)
            raw = m.blob.a.encode({"observations": [name]})
            (extra / "shards/AA-1.json").write_bytes(raw)
            manifest = m.blob.a.encode({"shards": {"AA-1": {"bytes": len(raw), "sha256": m.blob.digest(raw)}}})
            (extra / "manifest.json").write_bytes(manifest)
            idx["packs"][name] = {
                "archive": {"path": name + ".zip", "bytes": 1, "sha256": "a"*64},
                "qualification": {"manifest_sha256": m.blob.digest(manifest),
                                  "source_observations": 1, "shards": 1, "summary": {}}}
            idx["source_observations"] += 1
            idx["shards"] += 1
            p = patch.object(m.blob, attribute, (m.blob.digest(manifest), 1, "unused", "unused", 1))
            p.start()
            self.addCleanup(p.stop)
            if name != m.blob.PUBLIC_NOTICE_NAME:
                shutil.copytree(extra, self.checkout / "web" / name)
        encoded = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(encoded)
        rec = json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded), source_observations=6, shards=5)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore": rec}))
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.build()
        self.assertFalse(self.stage.exists())
        shutil.copytree(self.restored / "web" / m.blob.PUBLIC_NOTICE_NAME, self.checkout / "web" / m.blob.PUBLIC_NOTICE_NAME)
        out = self.build()
        self.assertEqual(out["regulatory_files"], 10)
        self.assertEqual(out["source_observations"], 6)
        self.assertEqual(m.verify(self.stage, self.manifest), out)
        self.assertEqual(m.edition_pin("public-notice"), m.PUBLIC_NOTICE_PIN)
        self.assertNotEqual(m.edition_pin("public-notice"), m.edition_pin("cmp"))
        del idx["packs"][m.blob.CMP_NAME]
        idx["source_observations"] -= 1
        idx["shards"] -= 1
        with self.assertRaises(ValueError):
            m.blob.validate_index(idx)

    def test_opo_edition_requires_complete_prior_families_and_exact_mirrors(self):
        idx = json.loads((self.restored / "regulatory-release-index.json").read_text())
        for name, attribute in ((m.blob.EMTALA_NAME, "EMTALA_SPEC"),
                                (m.blob.HPT_NAME, "HPT_SPEC"),
                                (m.blob.CMP_NAME, "CMP_SPEC"),
                                (m.blob.PUBLIC_NOTICE_NAME, "PUBLIC_NOTICE_SPEC"),
                                (m.blob.OPO_NAME, "OPO_SPEC")):
            extra = self.restored / "web" / name
            (extra / "shards").mkdir(parents=True)
            raw = m.blob.a.encode({"observations": [name]})
            (extra / "shards/AA-1.json").write_bytes(raw)
            manifest = m.blob.a.encode({"shards": {"AA-1": {"bytes": len(raw), "sha256": m.blob.digest(raw)}}})
            (extra / "manifest.json").write_bytes(manifest)
            idx["packs"][name] = {
                "archive": {"path": name + ".zip", "bytes": 1, "sha256": "a"*64},
                "qualification": {"manifest_sha256": m.blob.digest(manifest),
                                  "source_observations": 1, "shards": 1, "summary": {}}}
            idx["source_observations"] += 1
            idx["shards"] += 1
            p = patch.object(m.blob, attribute, (m.blob.digest(manifest), 1, "unused", "unused", 1))
            p.start()
            self.addCleanup(p.stop)
            if name != m.blob.OPO_NAME:
                shutil.copytree(extra, self.checkout / "web" / name)
        encoded = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(encoded)
        rec = json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded), source_observations=7, shards=6)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore": rec}))
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.build()
        self.assertFalse(self.stage.exists())
        shutil.copytree(self.restored / "web" / m.blob.OPO_NAME, self.checkout / "web" / m.blob.OPO_NAME)
        out = self.build()
        self.assertEqual(out["regulatory_files"], 12)
        self.assertEqual(out["source_observations"], 7)
        self.assertEqual(m.verify(self.stage, self.manifest), out)
        self.assertEqual(m.edition_pin("opo"), m.OPO_PIN)
        self.assertNotEqual(m.edition_pin("opo"), m.edition_pin("public-notice"))
        del idx["packs"][m.blob.CMP_NAME]
        idx["source_observations"] -= 1
        idx["shards"] -= 1
        with self.assertRaises(ValueError):
            m.blob.validate_index(idx)

    def test_cah_edition_requires_complete_prior_families_and_exact_mirrors(self):
        idx = json.loads((self.restored / "regulatory-release-index.json").read_text())
        for name, attribute in ((m.blob.EMTALA_NAME, "EMTALA_SPEC"),
                                (m.blob.HPT_NAME, "HPT_SPEC"),
                                (m.blob.CMP_NAME, "CMP_SPEC"),
                                (m.blob.PUBLIC_NOTICE_NAME, "PUBLIC_NOTICE_SPEC"),
                                (m.blob.OPO_NAME, "OPO_SPEC"),
                                (m.blob.CAH_NAME, "CAH_SPEC")):
            extra = self.restored / "web" / name
            (extra / "shards").mkdir(parents=True)
            raw = m.blob.a.encode({"observations": [name]})
            (extra / "shards/AA-1.json").write_bytes(raw)
            manifest = m.blob.a.encode({"shards": {"AA-1": {"bytes": len(raw), "sha256": m.blob.digest(raw)}}})
            (extra / "manifest.json").write_bytes(manifest)
            idx["packs"][name] = {
                "archive": {"path": name + ".zip", "bytes": 1, "sha256": "a"*64},
                "qualification": {"manifest_sha256": m.blob.digest(manifest),
                                  "source_observations": 1, "shards": 1, "summary": {}}}
            idx["source_observations"] += 1
            idx["shards"] += 1
            p = patch.object(m.blob, attribute, (m.blob.digest(manifest), 1, "unused", "unused", 1))
            p.start()
            self.addCleanup(p.stop)
            if name != m.blob.CAH_NAME:
                shutil.copytree(extra, self.checkout / "web" / name)
        encoded = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(encoded)
        rec = json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded), source_observations=8, shards=7)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore": rec}))
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.build()
        self.assertFalse(self.stage.exists())
        shutil.copytree(self.restored / "web" / m.blob.CAH_NAME, self.checkout / "web" / m.blob.CAH_NAME)
        out = self.build()
        self.assertEqual(out["regulatory_files"], 14)
        self.assertEqual(out["source_observations"], 8)
        self.assertEqual(m.verify(self.stage, self.manifest), out)
        self.assertEqual(m.edition_pin("cah"), m.CAH_PIN)
        self.assertNotEqual(m.edition_pin("cah"), m.edition_pin("opo"))
        del idx["packs"][m.blob.CMP_NAME]
        idx["source_observations"] -= 1
        idx["shards"] -= 1
        with self.assertRaises(ValueError):
            m.blob.validate_index(idx)

    def test_oas_edition_requires_all_prior_families_and_exact_oas_mirror(self):
        idx = json.loads((self.restored / "regulatory-release-index.json").read_text())
        for family in ("EMTALA", "HPT", "CMP", "PUBLIC_NOTICE", "OPO", "CAH",
                       "GENERAL", "HCAHPS", "CLINICAL", "OAS"):
            name = getattr(m.blob, family + "_NAME")
            extra = self.restored / "web" / name
            (extra / "shards").mkdir(parents=True)
            raw = m.blob.a.encode({"observations": [name]})
            (extra / "shards/AA-1.json").write_bytes(raw)
            manifest = m.blob.a.encode({"shards": {"AA-1": {
                "bytes": len(raw), "sha256": m.blob.digest(raw)}}})
            (extra / "manifest.json").write_bytes(manifest)
            idx["packs"][name] = {
                "archive": {"path": name + ".zip", "bytes": 1, "sha256": "a"*64},
                "qualification": {"manifest_sha256": m.blob.digest(manifest),
                                  "source_observations": 1, "shards": 1, "summary": {}}}
            idx["source_observations"] += 1
            idx["shards"] += 1
            p = patch.object(m.blob, family + "_SPEC", (m.blob.digest(manifest), 1, "unused", "unused", 1))
            p.start()
            self.addCleanup(p.stop)
            if name != m.blob.OAS_NAME:
                shutil.copytree(extra, self.checkout / "web" / name)
        encoded = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(encoded)
        rec = json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded), source_observations=12, shards=11)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore": rec}))
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.build()
        self.assertFalse(self.stage.exists())
        shutil.copytree(self.restored / "web" / m.blob.OAS_NAME,
                        self.checkout / "web" / m.blob.OAS_NAME)
        out = self.build()
        self.assertEqual(out["regulatory_files"], 22)
        self.assertEqual(out["source_observations"], 12)
        self.assertEqual(m.verify(self.stage, self.manifest), out)
        self.assertEqual(m.edition_pin("hospital-oas"), m.OAS_PIN)
        self.assertNotEqual(m.edition_pin("hospital-oas"), m.edition_pin("hospital-clinical"))
        del idx["packs"][m.blob.CLINICAL_NAME]
        idx["source_observations"] -= 1
        idx["shards"] -= 1
        with self.assertRaises(ValueError):
            m.blob.validate_index(idx)


    def test_payment_edition_requires_all_prior_families_and_exact_payment_mirror(self):
        idx = json.loads((self.restored / "regulatory-release-index.json").read_text())
        for family in ("EMTALA", "HPT", "CMP", "PUBLIC_NOTICE", "OPO", "CAH",
                       "GENERAL", "HCAHPS", "CLINICAL", "OAS", "PAYMENT"):
            name = getattr(m.blob, family + "_NAME")
            extra = self.restored / "web" / name
            (extra / "shards").mkdir(parents=True)
            raw = m.blob.a.encode({"observations": [name]})
            (extra / "shards/AA-1.json").write_bytes(raw)
            manifest = m.blob.a.encode({"shards": {"AA-1": {
                "bytes": len(raw), "sha256": m.blob.digest(raw)}}})
            (extra / "manifest.json").write_bytes(manifest)
            idx["packs"][name] = {
                "archive": {"path": name + ".zip", "bytes": 1, "sha256": "a"*64},
                "qualification": {"manifest_sha256": m.blob.digest(manifest),
                                  "source_observations": 1, "shards": 1, "summary": {}}}
            idx["source_observations"] += 1
            idx["shards"] += 1
            p = patch.object(m.blob, family + "_SPEC", (m.blob.digest(manifest), 1, "unused", "unused", 1))
            p.start()
            self.addCleanup(p.stop)
            if name != m.blob.PAYMENT_NAME:
                shutil.copytree(extra, self.checkout / "web" / name)
        encoded = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(encoded)
        rec = json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded), source_observations=13, shards=12)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore": rec}))
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.build()
        self.assertFalse(self.stage.exists())
        shutil.copytree(self.restored / "web" / m.blob.PAYMENT_NAME,
                        self.checkout / "web" / m.blob.PAYMENT_NAME)
        out = self.build()
        self.assertEqual(out["regulatory_files"], 24)
        self.assertEqual(out["source_observations"], 13)
        self.assertEqual(m.verify(self.stage, self.manifest), out)
        self.assertEqual(m.edition_pin("hospital-payment"), m.PAYMENT_PIN)
        self.assertNotEqual(m.edition_pin("hospital-payment"), m.edition_pin("hospital-oas"))
        del idx["packs"][m.blob.CLINICAL_NAME]
        idx["source_observations"] -= 1
        idx["shards"] -= 1
        with self.assertRaises(ValueError):
            m.blob.validate_index(idx)


    def test_additional_quality_edition_requires_both_new_families_and_exact_mirrors(self):
        idx = json.loads((self.restored / "regulatory-release-index.json").read_text())
        for family in ("EMTALA", "HPT", "CMP", "PUBLIC_NOTICE", "OPO", "CAH",
                       "GENERAL", "HCAHPS", "CLINICAL", "OAS", "PAYMENT", "PCH", "SUPPLEMENTAL"):
            name = getattr(m.blob, family + "_NAME")
            extra = self.restored / "web" / name
            (extra / "shards").mkdir(parents=True)
            raw = m.blob.a.encode({"observations": [name]})
            (extra / "shards/AA-1.json").write_bytes(raw)
            manifest = m.blob.a.encode({"shards": {"AA-1": {
                "bytes": len(raw), "sha256": m.blob.digest(raw)}}})
            (extra / "manifest.json").write_bytes(manifest)
            idx["packs"][name] = {
                "archive": {"path": name + ".zip", "bytes": 1, "sha256": "a"*64},
                "qualification": {"manifest_sha256": m.blob.digest(manifest),
                                  "source_observations": 1, "shards": 1, "summary": {}}}
            idx["source_observations"] += 1
            idx["shards"] += 1
            p = patch.object(m.blob, family + "_SPEC", (m.blob.digest(manifest), 1, "unused", "unused", 1))
            p.start()
            self.addCleanup(p.stop)
            if name != m.blob.SUPPLEMENTAL_NAME:
                shutil.copytree(extra, self.checkout / "web" / name)
        encoded = m.blob.a.encode(idx)
        (self.restored / "regulatory-release-index.json").write_bytes(encoded)
        rec = json.loads(self.receipt.read_text())
        rec.update(release=m.blob.digest(encoded), source_observations=15, shards=14)
        self.receipt.write_bytes(m.blob.a.encode(rec))
        self.pin.write_bytes(m.blob.a.encode({**rec, "independent_restore": rec}))
        with self.assertRaises((ValueError, FileNotFoundError)):
            self.build()
        self.assertFalse(self.stage.exists())
        shutil.copytree(self.restored / "web" / m.blob.SUPPLEMENTAL_NAME,
                        self.checkout / "web" / m.blob.SUPPLEMENTAL_NAME)
        out = self.build()
        self.assertEqual(out["regulatory_files"], 28)
        self.assertEqual(out["source_observations"], 15)
        self.assertEqual(m.verify(self.stage, self.manifest), out)
        self.assertEqual(m.edition_pin("hospital-additional-quality"), m.ADDITIONAL_QUALITY_PIN)
        self.assertNotEqual(m.edition_pin("hospital-additional-quality"), m.edition_pin("hospital-payment"))
        del idx["packs"][m.blob.PCH_NAME]
        idx["source_observations"] -= 1
        idx["shards"] -= 1
        with self.assertRaises(ValueError):
            m.blob.validate_index(idx)



class CatalogEditionTest(unittest.TestCase):
    def test_catalog_edition_has_separate_verified_pin(self):
        self.assertEqual(m.edition_pin("hospital-catalog"), m.CATALOG_PIN)
        self.assertNotEqual(m.edition_pin("hospital-catalog"), m.ADDITIONAL_QUALITY_PIN)
        pin=m.load(m.CATALOG_PIN)
        self.assertEqual(pin["catalog_manifest_sha256"],m.blob.CATALOG_SPEC[0])
        self.assertEqual(pin["packs"],18)
        self.assertTrue(pin["independent_receipt_shared_field_parity"])
        self.assertFalse(pin["public_promotion"])

class ASCFactualEditionTest(unittest.TestCase):
    def test_exact_independent_pin_and_reject_mutations(self):
        self.assertEqual(m.edition_pin("hospital-asc-factual"), m.ASC_FACTUAL_PIN)
        self.assertNotEqual(m.ASC_FACTUAL_PIN, m.CATALOG_PIN)
        self.assertEqual(m.edition_pin("hospital-catalog"), m.CATALOG_PIN)
        pin = m.load(m.ASC_FACTUAL_PIN)
        m.validate_asc_factual_pin(pin)
        for key, bad in (
            ("packs", 18), ("shards", 3202), ("source_observations", 3996601),
            ("public_promotion", True), ("live_acceptance", True),
            ("independent_prior_zip_map_equality", False),
            ("independent_artifact_byte_rehash", False),
            ("prior_eighteen_zip_hashes_unchanged", False),
            ("asc_manifest_sha256", "0"*64), ("staged_candidate", "0"*40),
            ("asc_permitted_fields", 47), ("withheld_field", ""),
            ("publisher_downloads", 1), ("prior_release", "0"*64),
        ):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    m.validate_asc_factual_pin({**pin, key: bad})


class FinalCatalogEditionTest(unittest.TestCase):
    def test_exact_final_catalog_pin_and_reject_mutations(self):
        self.assertEqual(m.edition_pin("hospital-final-catalog"), m.FINAL_CATALOG_PIN)
        self.assertNotEqual(m.FINAL_CATALOG_PIN, m.ASC_FACTUAL_PIN)
        self.assertEqual(m.edition_pin("hospital-asc-factual"), m.ASC_FACTUAL_PIN)
        pin = m.load(m.FINAL_CATALOG_PIN)
        m.validate_final_catalog_pin(pin)
        for key, bad in (
            ("packs", 21), ("shards", 3256), ("source_observations", 4002387),
            ("public_promotion", True), ("live_acceptance", True),
            ("independent_prior_zip_map_equality", False),
            ("independent_artifact_byte_rehash", False),
            ("prior_nineteen_zip_hashes_unchanged", False),
            ("final_manifest_sha256", {}), ("staged_candidates", {}),
            ("final_archives", {}), ("final_catalog_dataset_count", 11),
            ("final_catalog_permitted_fields", 175),
            ("guard_withheld_metadata_cells", 0), ("publisher_blank_locations", 0),
            ("publisher_downloads", 1), ("prior_release", "0"*64),
        ):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    m.validate_final_catalog_pin({**pin, key: bad})


class CliaEditionTest(unittest.TestCase):
    def test_exact_clia_release_pin_and_reject_mutations(self):
        self.assertEqual(m.edition_pin("clia"), m.CLIA_PIN)
        self.assertNotEqual(m.CLIA_PIN, m.FINAL_CATALOG_PIN)
        self.assertEqual(m.edition_pin("hospital-final-catalog"), m.FINAL_CATALOG_PIN)
        pin = m.load(m.CLIA_PIN)
        m.validate_clia_pin(pin)
        for key, bad in (
            ("packs",22), ("shards",3532), ("source_observations",4125625),
            ("public_promotion",True), ("live_acceptance",True),
            ("independent_prior_zip_map_equality",False), ("independent_artifact_byte_rehash",False),
            ("independent_nested_receipt_hash",False), ("prior_twentytwo_zip_hashes_unchanged",False),
            ("clia_manifest_sha256","0"*64), ("clia_archive_sha256","0"*64),
            ("clia_archive_bytes",1), ("staged_candidate","0"*40),
            ("receipt_sha256","0"*64), ("release","0"*64),
            ("publisher_downloads",1), ("prior_release","0"*64),
        ):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    m.validate_clia_pin({**pin,key:bad})


if __name__ == "__main__":
    unittest.main()
