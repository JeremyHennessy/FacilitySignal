import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from scripts import archive_oig_leie_institutional as m

def row(**kwargs):
    v=dict(zip(m.COLS,(1,"SYNTHETIC HOSPITAL LLC","EXAMPLE","TX","1128a1","1128(a)(1)","documented_authority_form","2023-01-01","valid",None,"zero_sentinel_unqualified",None,"unqualified",None,"blank")))
    v.update(kwargs)
    return tuple(v[x] for x in m.COLS)

class TestArchive(unittest.TestCase):
    def test_documented_codes(self):
        for raw,expected in (("1128a1","1128(a)(1)"),("1128B8A","1128(b)(8)(A)"),("1128(b)(13)","1128(b)(13)"),("1156","1156")):
            self.assertEqual(m.code_field(raw),(raw,expected,"documented_authority_form"))
        for raw in ("1128b17","arbitrary text","1128--a1"):
            self.assertEqual(m.code_field(raw),(None,None,"unqualified"))
    def test_zero_not_date(self):
        for raw in ("0","00000000","0000"):
            self.assertEqual(m.date_field(raw),(None,"zero_sentinel_unqualified"))
        self.assertEqual(m.date_field("20240229"),("2024-02-29","valid"))
        self.assertEqual(m.date_field("20230229"),(None,"unqualified"))
    def test_sqlite_roundtrip(self):
        with patch.dict(m.PIN,{"candidate_rows":1}):
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/"projection.sqlite3"
                result=m.write_db(path,[row()])
                self.assertEqual(m.read_db(path),[row()])
                self.assertEqual(result["stored_rows"],1)
                self.assertFalse(result["public_promotion"])
                self.assertNotIn("SYNTHETIC",str(result))
    def test_reject_unqualified_values(self):
        with patch.dict(m.PIN,{"candidate_rows":1}):
            for value in (row(business_name="UNCLASSIFIED"),row(exclusion_date="2023-02-30"),row(exclusion_code_literal="1128b17"),
                          row(reinstatement_date="2024-01-01"),row(reported_state="XX"),row(source_ordinal=0)):
                with self.assertRaises(Exception):m.summarize([value])
    def test_pin_guard(self):
        with self.assertRaises(Exception):m.project(b"not the exact qualified source")

if __name__=="__main__":
    unittest.main()
