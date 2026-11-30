import csv
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
import sqlite3
from scripts import archive_irs_bmf as irs, azure_source_archive as storage

def row(ein,**kw):
    d=dict.fromkeys(irs.HEADER,"")
    d.update(EIN=ein,NAME="UNRETAINED NAME",ICO="UNRETAINED CONTACT",STREET="UNRETAINED STREET",CITY="UNRETAINED CITY",ZIP="00000",STATE="NY",NTEE_CD="E22",ORGANIZATION="1",FOUNDATION="12",REVENUE_AMT="-1",ASSET_AMT="0",TAX_PERIOD="202512")
    d.update(kw);return [d[k] for k in irs.HEADER]

class IRSBMFTests(unittest.TestCase):
    def fixture(self,root,rows,region=1):
        p=root/("region%d.csv"%region)
        with p.open("w",encoding="utf-8",newline="") as f:
            w=csv.writer(f);w.writerow(irs.HEADER);w.writerows(rows)
        return p
    def test_release_index(self):
        html="<p>Updated data posting date: <b>11/10/2026</b></p><p>Record Count: 1,984,891</p>"+ "".join('<a href="'+u+'">Region</a>' for u in irs.URLS)
        self.assertEqual(irs.parse_index(html)["record_count"],1984891)
        with self.assertRaises(ValueError):irs.parse_index(html.replace(irs.URLS[0],"https://example.com/a.csv"))
    def test_source_boundary(self):
        name=storage.prefix_for(irs.KEY,"a"*64)
        self.assertEqual(storage.safe(name+"/files/projection.sqlite3"),name+"/files/projection.sqlite3")
        with self.assertRaises(ValueError):storage.safe(name+"/files/source.csv")
    def test_privacy_literals_and_counts(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.fixture(root,[row("000000001"),row("000000002",NTEE_CD="A01",FOUNDATION="15"),row("000000003",STATE="",NTEE_CD="F31"),row("000000004",ORGANIZATION="0")])
            out=root/"p.sqlite3";s=irs.project([p],out,{"record_count":4})
            self.assertEqual(s["organization_observations"],1)
            self.assertEqual(s["excluded_rows"],3)
            self.assertEqual(s["literal_state_counts"]["ASSET_AMT"],{"zero_literal":1})
            with closing(sqlite3.connect(out)) as db:
                self.assertEqual(db.execute("select EIN,REVENUE_AMT,TAX_PERIOD from organizations").fetchone(),("000000001","-1","202512"))
                self.assertEqual([c[1] for c in db.execute("pragma table_info(organizations)")],irs.FIELDS+["region","source_ordinal"])
            self.assertNotIn(b"UNRETAINED",out.read_bytes())
    def test_duplicate_and_publisher_count_fail_closed(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.fixture(root,[row("000000001")]);q=self.fixture(root,[row("000000001")],2)
            with self.assertRaisesRegex(ValueError,"duplicate EIN"):irs.project([p,q],root/"a.sqlite3",{"record_count":2})
            with self.assertRaisesRegex(ValueError,"publisher record count"):irs.project([p],root/"b.sqlite3",{"record_count":2})
    def test_no_inferred_hospital(self):
        self.assertTrue(irs.selected({"FOUNDATION":"12","NTEE_CD":""}))
        self.assertTrue(irs.selected({"FOUNDATION":"15","NTEE_CD":"E11"}))
        self.assertFalse(irs.selected({"FOUNDATION":"15","NTEE_CD":"F42"}))
