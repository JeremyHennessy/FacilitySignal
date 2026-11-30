import csv
import tempfile
import unittest
from pathlib import Path
from scripts import archive_tx_elevator_institutional as x, azure_source_archive as s

class TexasElevatorTests(unittest.TestCase):
    def row(self,**kw):
        r=dict.fromkeys(x.FIELDS,"")
        r.update(tdlr_id="1",building_number="2",decal="003",building_name="Example Hospital",address1="100 MAIN ST",
                 city="CITY",zip="75000",owner_name="PRIVATE OWNER",contact_name="PRIVATE CONTACT",
                 last_certified_inspection="01/01/2025",next_inspection="01/01/2026",equipment_type="Elevator",year_installed="2001")
        r.update(kw);return [r[k] for k in x.FIELDS]
    def test_source_projection_and_restore(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);path=root/"source.csv"
            with path.open("w",newline="",encoding="ascii") as f:
                w=csv.writer(f);w.writerows([self.row(),self.row(tdlr_id="2",building_name="Unmatched"),self.row(tdlr_id="3",address2="SUITE 1")])
            index={x.frs.identity("Example Hospital","100 MAIN ST","CITY","TX","75000"):[("hospital","TX","450001")]}
            rows,pairs,screen=x.parse(path,index)
            summary={**x.project(rows,pairs,root/"db.sqlite3"),**screen}
            self.assertEqual(summary["input_rows"],3);self.assertEqual(summary["stored_rows"],1)
            self.assertEqual(summary["confirmed_current_compliance"],0)
            self.assertEqual(x.verify(root/"db.sqlite3",summary),1)
            self.assertNotIn(b"PRIVATE OWNER",(root/"db.sqlite3").read_bytes())
            self.assertNotIn(b"100 MAIN ST",(root/"db.sqlite3").read_bytes())
    def test_bad_width_and_scope(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"a.csv";p.write_text("1,2\n",encoding="ascii")
            with self.assertRaisesRegex(ValueError,"column count"):x.parse(p,{})
        self.assertTrue(s.prefix_for(x.KEY,"a"*64))
        index,pins=x.directory()
        self.assertTrue(index);self.assertTrue(all(k[3]=="TX" for k in index));self.assertEqual(len(pins),5)
