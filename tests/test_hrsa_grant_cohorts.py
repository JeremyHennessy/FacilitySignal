import csv,sqlite3,tempfile,unittest
from pathlib import Path
from openpyxl import Workbook
from scripts import archive_hrsa_grant_cohorts as m

class GrantTests(unittest.TestCase):
    def test_projection_privacy_and_parity(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);c=root/"source.csv";x=root/"meta.xlsx";out=root/"p.sqlite3"
            fields=list(m.FIELDS)+[k for k in m.MATCH if k not in m.FIELDS]+["Grantee Type Description","Unique Entity Identifier","Abstract","Grant Number"]
            w=Workbook()
            for k in fields:w.active.append([k,"description"])
            w.save(x);w.close()
            row={"Award Year":"2025","Grant Activity Code":"H80","HRSA Program Area Code":"HC","HRSA Program Area Name":"Health Centers","Grant Program Name":"Health Center Program","Grantee State Abbreviation":"NY","Grantee Name":"Example Hospital","Grantee Address":"12 Main St","Grantee City":"Albany","Grantee ZIP Code":"12201","Grantee Type Description":"Not for Profit Organization","Unique Entity Identifier":"PRIVATEIDENTIFIER","Abstract":"PRIVATEABSTRACT","Grant Number":"PRIVATEGRANT"}
            with c.open("w",newline="") as f:
                writer=csv.writer(f);writer.writerow(fields+[""]);writer.writerow([row[k] for k in fields]);row["Award Year"]="invalid";row["Grantee Type Description"]="Individual";writer.writerow([row[k] for k in fields]+[""])
            index={m.frs.identity("Example Hospital","12 Main St","Albany","NY","12201"):[("hospital","NY","330001"),("hospital","NY","330002")]}
            rows,pairs,p=m.scan(c,x,index)
            self.assertEqual(p["input_rows"],2);self.assertEqual(len(pairs),2);self.assertEqual(rows[1][1],"")
            summary=m.project(rows,pairs,out);m.recover(out,summary)
            self.assertEqual(summary["ambiguous_source_rows"],1);self.assertEqual(summary["confirmed_facility_links"],0)
            for literal in [b"PRIVATEIDENTIFIER",b"PRIVATEABSTRACT",b"PRIVATEGRANT",b"Example Hospital",b"12 Main St"]:self.assertNotIn(literal,out.read_bytes())
            with sqlite3.connect(out) as db:db.execute("DELETE FROM provider_candidates")
            with self.assertRaises(ValueError):m.recover(out,summary)
    def test_header_fail_closed(self):
        with self.assertRaises(ValueError):m.header_contract(["Award Year",""])
        with self.assertRaises(ValueError):m.header_contract(list(m.REQUIRED)+["",""])
        with self.assertRaises(ValueError):m.header_contract(list(m.REQUIRED)+["Award Year"])
    def test_no_unrecognized_state_code(self):
        row={k:"" for k in m.FIELDS};row["Award Year"]="abc";row["Grantee State Abbreviation"]="NA"
        self.assertEqual(m.classify(row),("","","","","",""))

    def test_exact_edition_pins(self):
        import hashlib,json
        for cohort in m.SOURCES:
            proof=json.loads((m.REPO/"research"/m.EDITION_PINS[cohort]).read_text())
            self.assertEqual(proof["csv_receipt"]["url"],m.SOURCES[cohort][0])
            self.assertEqual(proof["dictionary_receipt"]["url"],m.SOURCES[cohort][1])
            self.assertGreater(proof["profile"]["rows"],0)
            self.assertRegex(proof["csv_receipt"]["sha256"],r"^[0-9a-f]{64}$")
