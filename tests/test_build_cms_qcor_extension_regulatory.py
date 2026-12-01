"""Synthetic source-key and real pinned aggregate contract tests."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts import build_cms_qcor_extension_regulatory as m


class QcorExtensionRegulatoryTests(unittest.TestCase):
    def setUp(self):
        self.base=sqlite3.connect(":memory:");self.ext=sqlite3.connect(":memory:")
        self.addCleanup(self.base.close);self.addCleanup(self.ext.close)
        self.ext.executescript("""
          CREATE TABLE qcor_provider_rows(source_id,ordinal,ccn,event,day,kind);
          INSERT INTO qcor_provider_rows VALUES
            ('FS-023',2,'010001','AAAA01','2025-02-03','memo'),
            ('FS-023',3,'010001','AAAA01','2025-02-03','nonmemo_tag'),
            ('FS-023',4,'010002','AAAA02','2025-02-03','nonmemo_tag'),
            ('FS-024',2,'010001','AAAA01','2025-02-03','nonmemo_tag'),
            ('FS-025',2,'01C1234567','AAAA03','2024-03-04','memo'),
            ('FS-032',2,'010001','AAAA04','2024-03-04','memo'),
            ('FS-032',3,'010003','AAAA05','2024-03-04','nonmemo_tag');
        """)
        expected={"FS-023":{"rows":3,"ccns":2,"events":2,"kinds":{"memo":1,"nonmemo_tag":2}},
                  "FS-024":{"rows":1,"ccns":1,"events":1,"kinds":{"nonmemo_tag":1}},
                  "FS-025":{"rows":1,"ccns":1,"events":1,"kinds":{"memo":1}},
                  "FS-032":{"rows":2,"ccns":2,"events":2,"kinds":{"memo":1,"nonmemo_tag":1}}}
        self.pins={s:{"source_sha256":"a"*64,"expected":v,"fields":m.FIELDS} for s,v in expected.items()}
        self.directory={("hospital","010001"):["AL"],("hospital","010002"):["AL","NY"],
                        ("home-health","010001"):["CA"]}

    def build(self):
        return m.project(self.base,self.ext,self.pins,self.directory,check_pins=False)

    def test_all_real_archive_source_pins(self):
        pins=m.source_pins()
        self.assertEqual(set(pins),set(m.FAMILIES))
        self.assertEqual(sum(x["expected"]["rows"] for x in pins.values()),628073)
        self.assertTrue(all(x["publisher_release"] is None for x in pins.values()))
        self.assertEqual(set(k for k,v in pins.items() if v["directory_candidate_family"]),{"FS-023","FS-032"})

    def test_source_scoped_rows_and_no_invented_state(self):
        packs,summary=self.build()
        for sid,ccn,links in [
            ("FS-023","010001",[["hospital","AL"]]),
            ("FS-023","010002",[["hospital","AL"],["hospital","NY"]]),
            ("FS-024","010001",[]),
            ("FS-025","01C1234567",[]),
            ("FS-032","010001",[["home-health","CA"]]),
            ("FS-032","010003",[]),
        ]:
            item=packs[m.bucket(sid,ccn)][ccn]
            self.assertEqual(item["directory_candidates"],links)
            self.assertTrue(all(len(row)==4 for row in item["rows"]))
        self.assertEqual(summary["FS-023"]["events"],2)
        self.assertEqual(summary["FS-023"]["directory_association_rows"],{"one_ccn_only_candidate":2,"multiple_ccn_only_candidates":1})
        self.assertEqual(summary["FS-024"]["directory_association_rows"],{"no_applicable_directory_family":1})
        self.assertEqual(summary["FS-032"]["directory_association_rows"],{"one_ccn_only_candidate":1,"no_ccn_candidate":1})
        self.assertNotIn("state",m.FIELDS)
        self.assertNotIn("tag",m.FIELDS)

    def test_exact_manifest_and_corruption(self):
        packs,summary=self.build()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"candidate"
            m.write_candidate(out,packs,summary,self.pins)
            receipt=m.verify_candidate(out,self.pins,self.directory)
            self.assertEqual(receipt["source_rows"],7)
            self.assertEqual(receipt["source_state_fields"],0)
            self.assertFalse(receipt["public_app_deployed"])
            path=next((out/"shards").glob("*.json"))
            path.write_bytes(path.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"shard contract"):
                m.verify_candidate(out,self.pins,self.directory)

    def test_duplicate_and_invalid_source_key_rejected(self):
        self.ext.execute("UPDATE qcor_provider_rows SET ordinal=2 WHERE source_id='FS-023' AND ordinal=3")
        with self.assertRaisesRegex(ValueError,"duplicate source ordinal"):self.build()
        self.ext.execute("UPDATE qcor_provider_rows SET ordinal=3 WHERE source_id='FS-023' AND kind='nonmemo_tag' AND ccn='010001'")
        self.ext.execute("UPDATE qcor_provider_rows SET ccn='01X1234567' WHERE source_id='FS-025'")
        with self.assertRaisesRegex(ValueError,"source provider key"):self.build()
