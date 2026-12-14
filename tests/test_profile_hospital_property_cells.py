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

    def test_exact_period_direct_cells_in_same_shard_pass(self):
        name = "Contract Labor: Direct Patient Care"
        self.assertEqual(p.direct_cells()[("S300002","01100","00400")], name)
        # One base, one subscript, one noncohort observation and one absent base.
        for i, pin in enumerate(self.shards):
            path = self.root/pin["key"]/"projection.sqlite3"
            db = sqlite3.connect(path)
            with db:
                db.execute("UPDATE numeric_cells SET worksheet='S300002',line='01100',col='00400'")
                if i:
                    db.execute("UPDATE numeric_cells SET line='01101'")
            db.close()
            for blob in pin["files"]:
                if blob["path"]=="projection.sqlite3":
                    blob.update(bytes=path.stat().st_size,sha256=p.sha(path))
        values = {k:{m:None for m in p.direct_cells().values()} for k in ("fixture-a","fixture-c")}
        values["fixture-a"][name]="0.00"
        out=p.profile(self.root,self.parent,self.shards,expected_rows=4,expected_reports=3,
                      recovery=(set(values),{}),matched_puf=values)
        self.assertEqual(out["matched_report_parity"][name],
                         {"zero":{"equal_decimal":1},"stored_null_unresolved":{"archive_absent":1}})
        self.assertFalse(out["monetary_scale_qualified"])
        self.assertNotIn("fixture-",json.dumps(out))
        with self.assertRaisesRegex(ValueError,"same verified reports"):
            p.profile(self.root,self.parent,self.shards,expected_rows=4,expected_reports=3,
                      recovery=({"fixture-c"},{}),matched_puf=values)

    def test_explicit_amount_or_missing(self):
        for x,obs,want in [(None,[],"archive_absent"),(None,[""],"archive_blank"),
                           (None,["-0"],"archive_zero"),(None,["1"],"archive_nonzero"),
                           ("3",["3","3"],"multiple_cells"),("3",["3.01"],"different_decimal"),
                           ("-3.0",["-3"],"equal_decimal"),("0",[],"archive_absent")]:
            self.assertEqual(p.direct_disposition(x,obs),want)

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

    def test_candidate_subscript_full_profile(self):
        # Separate pinned synthetic archive: exact source ordinals and all parent totals.
        self.root = Path(self.temp.name)/"subscript"
        self.root.mkdir()
        self.parent = self.make(p.PARENT,"publisher",
            "CREATE TABLE reports(source_year TEXT,report_key TEXT,numeric_rows INTEGER)",
            [("2024","fixture-a",2),("2024","fixture-b",3),("2024","fixture-c",2),
             ("2024","fixture-d",1),("2024","fixture-e",7)],5)
        observations = [
            ("fixture-a","A000000","00600","00300","1","positive"),
            ("fixture-b","A000000","00600","00300","0","zero"),
            ("fixture-b","A000000","00601","00300","2","positive"),
            ("fixture-b","A000000","00601","00300","-2","negative"),
            ("fixture-c","A000000","00600","00301","","blank"),
            ("fixture-c","A000000","00601","00302","1","positive"),
            ("fixture-a","A000000","00601","00100","1","positive"),
            ("fixture-d","S300002","03301","00400","0","zero"),
            ("fixture-e","A000000","01101","00300","1","positive"),
            ("fixture-e","A000000","00601","00500","1","positive"),
            ("fixture-e","A000000","0060X","00300","1","positive"),
            ("fixture-e","A000000","006000","00300","1","positive"),
            ("fixture-e","A000000","00601","0030X","1","positive"),
            ("fixture-e","A000000","00601","003000","1","positive"),
            ("fixture-e","S300001","03301","00400","1","positive"),
        ]
        self.shards = []
        for lo,hi in [(1,3),(4,15)]:
            shard=self.make(f"hcris-hospital-2024-numeric-{lo:08}-{hi:08}","supplemental_numeric",
                "CREATE TABLE numeric_cells(source_year TEXT,ordinal INTEGER,report_key TEXT,worksheet TEXT,line TEXT,col TEXT,value_text TEXT,value_state TEXT)",
                [("2024",n,*observations[n-1]) for n in range(lo,hi+1)],hi-lo+1)
            shard.update(ordinal_start=lo,ordinal_end=hi,parent_database_sha256=self.parent["files"][0]["sha256"])
            self.shards.append(shard)
        out=p.profile(self.root,self.parent,self.shards,expected_rows=15,expected_reports=5)
        sub=out["candidate_subscript_coverage"]
        self.assertEqual(len(sub["by_base_coordinate"]),29)
        self.assertEqual(len(sub["by_candidate_line"]),8)
        m=sub["by_base_coordinate"]["A:6:3"]
        self.assertEqual(m["coverage"],{"base_only":1,"subscript_only":1,"both":1,"neither":2})
        self.assertEqual(sub["by_candidate_line"]["A000000:00600"],
                         {"base_only":0,"subscript_only":1,"both":2,"neither":2})
        self.assertEqual(sub["by_candidate_line"]["S300002:03300"],
                         {"base_only":0,"subscript_only":1,"both":0,"neither":4})
        exact=m["exact_subscript_coordinates"]
        self.assertEqual([x["coordinate"] for x in exact],
                         [["A000000","00600","00301"],["A000000","00601","00300"],["A000000","00601","00302"]])
        self.assertEqual(exact[0]["report_dispositions"],{"absent":4,"blank":1})
        self.assertEqual(exact[1]["report_dispositions"],{"absent":4,"multiple_cells":1})
        self.assertEqual(exact[1]["observations"],2)
        self.assertEqual(exact[2]["report_dispositions"],{"absent":4,"positive":1})
        self.assertEqual(out["measures"]["A:6:3"]["report_dispositions"],{"absent":3,"positive":1,"zero":1})
        self.assertEqual(out["worksheet_a_accounting"]["A:6:1+2=3"],{"incomplete_absent":5})
        self.assertNotIn("fixture-",json.dumps(out))
        self.assertFalse(out["public_promotion"])
        self.assertFalse(out["commercial_reuse_cleared"])

    def test_verified_cohort_join_never_combines_label_states_or_units(self):
        recovery = ({"fixture-a", "fixture-b"}, {("fixture-a", "00600"): "standard_code_candidate"})
        out = p.profile(self.root, self.parent, self.shards, expected_rows=4, expected_reports=3,
                        recovery=recovery)
        coverage = out["period_and_code_coverage"]
        self.assertEqual(coverage["reports_outside_scope"], 1)
        self.assertEqual(coverage["amounts_released"], 0)
        self.assertEqual(coverage["base_coordinate_coverage"]["A:6:1"],
                         {"standard_code_candidate": {"multiple_cells": 1},
                          "no_base_label": {"negative": 1}})
        self.assertEqual(coverage["base_coordinate_coverage"]["S3II:33:4"],
                         {"separate_wage_index_coordinate": {"absent": 1, "blank": 1}})
        self.assertNotIn("fixture-", json.dumps(out))
        self.assertFalse(out["monetary_scale_qualified"])
        with self.assertRaisesRegex(ValueError, "unknown three-way"):
            p.joined_coverage({"a"}, {}, {"b"}, {})
