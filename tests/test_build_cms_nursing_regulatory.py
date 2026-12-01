"""Synthetic, non-identifying archive and candidate regression fixtures."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import tempfile
import unittest

from scripts import build_cms_nursing_regulatory as m


class NursingRegulatoryProjectionTests(unittest.TestCase):
    def setUp(self):
        self.base=sqlite3.connect(":memory:")
        self.ext=sqlite3.connect(":memory:")
        self.addCleanup(self.base.close);self.addCleanup(self.ext.close)
        self.providers={"000001":"NY","000002":"CA","000003":"NY"}
        self.expected={"health_citations":2,"fire_citations":1,"survey_dates":2,"survey_summary":1,"penalties":2}
        self.base.executescript("""
          CREATE TABLE facilities(dataset,ccn,state);
          CREATE TABLE current_release(dataset,release_id);
          CREATE TABLE findings(dataset,row_hash,ccn,state,survey_date,survey_type,tag,category,description,severity,
                                correction_status,correction_date,release_id);
          INSERT INTO current_release VALUES('nursing-health',1),('nursing-fire',2);
          INSERT INTO findings VALUES
            ('nursing-health','x','000001','NY','2025-01-02','Health','F0001','Synthetic category','Generic synthetic tag','D',
             'Deficient, Provider has Plan of Correction','',1),
            ('nursing-health','y','000001','NY','2025-01-02','Health','F0001','Synthetic category','Generic synthetic tag','D',
             'Deficient, Provider has Plan of Correction','',1),
            ('nursing-fire','z','000001','NY','2025-01-03','Fire Safety','K0002','Synthetic fire','Generic synthetic fire tag','J',
             'Uninterpreted source code','2026-11-01',2);
        """)
        self.base.executemany("INSERT INTO facilities VALUES('nursing',?,?)",self.providers.items())
        self.ext.executescript("""
          CREATE TABLE inspection_dates(ordinal,ccn,cycle,processing,kind,date1,date2,health_count,fire_count,link_state);
          CREATE TABLE survey_summary(ordinal,ccn,cycle,processing,kind,date1,date2,health_count,fire_count,link_state);
          CREATE TABLE penalty(row_number,ccn,state,penalty_date,kind,fine_id,fine_amount,denial_start,denial_days,processing_date,link_state);
          INSERT INTO inspection_dates VALUES
            (1,'000001',1,'2026-10-01','Health Standard','2025-01-02',NULL,NULL,NULL,'ccn_present'),
            (2,'000001',1,'2026-10-01','Fire Safety Standard','2025-01-02',NULL,NULL,NULL,'ccn_present');
          INSERT INTO survey_summary VALUES
            (1,'000001',1,'2026-10-01','source_summary','2025-01-02',NULL,0,NULL,'same_state');
          INSERT INTO penalty VALUES
            (1,'000001','NY','2025-01-02','Fine','123',1000,NULL,NULL,'2026-10-01','same_state'),
            (2,'000001','NY','2025-01-02','Payment Denial',NULL,NULL,'2025-01-03',0,'2026-10-01','same_state');
        """)
    def build(self):
        return m.project(self.base,self.ext,self.providers,self.expected,check_pins=False)

    def test_all_grains_same_day_duplicates_and_missingness(self):
        packs=self.build()
        p=packs[m.bucket("000001","NY")]["000001"]
        self.assertEqual(p["health_citations"][0],p["health_citations"][1])
        self.assertEqual(p["health_citations"][0][7],"source_reports_plan")
        self.assertEqual(p["fire_citations"][0][6],"Uninterpreted source code")
        self.assertEqual(p["fire_citations"][0][7:],[ "unmapped","2026-11-01","after_release"])
        self.assertEqual(len(p["survey_dates"]),2)
        self.assertEqual(p["survey_summary"][0][4:6],[0,None])
        self.assertEqual(p["penalties"][0][3:5],["123",1000])
        self.assertEqual(p["penalties"][1][4:7],[None,"2025-01-03",0])
        self.assertTrue(all(not rows for rows in packs[m.bucket("000002","CA")]["000002"].values()))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"candidate"
            sha=m.write_candidate(root,packs,self.providers,self.expected)
            report=m.verify_candidate(root,self.providers,self.expected)
            self.assertEqual(report["manifest_sha256"],sha)
            self.assertEqual(report["total_source_rows"],8)
            self.assertEqual(report["provider_records"],3)
            self.assertEqual(report["raw_archive_files"],0)

    def test_wrong_state_mixed_release_or_population_rejected(self):
        self.base.execute("UPDATE findings SET state='CA' WHERE row_hash='x'")
        with self.assertRaisesRegex(ValueError,"membership"):
            self.build()
        self.base.execute("UPDATE findings SET state='NY',release_id=9 WHERE row_hash='x'")
        with self.assertRaisesRegex(ValueError,"mixed citation"):
            self.build()
        self.base.execute("UPDATE findings SET release_id=1 WHERE row_hash='x'")
        self.ext.execute("DELETE FROM penalty WHERE row_number=1")
        with self.assertRaisesRegex(ValueError,"population reconciliation"):
            self.build()

    def test_candidate_hash_and_field_allowlist(self):
        packs=self.build()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"candidate"
            m.write_candidate(root,packs,self.providers,self.expected)
            shard=next((root/"shards").glob("*.json"))
            shard.write_bytes(shard.read_bytes()+b" ")
            with self.assertRaisesRegex(ValueError,"shard path or size"):
                m.verify_candidate(root,self.providers,self.expected)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"candidate"
            m.write_candidate(root,packs,self.providers,self.expected)
            (root/"unexpected.sqlite3").write_bytes(b"not a real archive")
            with self.assertRaisesRegex(ValueError,"unexpected candidate files"):
                m.verify_candidate(root,self.providers,self.expected)

    def test_unqualified_values_rejected_and_duplicate_ordinals(self):
        self.base.execute("UPDATE findings SET severity='A' WHERE row_hash='x'")
        with self.assertRaisesRegex(ValueError,"severity code"):
            self.build()
        self.base.execute("UPDATE findings SET severity='D' WHERE row_hash='x'")
        packs=self.build()
        p=packs[m.bucket("000001","NY")]["000001"]
        p["survey_dates"][1][0]=p["survey_dates"][0][0]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"candidate"
            m.write_candidate(root,packs,self.providers,self.expected)
            with self.assertRaisesRegex(ValueError,"duplicate source ordinal"):
                m.verify_candidate(root,self.providers,self.expected)
        row=p["health_citations"][0][:]
        row[7]="source_reports_date_of_correction"
        with self.assertRaisesRegex(ValueError,"correction evidence"):
            m.validate_row("health_citations",row)
