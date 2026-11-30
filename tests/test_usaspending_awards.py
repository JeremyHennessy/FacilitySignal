import tempfile
import unittest
from pathlib import Path
from decimal import Decimal
from unittest.mock import patch
from scripts import archive_usaspending_awards as x, azure_source_archive as s

def row(**kw):
    r={"generated_internal_id":"CONT_AWD_123","Award ID":"123","Awarding Agency":x.AGENCIES["va"],
       "Awarding Sub Agency":"Public subagency","Base Obligation Date":"2026-10-15",
       "Start Date":"2026-10-16","End Date":None,"Award Amount":Decimal("123.45"),"Contract Award Type":"Delivery Order",
       "Place of Performance State Code":"AL","Place of Performance Country Code":"USA",
       "NAICS":{"code":"561210","description":"Unretained description"},"PSC":{"code":"S216","description":"Unretained description"},
       "Recipient Name":"DO NOT RETAIN"}
    r.update(kw);return r

class SpendingArchiveTests(unittest.TestCase):
    def test_projection_and_recovery(self):
        values=[x.project_row(row(),"va",x.MONTH_START,x.MONTH_END),
                x.project_row(row(**{"generated_internal_id":"CONT_AWD_456","Award Amount":None,"NAICS":None}),"va",x.MONTH_START,x.MONTH_END)]
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"projection.sqlite3";summary=x.project(values,"va",path)
            self.assertEqual(x.verify(path,"va",summary),2)
            self.assertEqual(summary["amount_states"],{"positive":1,"missing":1})
            self.assertEqual(summary["classification_code_presence"]["naics_present"],1)
            self.assertNotIn(b"DO NOT RETAIN",path.read_bytes())
            self.assertNotIn(b"Unretained description",path.read_bytes())
            self.assertEqual(summary["confirmed_facility_relationships"],0)
    def test_scope_and_duplicate(self):
        with self.assertRaisesRegex(ValueError,"department"):x.project_row(row(**{"Awarding Agency":x.AGENCIES["hhs"]}),"va",x.MONTH_START,x.MONTH_END)
        with self.assertRaisesRegex(ValueError,"date mismatch"):x.project_row(row(**{"Base Obligation Date":"2026-09-30"}),"va",x.MONTH_START,x.MONTH_END)
        with self.assertRaisesRegex(ValueError,"amount"):x.project_row(row(**{"Award Amount":"123"}),"va",x.MONTH_START,x.MONTH_END)
        r=x.project_row(row(),"va",x.MONTH_START,x.MONTH_END)
        with self.assertRaisesRegex(ValueError,"uniqueness"):x.summarize([r,r],"va")
    def test_partition_and_page_count(self):
        with patch.object(x,"MAX_PART",2),patch.object(x,"count",side_effect=[(2,"a"),(1,"b")]):
            self.assertEqual(x.partition("va","2026-10-01","2026-10-02",3),
                             [("2026-10-01","2026-10-01",2),("2026-10-02","2026-10-02",1)])
        with patch.object(x,"request",return_value=({"results":[row()],"page_metadata":{"page":1,"hasNext":True}},"a")):
            with self.assertRaisesRegex(ValueError,"page membership"):x.page("va",x.MONTH_START,x.MONTH_END,1,1)
    def test_archive_allowlist(self):
        self.assertTrue(s.prefix_for(x.KEY,"a"*64))
        self.assertEqual(x.filters("va",x.MONTH_START,x.MONTH_END)["time_period"][0]["date_type"],"new_awards_only")
