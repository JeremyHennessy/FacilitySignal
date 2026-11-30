import csv
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from scripts import archive_irs_990_index as x, azure_source_archive as s

def row(**kw):
    r={"RETURN_ID":"001","FILING_TYPE":"EFILE","EIN":"012345678","TAX_PERIOD":"202412","SUB_DATE":"2025","TAXPAYER_NAME":"UNRETAINED NAME","RETURN_TYPE":"990","DLN":"UNRETAINED DLN","OBJECT_ID":"202510010000000001","XML_BATCH_ID":"2025_TEOS_XML_01A"}
    r.update(kw);return [r[k] for k in x.HEADER]
def fixture(root,rows,header=x.HEADER):
    p=root/"index.csv"
    with p.open("w",newline="",encoding="utf-8") as f:
        w=csv.writer(f);w.writerow(header);w.writerows(rows)
    return p
class IRS990IndexTests(unittest.TestCase):
    def test_source_scope_and_membership(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);source=fixture(p,[row(),row(EIN="999999999"),row(EIN="12345678"),row(TAX_PERIOD="202413"),row(RETURN_ID="002",RETURN_TYPE="990EZ",OBJECT_ID="202510010000000002")])
            out=p/"out.sqlite3";r=x.project(source,out,{"012345678"},2025)
            self.assertEqual(r["input_rows"],5);self.assertEqual(r["stored_rows"],2);self.assertEqual(r["distinct_matched_bmf_eins"],1)
            self.assertEqual(r["row_dispositions"],{"retained":2,"outside_pinned_bmf_cohort":1,"unrecognized_ein":1,"unrecognized_tax_period":1})
            with closing(sqlite3.connect(out)) as db:self.assertEqual(db.execute("SELECT EIN,RETURN_ID,TAX_PERIOD FROM filings ORDER BY source_ordinal").fetchall(),[("012345678","001","202412"),("012345678","002","202412")])
            self.assertNotIn(b"UNRETAINED",out.read_bytes())
            self.assertEqual(r["schedule_h_confirmed"],0)
    def test_duplicate_literal_observations_and_conflicts(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);source=fixture(p,[row(),row()])
            r=x.project(source,p/"repeat.sqlite3",{"012345678"},2025)
            self.assertEqual(r["repeated_object_observations"],1)
            source=fixture(p,[row(),row(EIN="123456789")])
            with self.assertRaisesRegex(ValueError,"conflicting"):x.project(source,p/"conflict.sqlite3",{"012345678","123456789"},2025)
    def test_header_and_year_gates(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);source=fixture(p,[row()],x.HEADER[:-1])
            with self.assertRaisesRegex(ValueError,"header"):x.project(source,p/"out.sqlite3",{"012345678"},2025)
        self.assertEqual(x.disposition(dict(zip(x.HEADER,row())),{"012345678"},2026),"unrecognized_batch_id")
    def test_archive_allowlist(self):
        base=s.prefix_for(x.KEY,"a"*64)
        self.assertEqual(s.safe(base+"/files/projection.sqlite3"),base+"/files/projection.sqlite3")
        with self.assertRaises(ValueError):s.safe(base+"/files/index.csv")

    def test_stable_head_get_length_semantics(self):
        head={"etag":'"abc"',"last_modified":"fixed","content_length":10}
        get={**head,"content_length":None}
        x.validate_download_headers(head,get,head,10)
        x.validate_download_headers(head,head,head,10)
        with self.assertRaisesRegex(ValueError,"changed"):
            x.validate_download_headers(head,{**get,"etag":'"changed"'},head,10)
        with self.assertRaisesRegex(ValueError,"changed"):
            x.validate_download_headers(head,get,{**head,"content_length":11},10)
        with self.assertRaisesRegex(ValueError,"length"):
            x.validate_download_headers(head,get,head,9)
        with self.assertRaisesRegex(ValueError,"length"):
            x.validate_download_headers(head,{**get,"content_length":11},head,10)
        unknown={**head,"content_length":None}
        with self.assertRaisesRegex(ValueError,"length"):
            x.validate_download_headers(unknown,unknown,unknown,10)
