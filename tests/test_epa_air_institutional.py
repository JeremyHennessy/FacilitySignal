import csv,io,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from scripts import archive_epa_air_institutional as m

class AirTests(unittest.TestCase):
    def test_industry_and_key(self):
        self.assertEqual(m.industry("622110; 621111|623110"),{"622110","621111","623110"})
        for bad in ("", "622110a", "62211", "622110 12", "NAICS: 622110"):self.assertIsNone(m.industry(bad))
        self.assertIsNone(m.key("unsafe key"))
    def test_projection_and_conflict(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"s.zip";out=Path(d)/"p.sqlite3"
            idx={m.frs.identity("Example Hospital","12 Main St","Albany","NY","12201"):[("hospital","NY","330001")]}
            base=dict(zip(m.IDENTITY,["Example Hospital","12 Main St","Albany","NY","12201"]))
            def write(z,name,fields,rows):
                buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=fields);w.writeheader();w.writerows(rows);z.writestr(name,buf.getvalue())
            row={**base,"PGM_SYS_ID":"NY001","FACILITY_TYPE_CODE":"COR","NAICS_CODES":"622110"}
            conflict={**row,"PGM_SYS_ID":"NY002"}
            individual={**row,"PGM_SYS_ID":"NY003","FACILITY_TYPE_CODE":"IND"}
            with zipfile.ZipFile(path,"w") as z:
                write(z,m.FAC,m.FAC_FIELDS,[row,row,conflict,{**conflict,"STREET_ADDRESS":"other"},individual])
                for table,date in m.DATE_FIELDS.items():
                    write(z,table,("PGM_SYS_ID",date),[{"PGM_SYS_ID":"NY001",date:"01/15/2025"},{"PGM_SYS_ID":"NY002",date:"01/15/2025"},{"PGM_SYS_ID":"NY003",date:"01/15/2025"},{"PGM_SYS_ID":"NY001",date:""}])
            tables,screen=m.scan(path,idx);s=m.project(tables,out)
            self.assertEqual(screen["conflicting_program_keys_excluded"],1)
            self.assertEqual(s["stored_rows"],1);self.assertEqual(s["candidate_pair_rows"],1)
            self.assertEqual(s["historical_table_year_count_rows"],2*len(m.DATE_FIELDS))
            self.assertEqual(s["child_source_rows_missing_or_unresolved_date"],{"missing":len(m.DATE_FIELDS)})
            self.assertEqual(s["confirmed_current_compliance"],0);self.assertFalse(s["public_promotion"])
            self.assertNotIn(b"Example Hospital",out.read_bytes());self.assertNotIn(b"12 Main St",out.read_bytes())
            self.assertEqual(m.recover(out,s),(1,1,2*len(m.DATE_FIELDS)))
            with sqlite3.connect(out) as db:db.execute("DELETE FROM historical_source_counts")
            with self.assertRaises(ValueError):m.recover(out,s)
