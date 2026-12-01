import csv
import tempfile
import sqlite3
import unittest
from pathlib import Path
from contextlib import closing

from scripts import archive_cms_hpt_enforcement as m


class HPTArchiveTests(unittest.TestCase):
    def test_exact_edition_and_catalog_scope(self):
        dataset = {"title": m.TITLE, "accessLevel":"public","license":"https://www.usa.gov/government-works",
                   "distribution":[{"format":"API","accessURL":m.API,"temporal":"2026-07-01/2026-07-31"},
                                   {"format":"CSV","downloadURL":"https://data.cms.gov/fixture.csv","temporal":"2026-07-01/2026-07-31"}]}
        self.assertEqual(m.select({"dataset":[dataset]})["version"],m.VERSION)
        with self.assertRaises(ValueError):
            m.select({"dataset":[{**dataset,"accessLevel":"restricted"}]})
        with self.assertRaises(ValueError):
            m.select({"dataset":[{**dataset,"distribution":[{**dataset["distribution"][0],"accessURL":"https://data.cms.gov/other"}]}]})

    def test_projection_preserves_repeated_cases_unknown_actions_and_exact_candidates(self):
        docs={"hospital":{"records":[{"name":"Example Hospital","address":"100 Main Street","city":"Example","state":"NY","ccn":"000001"}]},
              "rehabilitation":{"records":[{"name":"Example Hospital","address":"100 Main Street","city":"Example","state":"NY","ccn":"000002"}]}}
        directory=m.directory_map(docs)
        row=["case-001","EXAMPLE Hospital","100 Main Street","Example","NY","Warning Notice","2026-07-01"]
        rows=[row,row,["case-001","Example Hospital","100 Main St","Example","NY","Appealed","07/08/2026"],
              ["case-002","","","Example","NY","Unqualified source action",""]]
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);src=p/"data.csv";db=p/"projection.sqlite3"
            with src.open("w",newline="",encoding="utf-8") as out:
                writer=csv.writer(out);writer.writerow(m.FIELDS);writer.writerows(rows)
            result=m.project(src,db,directory,4,"utf-8",list(m.FIELDS))
            self.assertEqual(result,m.reconcile(db,directory,4))
            self.assertEqual(result["distinct_nonblank_case_ids"],2)
            self.assertEqual(result["exact_duplicate_row_excess"],1)
            self.assertEqual(result["candidate_relationships"],4)
            self.assertEqual(result["directory_association_rows"],{"multiple_exact_candidates":2,"no_exact_candidate":1,"missing_identity_fields":1})
            self.assertEqual(result["action_categories"],{"Warning Notice":2,"Appealed":1,"unqualified_literal":1})
            self.assertEqual(result["action_date_states"],{"iso":2,"ambiguous":1,"blank":1})
            self.assertNotIn("Unqualified source action",str(result))
            with closing(sqlite3.connect(db)) as conn,conn:
                conn.execute("UPDATE observations SET action='CAP Request' WHERE ordinal=1")
            with self.assertRaises(ValueError):
                m.reconcile(db,directory,4)

    def test_reject_bad_width_and_population(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);src=p/"data.csv"
            with src.open("w",newline="") as out:
                writer=csv.writer(out);writer.writerow(m.FIELDS);writer.writerow(["missing"])
            with self.assertRaises(ValueError):
                m.project(src,p/"bad.sqlite3",{},1,"utf-8",m.FIELDS)


if __name__=="__main__":
    unittest.main()
