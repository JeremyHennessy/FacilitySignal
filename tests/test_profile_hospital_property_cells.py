import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from scripts import profile_hospital_property_cells as p

class HospitalPropertyLocalProfileTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.parent = self.make(p.PARENT, "publisher",
            "CREATE TABLE reports(source_year TEXT,report_key TEXT,numeric_rows INTEGER)",
            [("2024","fixture-a",2),("2024","fixture-b",2),("2024","fixture-c",0)], 3)
        self.shards = []
        for lo, hi, rows in [
            (1,2,[("2024",1,"fixture-a","A000000","00600","00100","0","zero"),
                  ("2024",2,"fixture-b","A000000","00600","00100","-1","negative")]),
            (3,4,[("2024",3,"fixture-a","A000000","00600","00100","5","positive"),
                  ("2024",4,"fixture-b","S300002","03300","00400","","blank")])]:
            key = f"hcris-hospital-2024-numeric-{lo:08}-{hi:08}"
            shard = self.make(key,"supplemental_numeric",
                "CREATE TABLE numeric_cells(source_year TEXT,ordinal INTEGER,report_key TEXT,worksheet TEXT,line TEXT,col TEXT,value_text TEXT,value_state TEXT)",
                rows,2)
            shard.update(ordinal_start=lo,ordinal_end=hi,parent_database_sha256=self.parent["files"][0]["sha256"])
            self.shards.append(shard)

    def make(self,key,kind,schema,rows,n):
        path=self.root/key
        path.mkdir()
        db=sqlite3.connect(path/"projection.sqlite3")
        db.execute(schema)
        table=schema.split()[2].split("(")[0]
        db.executemany("INSERT INTO "+table+" VALUES("+",".join("?" for _ in rows[0])+")",rows)
        db.commit()
        db.close()
        (path/"audit.json").write_text("{}")
        return {"key":key,"kind":kind,"source_sha256":p.SOURCE,"observations":n,
                "files":[{"path":f,"bytes":(path/f).stat().st_size,"sha256":p.sha(path/f)} for f in ("projection.sqlite3","audit.json")]}

    def run_profile(self):
        return p.profile(self.root,self.parent,self.shards,expected_rows=4,expected_reports=3)

    def test_dispositions_and_privacy(self):
        out=self.run_profile()
        self.assertEqual(len(out["measures"]),29)
        self.assertEqual(out["measures"]["A:6:1"]["report_dispositions"],{"absent":1,"multiple_cells":1,"negative":1})
        self.assertEqual(out["measures"]["S3II:33:4"]["report_dispositions"],{"absent":2,"blank":1})
        self.assertEqual(out["worksheet_a_accounting"]["A:6:1+2=3"],
            {"ambiguous_multiple_cells":1,"incomplete_absent":2})
        self.assertEqual(len(out["worksheet_a_accounting"]),5)
        self.assertNotIn("fixture-",json.dumps(out))
        self.assertFalse(out["public_promotion"])

    def test_checksum_failure(self):
        (self.root/self.shards[0]["key"]/"audit.json").write_text("changed")
        with self.assertRaisesRegex(ValueError,"checksum"):
            self.run_profile()

    def test_incomplete_shard_set(self):
        self.shards.pop()
        with self.assertRaisesRegex(ValueError,"whole member"):
            self.run_profile()

    def test_numeric_states(self):
        self.assertEqual(p.value_state("-0.0"),"zero")
        self.assertEqual(p.value_state(".12"),"positive")
        with self.assertRaisesRegex(ValueError,"syntax"):
            p.value_state("1e3")

    def test_accounting_gate(self):
        for inputs, expected in [
            ([["1.20"],["-0.2"],["1"]],"equal"),
            ([["0"],["2"],["3"]],"different"),
            ([["0"],[],["0"]],"incomplete_absent"),
            ([["0"],[""],["0"]],"incomplete_blank"),
            ([["1","1"],["2"],["3"]],"ambiguous_multiple_cells"),
            ([["999999999999999999999999999999.000000000001"],["0.000000000001"],
              ["999999999999999999999999999999.000000000002"]],"equal"),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(p.accounting_disposition(inputs),expected)
