import tempfile,unittest
from pathlib import Path
from scripts import archive_qcor_hha_current as q

class CurrentHHAArchive(unittest.TestCase):
    def test_exact_pins_and_roles(self):
        self.assertEqual(q.proof()["source_observations"],134770)
        self.assertIn(q.KEY,q.storage.KEYS)
        h=("CCN","Survey End Date","Unknown role","Surveyed By","Tag Level","Deficiency Tag")
        m=q.role_map(h);self.assertEqual(m,{"reported_ccn":0,"survey_authority":3,"survey_date":1,"deficiency_tag":5,"tag_level":4})
        self.assertEqual(q.header_inventory(h,m)[2]["disposition"],"held_source_field")
        with self.assertRaises(ValueError):q.role_map(("Survey Date","Survey End Date"))
    def test_explicit_fields_and_hold_roundtrip(self):
        h=("CCN","Survey End Date","Facility Name","Surveyed By","Tag Level","Deficiency Tag","Survey Event ID","Statement of Deficiencies Report")
        m=q.role_map(h);row=q.project_row(2,("330001","02/01/2024","HELD NAME","CHAP","Standard","G0123","FEB2024_TEST_01","HELD TEXT"),m)
        x=dict(zip(q.COLS,row))
        self.assertEqual(x["survey_date"],"2024-02-01");self.assertEqual(x["survey_event"],"FEB2024_TEST_01")
        self.assertEqual(x["row_kind"],"nonmemo_tag")
        self.assertEqual(x["reported_state_status"],"unresolved_header")
        self.assertNotIn("HELD NAME",str(row));self.assertNotIn("HELD TEXT",str(row))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"p.sqlite3";q.write([row],p);back,s=q.read(p,m,1)
            self.assertEqual(back,[row]);self.assertEqual(s["stored_rows"],1);self.assertFalse(s["public_promotion"])
    def test_unknown_type_and_date_and_opaque_event(self):
        m=q.role_map(("CCN","Survey Date","Deficiency Tag","Survey Event ID"))
        row=q.project_row(2,("not a provider","2020-01-01","G0000","ABC_DEF"),m);x=dict(zip(q.COLS,row))
        self.assertIsNone(x["reported_ccn"]);self.assertEqual(x["survey_date_status"],"outside_source_period")
        self.assertEqual(x["row_kind"],"unresolved_tag_kind");self.assertEqual(x["survey_event"],"ABC_DEF")
    def test_blank_and_memo_are_distinct(self):
        m=q.role_map(("Deficiency Tag","Tag Level"))
        self.assertEqual(q.project_row(2,(None,None),m)[-1],"no_tag_reported")
        self.assertEqual(q.project_row(2,("G0000","Memo"),m)[-1],"memo")
        self.assertEqual(q.project_row(2,("G0000","Standard"),m)[-1],"tag_level_conflict")
