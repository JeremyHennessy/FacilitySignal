import csv,io,sqlite3,tempfile,unittest,zipfile
from pathlib import Path
from scripts import archive_epa_institutional_programs as m
class ProgramTests(unittest.TestCase):
    def test_scan_and_recover(self):
        for program in ("rcra","npdes"):
            with self.subTest(program=program),tempfile.TemporaryDirectory() as d:
                path=Path(d)/"s.zip";out=Path(d)/"p.sqlite3"
                scope=m.bulk.SCOPES[program];fac=scope["facility"];naics=scope["naics"];tables=scope["tables"]
                key={"ID_NUMBER":"NY0000000001","ACTIVITY_LOCATION":"NY"} if program=="rcra" else {"NPDES_ID":"NY0000001","EXTERNAL_PERMIT_NMBR":"NY0000001"}
                literal=dict(zip(m.FAC_FIELDS[program],["Example Hospital","12 Main St","Albany","NY","12201"]))
                extra={"FACILITY_TYPE_CODE":"COR","SUPPLEMENTAL_ADDRESS_TEXT":""} if program=="npdes" else {}
                idx={m.frs.identity("Example Hospital","12 Main St","Albany","NY","12201"):[("hospital","NY","330001")]}
                with zipfile.ZipFile(path,"w") as z:
                    for name,req in tables.items():
                        r={**key}
                        fields=list(req)
                        if name==fac:fields+=list(m.FAC_FIELDS[program])+list(extra);r.update(literal);r.update(extra)
                        elif name==naics:r["NAICS_CODE"]="622110"
                        else:fields.append(m.DATE_FIELDS[program][name]);r[m.DATE_FIELDS[program][name]]="01/15/2025"
                        buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(dict.fromkeys(fields)),extrasaction="ignore");w.writeheader();w.writerow(r)
                        z.writestr(name,buf.getvalue())
                projection,screen=m.scan(program,path,idx);s=m.project(program,projection,out);m.recover(program,out,s)
                self.assertEqual(s["stored_rows"],1);self.assertEqual(s["candidate_pair_rows"],1);self.assertEqual(s["historical_table_year_count_rows"],len(m.DATE_FIELDS[program]));self.assertEqual(s["confirmed_current_compliance"],0)
                self.assertNotIn(b"Example Hospital",out.read_bytes());self.assertNotIn(b"12 Main St",out.read_bytes())
                with sqlite3.connect(out) as db:db.execute("DELETE FROM historical_source_counts")
                with self.assertRaises(ValueError):m.recover(program,out,s)
    def test_program_dates_and_individual_exclusion(self):
        self.assertEqual(m.year("01/15/2025"),"2025")
        self.assertEqual(m.year("2025-99-99"),"date_review")
        self.assertEqual(m.year(""),"missing")
        row=dict(zip(m.FAC_FIELDS["npdes"],["Example Hospital","12 Main St","Albany","NY","12201"]))
        row.update(FACILITY_TYPE_CODE="IND",SUPPLEMENTAL_ADDRESS_TEXT="")
        self.assertIsNone(m.facility_identity("npdes",row))
