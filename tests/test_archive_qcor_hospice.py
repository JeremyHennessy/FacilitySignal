import tempfile
import unittest
from datetime import datetime
from pathlib import Path
import sqlite3
from contextlib import closing
from scripts import archive_qcor_hospice as q

def fixture(**kw):
    values=["010001","PRIVATE NAME","PRIVATE ADDRESS","PRIVATE CITY","NY","12345","Region","Certified",
            "State Agency","Recertification",datetime(2025,1,1),"ABC123","2","L1234","PRIVATE DESCRIPTION",
            "PRIVATE CFR","Standard","Yes"]+["PRIVATE NARRATIVE"]*11
    for k,v in kw.items():values[q.FIELDS[k]]=v
    return values

class HospiceStructuredArchive(unittest.TestCase):
    def test_exact_proof(self):
        self.assertEqual(q.proof()["source_data_rows"],89041)
        self.assertEqual(len(q.COLS),24)
    def test_sa_revisit_and_minimization(self):
        row=q.project_row(2,fixture());d=dict(zip(q.COLS,row))
        self.assertEqual(d["survey_visit"],"2")
        self.assertEqual(d["certification_status"],"Certified")
        self.assertEqual(d["row_kind"],"nonmemo_tag")
        self.assertNotIn("PRIVATE",repr(row))
        self.assertEqual(d["immediate_jeopardy"],"Yes")
    def test_ao_hold_pending_and_memo(self):
        row=q.project_row(2,fixture(reported_ccn="Pending",survey_authority="CHAP",deficiency_tag="L9999",tag_level="Memo"))
        d=dict(zip(q.COLS,row))
        self.assertEqual(d["reported_ccn_status"],"pending")
        self.assertEqual(d["survey_visit_status"],"authority_scope_held")
        self.assertEqual(d["certification_status_status"],"authority_scope_held")
        self.assertEqual(d["row_kind"],"memo")
        self.assertEqual(q.summarize([row],1)["qualified_source_scoped_event_keys"],0)
    def test_unknown_domain_and_outside_date(self):
        row=q.project_row(2,fixture(reported_ccn="PRIVATE BAD",survey_end_date=datetime(2026,10,1),deficiency_tag="PRIVATE TAG",tag_level="PRIVATE LEVEL"))
        self.assertNotIn("PRIVATE",repr(row))
        d=dict(zip(q.COLS,row));self.assertEqual(d["reported_ccn_status"],"unqualified_literal")
        self.assertEqual(d["survey_end_date_status"],"outside_dictionary_period")
        self.assertEqual(d["row_kind"],"unqualified_tag")
    def test_conflict_and_no_tag(self):
        self.assertEqual(q.project_row(2,fixture(deficiency_tag="L0000"))[-1],"tag_level_conflict")
        self.assertEqual(q.project_row(2,fixture(deficiency_tag=None,tag_level=None))[-1],"no_tag_reported")
    def test_roundtrip_and_tamper(self):
        rows=[q.project_row(2,fixture()),q.project_row(3,fixture())]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"projection.sqlite3";q.write(rows,p)
            result,summary=q.read(p,{"source_data_rows":2})
            self.assertEqual(result,rows);self.assertEqual(summary["stored_rows"],2)
            self.assertEqual(summary["qualified_source_scoped_event_keys"],1)
            self.assertNotIn(b"PRIVATE",p.read_bytes())
            with closing(sqlite3.connect(p)) as db:
                db.execute("CREATE TABLE extra(x TEXT)");db.commit()
            with self.assertRaises(ValueError):q.read(p,{"source_data_rows":2})
    def test_storage_boundary(self):
        prefix=q.storage.prefix_for(q.KEY,q.DIGEST)
        self.assertTrue(prefix.endswith(q.DIGEST))
        with self.assertRaises(ValueError):q.storage.safe(prefix+"/files/source.xlsx")
