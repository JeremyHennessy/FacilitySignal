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


    def test_extended_edition_preserves_original_release_and_rejects_partial_scope(self):
        extra = self.root / "emtala-candidate"
        (extra / "shards").mkdir(parents=True)
        raw = m.a.encode({"fixture": "emtala", "rows": [1, 2]})
        (extra / "shards/AA-0.json").write_bytes(raw)
        manifest = m.a.encode({"shards": {"AA-0": {"bytes": len(raw), "sha256": m.digest(raw)}}})
        (extra / "manifest.json").write_bytes(manifest)
        extra_spec = (m.digest(manifest), 2, "unused", "unused", 1)
        old = self.publish("original")
        def qualify(root, name):
            m.members_on_disk(root, name)
            return {"manifest_sha256": m.all_specs()[name][0], "source_observations": 2,
                    "shards": 1, "summary": {"fixture_rows": 2}}
        with patch.object(m, "EMTALA_SPEC", extra_spec), patch.object(m, "qualification", side_effect=qualify):
            stage = self.root / "extended-stage"
            idx, release = m.build(self.fixture, stage, extra)
            self.assertNotEqual(release, self.release)
            self.assertEqual(idx["source_observations"], 10)
            self.assertEqual(idx["shards"], 5)
            self.assertEqual(set(idx["packs"]), set(self.pins) | {m.EMTALA_NAME})
            for k in self.pins:
                self.assertEqual(idx["packs"][k], self.index["packs"][k])
            extended = m.publish(self.store, stage, idx, release, self.root / "extended",
                                 "bootstrap-124-1", "b" * 40)
            self.assertEqual(extended["payload_files"], 6)
            self.assertEqual(m.restore(self.store, release, self.root / "extended-read")["source_observations"], 10)
            restored_old = m.restore(self.store, self.release, self.root / "old-read")
            self.assertEqual(restored_old["receipt_sha256"], old["receipt_sha256"])
            self.assertEqual(restored_old["source_observations"], 8)
            invalid = json.loads(json.dumps(idx))
            del invalid["packs"]["cms-certification"]
            with self.assertRaises(ValueError):
                m.validate_index(invalid)

    def test_emtala_adapter_preserves_overlap_and_missingness(self):
        q = {"status":"PASS","manifest_sha256":m.EMTALA_SPEC[0],"shards":390,
             "source_rows":11772,"source_sha256":m.EMTALA_SOURCE,"source_event_keys":4822,
             "source_ccn_state_keys":2665,"row_kinds":{"tag":11772},
             "directory_association_rows":{"single":10880,"multiple":4,"none":888},
             "hospital_overlap_rows":{"exact_hospital_event_key_rows":11772,"exact_hospital_structured_finding_key_rows":11772},
             "missing_survey_type_rows":22,"suppressed_unreviewed_description_rows":0,
             "narrative_fields":0,"canonical_properties_confirmed":0}
        # Use the unmocked adapter while isolating only the subprocess/bytes boundary.
        real = self.qual
        real.stop()
        try:
            with patch.object(m, "members_on_disk"), patch.object(m.subprocess, "run") as proc:
                proc.return_value.stdout = "EMTALA_RECORD_RECHECK " + json.dumps(q)
                out = m.qualification(self.root, m.EMTALA_NAME)
                self.assertEqual(out["summary"]["qualified_candidate_commit"], m.EMTALA_CANDIDATE)
                self.assertEqual(out["summary"]["missing_survey_type_rows"],22)
                self.assertIn("--verify",proc.call_args.args[0])
                q["hospital_overlap_rows"]["exact_hospital_event_key_rows"] = 11771
                proc.return_value.stdout = "EMTALA_RECORD_RECHECK " + json.dumps(q)
                with self.assertRaises(ValueError):
                    m.qualification(self.root,m.EMTALA_NAME)
        finally:
            real.start()

    def test_six_family_edition_admission_and_prior_compatibility(self):
        def candidate(name):
            p = self.root / name
            (p / "shards").mkdir(parents=True)
            raw = m.a.encode({"fixture":name,"rows":[1]})
            (p / "shards/AA-1.json").write_bytes(raw)
            manifest = m.a.encode({"shards":{"AA-1":{"bytes":len(raw),"sha256":m.digest(raw)}}})
            (p / "manifest.json").write_bytes(manifest)
            return p,(m.digest(manifest),1,"unused","unused",1)
        em,es = candidate("emtala")
        hp,hs = candidate("hpt")
        def qualify(root,name):
            m.members_on_disk(root,name)
            spec=m.all_specs()[name]
            return {"manifest_sha256":spec[0],"source_observations":spec[1],"shards":spec[4],"summary":{}}
        with patch.object(m,"EMTALA_SPEC",es),patch.object(m,"HPT_SPEC",hs),patch.object(m,"qualification",side_effect=qualify):
            with self.assertRaises(ValueError):
                m.build(self.fixture,self.root/"partial",None,hp)
            five,five_release=m.build(self.fixture,self.root/"five",em)
            six,six_release=m.build(self.fixture,self.root/"six",em,hp)
            self.assertEqual(six["source_observations"],10)
            self.assertEqual(six["shards"],6)
            self.assertEqual({k:six["packs"][k] for k in five["packs"]},five["packs"])
            m.validate_index(five)
            m.validate_index(six)
            bad=json.loads(json.dumps(six))
            del bad["packs"][m.EMTALA_NAME]
            with self.assertRaises(ValueError):m.validate_index(bad)
            f=m.publish(self.store,self.root/"five",five,five_release,self.root/"five-out","bootstrap-123-1","a"*40)
            m.publish(self.store,self.root/"six",six,six_release,self.root/"six-out","bootstrap-124-1","b"*40)
            self.assertEqual(m.restore(self.store,five_release,self.root/"five-again")["receipt_sha256"],f["receipt_sha256"])

    def test_seven_family_preserves_six_and_rejects_partial(self):
        def candidate(name):
            p=self.root/name;(p/"shards").mkdir(parents=True)
            raw=m.a.encode({"fixture":name,"rows":[1]})
            (p/"shards/AA-1.json").write_bytes(raw)
            manifest=m.a.encode({"shards":{"AA-1":{"bytes":len(raw),"sha256":m.digest(raw)}}})
            (p/"manifest.json").write_bytes(manifest)
            return p,(m.digest(manifest),1,"unused","unused",1)
        em,es=candidate("em7");hp,hs=candidate("hp7");cp,cs=candidate("cp7")
        def qualify(root,name):
            m.members_on_disk(root,name);spec=m.seven_specs()[name]
            return {"manifest_sha256":spec[0],"source_observations":spec[1],"shards":spec[4],"summary":{}}
        with patch.object(m,"EMTALA_SPEC",es),patch.object(m,"HPT_SPEC",hs),patch.object(m,"CMP_SPEC",cs),patch.object(m,"qualification",side_effect=qualify):
            with self.assertRaises(ValueError):m.build(self.fixture,self.root/"partial7",em,None,cp)
            six,six_release=m.build(self.fixture,self.root/"six7",em,hp)
            seven,seven_release=m.build(self.fixture,self.root/"seven7",em,hp,cp)
            self.assertEqual(seven["source_observations"],11)
            self.assertEqual(seven["shards"],7)
            self.assertEqual({k:seven["packs"][k] for k in six["packs"]},six["packs"])
            self.assertEqual(len(m.all_specs()),6)
            old=m.publish(self.store,self.root/"six7",six,six_release,self.root/"six7-out","bootstrap-123-1","a"*40)
            m.publish(self.store,self.root/"seven7",seven,seven_release,self.root/"seven7-out","bootstrap-124-1","b"*40)
            self.assertEqual(m.restore(self.store,six_release,self.root/"six7-again")["receipt_sha256"],old["receipt_sha256"])
            bad=json.loads(json.dumps(seven));del bad["packs"][m.HPT_NAME]
            with self.assertRaises(ValueError):m.validate_index(bad)

    def test_eight_family_preserves_seven_and_rejects_partial(self):
        def candidate(name):
            p=self.root/name;(p/"shards").mkdir(parents=True)
            raw=m.a.encode({"fixture":name,"rows":[1]})
            (p/"shards/AA-1.json").write_bytes(raw)
            manifest=m.a.encode({"shards":{"AA-1":{"bytes":len(raw),"sha256":m.digest(raw)}}})
            (p/"manifest.json").write_bytes(manifest)
            return p,(m.digest(manifest),1,"unused","unused",1)
        em,es=candidate("em8");hp,hs=candidate("hp8");cp,cs=candidate("cp8");pn,ps=candidate("pn8")
        def qualify(root,name):
            m.members_on_disk(root,name);spec=m.eight_specs()[name]
            return {"manifest_sha256":spec[0],"source_observations":spec[1],"shards":spec[4],"summary":{}}
        with patch.object(m,"EMTALA_SPEC",es),patch.object(m,"HPT_SPEC",hs),patch.object(m,"CMP_SPEC",cs),patch.object(m,"PUBLIC_NOTICE_SPEC",ps),patch.object(m,"qualification",side_effect=qualify):
            with self.assertRaises(ValueError):m.build(self.fixture,self.root/"partial8",em,hp,None,pn)
            seven,seven_release=m.build(self.fixture,self.root/"seven8",em,hp,cp)
            eight,eight_release=m.build(self.fixture,self.root/"eight8",em,hp,cp,pn)
            self.assertEqual(eight["source_observations"],12)
            self.assertEqual(eight["shards"],8)
            self.assertEqual({k:eight["packs"][k] for k in seven["packs"]},seven["packs"])
            self.assertEqual(len(m.seven_specs()),7)
            old=m.publish(self.store,self.root/"seven8",seven,seven_release,self.root/"seven8-out","bootstrap-123-1","a"*40)
            m.publish(self.store,self.root/"eight8",eight,eight_release,self.root/"eight8-out","bootstrap-124-1","b"*40)
            self.assertEqual(m.restore(self.store,eight_release,self.root/"eight8-again")["source_observations"],12)
            self.assertEqual(m.restore(self.store,seven_release,self.root/"seven8-again")["receipt_sha256"],old["receipt_sha256"])
            bad=json.loads(json.dumps(eight));del bad["packs"][m.CMP_NAME]
            with self.assertRaises(ValueError):m.validate_index(bad)

    def test_nine_family_preserves_eight_and_rejects_partial(self):
        def candidate(name):
            p=self.root/name;(p/"shards").mkdir(parents=True)
            raw=m.a.encode({"fixture":name,"rows":[1]})
            (p/"shards/AA-1.json").write_bytes(raw)
            manifest=m.a.encode({"shards":{"AA-1":{"bytes":len(raw),"sha256":m.digest(raw)}}})
            (p/"manifest.json").write_bytes(manifest)
            return p,(m.digest(manifest),1,"unused","unused",1)
        em,es=candidate("em9");hp,hs=candidate("hp9");cp,cs=candidate("cp9");pn,ps=candidate("pn9");op,ospec=candidate("opo9")
        def qualify(root,name):
            m.members_on_disk(root,name);spec=m.nine_specs()[name]
            return {"manifest_sha256":spec[0],"source_observations":spec[1],"shards":spec[4],"summary":{}}
        with patch.object(m,"EMTALA_SPEC",es),patch.object(m,"HPT_SPEC",hs),patch.object(m,"CMP_SPEC",cs),patch.object(m,"PUBLIC_NOTICE_SPEC",ps),patch.object(m,"OPO_SPEC",ospec),patch.object(m,"qualification",side_effect=qualify):
            with self.assertRaises(ValueError):m.build(self.fixture,self.root/"partial9",em,hp,cp,None,op)
            eight,eight_release=m.build(self.fixture,self.root/"eight9",em,hp,cp,pn)
            nine,nine_release=m.build(self.fixture,self.root/"nine9",em,hp,cp,pn,op)
            self.assertEqual(nine["source_observations"],13)
            self.assertEqual(nine["shards"],9)
            self.assertEqual({k:nine["packs"][k] for k in eight["packs"]},eight["packs"])
            self.assertEqual(len(m.eight_specs()),8)
            old=m.publish(self.store,self.root/"eight9",eight,eight_release,self.root/"eight9-out","bootstrap-123-1","a"*40)
            m.publish(self.store,self.root/"nine9",nine,nine_release,self.root/"nine9-out","bootstrap-124-1","b"*40)
            self.assertEqual(m.restore(self.store,nine_release,self.root/"nine9-again")["source_observations"],13)
            self.assertEqual(m.restore(self.store,eight_release,self.root/"eight9-again")["receipt_sha256"],old["receipt_sha256"])
            bad=json.loads(json.dumps(nine));del bad["packs"][m.PUBLIC_NOTICE_NAME]
            with self.assertRaises(ValueError):m.validate_index(bad)


    def test_ten_family_preserves_nine_and_rejects_partial(self):
        def candidate(name):
            p=self.root/name;(p/"shards").mkdir(parents=True)
            raw=m.a.encode({"fixture":name,"rows":[1]})
            (p/"shards/AA-1.json").write_bytes(raw)
            manifest=m.a.encode({"shards":{"AA-1":{"bytes":len(raw),"sha256":m.digest(raw)}}})
            (p/"manifest.json").write_bytes(manifest)
            return p,(m.digest(manifest),1,"unused","unused",1)
        em,es=candidate("em9");hp,hs=candidate("hp9");cp,cs=candidate("cp9");pn,ps=candidate("pn9");op,ospec=candidate("opo10");ca,cspec=candidate("cah10")
        def qualify(root,name):
            m.members_on_disk(root,name);spec=m.ten_specs()[name]
            return {"manifest_sha256":spec[0],"source_observations":spec[1],"shards":spec[4],"summary":{}}
        with patch.object(m,"EMTALA_SPEC",es),patch.object(m,"HPT_SPEC",hs),patch.object(m,"CMP_SPEC",cs),patch.object(m,"PUBLIC_NOTICE_SPEC",ps),patch.object(m,"OPO_SPEC",ospec),patch.object(m,"CAH_SPEC",cspec),patch.object(m,"qualification",side_effect=qualify):
            with self.assertRaises(ValueError):m.build(self.fixture,self.root/"partial10",em,hp,cp,pn,None,ca)
            nine,nine_release=m.build(self.fixture,self.root/"nine10",em,hp,cp,pn,op)
            ten,ten_release=m.build(self.fixture,self.root/"ten10",em,hp,cp,pn,op,ca)
            self.assertEqual(ten["source_observations"],14)
            self.assertEqual(ten["shards"],10)
            self.assertEqual({k:ten["packs"][k] for k in nine["packs"]},nine["packs"])
            self.assertEqual(len(m.nine_specs()),9)
            old=m.publish(self.store,self.root/"nine10",nine,nine_release,self.root/"nine10-out","bootstrap-123-1","a"*40)
            m.publish(self.store,self.root/"ten10",ten,ten_release,self.root/"ten10-out","bootstrap-124-1","b"*40)
            self.assertEqual(m.restore(self.store,ten_release,self.root/"ten10-again")["source_observations"],14)
            self.assertEqual(m.restore(self.store,nine_release,self.root/"nine10-again")["receipt_sha256"],old["receipt_sha256"])
            bad=json.loads(json.dumps(ten));del bad["packs"][m.OPO_NAME]
            with self.assertRaises(ValueError):m.validate_index(bad)


if __name__ == "__main__":
    unittest.main()
