import sqlite3
import unittest
from scripts import private_nc_fid_dossier as m

class NativeDossierTests(unittest.TestCase):
    def test_literal_not_provider_identity_and_missingness(self):
        p,d,r=m.ORDER
        groups={p:{"000001":[{"need_literal":"5","unit":"stations"}]},
                d:{"000001":[{"project_id":"A"},{"project_id":"B"}]},
                r:{"000002":[{"record_num":"X"}]}}
        parents={key:{"source_sha256":"a"*64} for key in m.ORDER}
        result=m.profile("000001",groups,parents)
        self.assertEqual([len(x["observations"]) for x in result["sources"]],[1,2,0])
        self.assertEqual(result["sources"][2]["status"],"not_observed_in_selected_edition")
        self.assertEqual(result["cms_provider_identity"],"not_established")
        self.assertEqual(result["project_equivalence"],"not_established")
        self.assertEqual(result["installed_capacity"],"not_established")
        self.assertFalse(result["public_promotion"])
        self.assertTrue(all(x["status"]=="not_observed_in_selected_edition" for x in m.profile("999999",groups,parents)["sources"]))
        with self.assertRaises(ValueError):m.profile("1",groups,parents)

    def test_history_keeps_multiplicity_and_topic_grain(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        fields=m.DECISION_FIELDS
        db.execute("CREATE TABLE decisions(fid TEXT,fid_state TEXT,source_ordinal INTEGER,"+",".join(k+" TEXT" for k in fields[1:])+")")
        db.execute("CREATE TABLE description_mentions(source_ordinal INTEGER,topic TEXT)")
        values=("2026-01","A","County","type","2026-01-01","2026-01-31","Approved")
        rows=[("000001","single_six_digit_fid",1,*values),
              ("000001","single_six_digit_fid",2,*values),
              (None,"missing",3,*values),
              ("000002","single_six_digit_fid",4,*values)]
        db.executemany("INSERT INTO decisions VALUES(?,?,?,?,?,?,?,?,?,?)",rows)
        db.executemany("INSERT INTO description_mentions VALUES(?,?)",[(1,"dialysis"),(2,"MRI"),(3,"missing"),(4,"other")])
        grouped,raw=m.indexed_history(db,"decisions",fields)
        self.assertEqual(len(raw),4)
        self.assertEqual(set(grouped),{"000001","000002"})
        self.assertEqual([x["source_ordinal"] for x in grouped["000001"]],[1,2])
        self.assertEqual(grouped["000001"][1]["description_topic_mentions"],["MRI"])
        self.assertNotIn("fid_state",grouped["000001"][0])

    def test_planning_never_reads_area_recommendations(self):
        db=sqlite3.connect(":memory:");self.addCleanup(db.close)
        db.executescript("CREATE TABLE facility_recommendations(fid_literal TEXT,page INTEGER,table_row INTEGER,county_literal TEXT,need_literal TEXT,unit TEXT);CREATE TABLE area_recommendations(fid_literal TEXT,need_literal TEXT);")
        db.execute("INSERT INTO facility_recommendations VALUES('000001',2,1,'County','5','stations')")
        db.execute("INSERT INTO area_recommendations VALUES('000002','999')")
        grouped,raw=m.indexed_planning(db)
        self.assertEqual(set(grouped),{"000001"})
        self.assertEqual(raw,[("000001","5")])
        self.assertEqual(grouped["000001"][0]["unit"],"stations")
