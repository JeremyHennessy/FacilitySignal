"""Independent synthetic QCOR field, event, identity and candidate integrity tests."""
from pathlib import Path
import sqlite3
import tempfile
import unittest

from scripts import build_cms_qcor_hospital_regulatory as m


class QcorHospitalRegulatoryTests(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.executescript("""
          CREATE TABLE qcor_hospital_rows(
            ccn,state,row_ordinal,event_id,survey_date,survey_type,tag,description,
            tag_type,row_kind,subtype,region,release_id);
          INSERT INTO qcor_hospital_rows VALUES
            ('000001','NY',2,'ABCD01','2025-02-03','Complaint','A0000','Initial comments','Memo','memo','Short Term','2 (New York)',1),
            ('000001','NY',3,'ABCD01','2025-02-03','Complaint','A0123','Generic synthetic tag','Health','tag','Short Term','2 (New York)',1),
            ('000001','NY',4,'ABCD01','2025-02-03','Complaint','A0123','Generic synthetic tag','Health','tag','Short Term','2 (New York)',1),
            ('000002','CA',5,'ABCD02','2024-04-05','Standard','A0123','Generic synthetic tag','Health','tag','Short Term','9 (San Francisco)',1),
            ('000003','NY',6,'ABCD03','2024-04-05','Standard','A0123','Generic synthetic tag','Health','tag','Short Term','2 (New York)',1);
        """)
        self.directory={("000001","NY"):["hospital"],("000002","CA"):["hospital","rehabilitation"],
                        ("000003","CA"):["hospital"]}
        self.expected={"rows":5,"ccns":3,"events":3,"kinds":{"memo":1,"tag":4}}

    def project(self):
        return m.project(self.db,self.directory,self.expected,check_pins=False)

    def test_source_grains_and_identity_ambiguity(self):
        packs,summary=self.project()
        self.assertEqual(summary["directory_association_rows"],{
            "one_exact_ccn_state_candidate":3,"multiple_exact_ccn_state_candidates":1,"no_directory_candidate":1})
        self.assertEqual(summary["events"],3)
        r=packs[m.bucket("000001","NY")]["000001"]
        self.assertEqual(r["directory_sources"],["hospital"])
        self.assertEqual(r["rows"][0][7],"memo")
        self.assertEqual(r["rows"][1][1:],r["rows"][2][1:])
        self.assertNotEqual(r["rows"][1][0],r["rows"][2][0])
        self.assertEqual(packs[m.bucket("000003","NY")]["000003"]["directory_sources"],[])
        self.assertEqual(packs[m.bucket("000002","CA")]["000002"]["directory_sources"],["hospital","rehabilitation"])

    def test_pack_validation_and_corruption(self):
        packs,summary=self.project()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"candidate"
            m.write_candidate(out,packs,summary)
            receipt=m.verify_candidate(out,self.directory,self.expected)
            self.assertEqual(receipt["source_summary"],summary)
            self.assertEqual(receipt["narrative_fields"],0)
            self.assertFalse(receipt["public_app_deployed"])
            p=next((out/"shards").glob("*.json"))
            p.write_bytes(p.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"shard file contract"):
                m.verify_candidate(out,self.directory,self.expected)

    def test_mixed_release_unclassified_tag_and_duplicates_rejected(self):
        self.db.execute("UPDATE qcor_hospital_rows SET release_id=2 WHERE row_ordinal=3")
        with self.assertRaisesRegex(ValueError,"mixed source"):
            self.project()
        self.db.execute("UPDATE qcor_hospital_rows SET release_id=1,row_kind='memo' WHERE row_ordinal=3")
        with self.assertRaisesRegex(ValueError,"memo/deficiency"):
            self.project()
        self.db.execute("UPDATE qcor_hospital_rows SET row_kind='tag',row_ordinal=2 WHERE row_ordinal=3")
        with self.assertRaisesRegex(ValueError,"duplicate source ordinal"):
            self.project()

    def test_no_narrative_or_invented_publisher_date(self):
        self.assertIsNone(m.source_meta()["publisher_release"])
        self.assertNotIn("name",m.FIELDS)
        self.assertNotIn("address",m.FIELDS)
        self.assertNotIn("statement_of_deficiencies",m.FIELDS)
        self.db.execute("UPDATE qcor_hospital_rows SET description=? WHERE row_ordinal=3",("x"*61,))
        with self.assertRaisesRegex(ValueError,"structured text domain"):
            self.project()
