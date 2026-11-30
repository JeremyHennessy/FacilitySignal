import csv
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from scripts import archive_epa_frs_institutional as x, azure_source_archive as s

def csv_text(fields,rows):
    f=io.StringIO(newline="");w=csv.writer(f);w.writerow(fields);w.writerows(rows);return f.getvalue()

class FRSInstitutionalTests(unittest.TestCase):
    def test_identity_scope(self):
        self.assertEqual(x.identity("Hospital A","100 Main St","City","AL","35000-1234"),
                         x.identity("HOSPITAL A","100 MAIN ST","CITY","AL","35000"))
        self.assertNotEqual(x.identity("Hospital A","100 Main St","City","AL","35000"),
                            x.identity("Hospital A","100 Main Street","City","AL","35000"))
        self.assertIsNone(x.identity("Army Hospital","100 Main St","City","AL","35000"))
        self.assertIsNone(x.identity("Hospital A","PO BOX 1","City","AL","35000"))
    def test_scan_and_private_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=root/"source.zip";key="100000000001";other="100000000002"
            with zipfile.ZipFile(p,"w") as z:
                z.writestr("FRS_FACILITIES.csv",csv_text(["REGISTRY_ID","FAC_NAME","FAC_STREET","FAC_CITY","FAC_STATE","FAC_ZIP"],
                    [[key,"Hospital A","100 Main St","City","AL","35000"],[other,"Hospital A","100 Main St","City","AL","35000"]]))
                z.writestr("FRS_NAICS_CODES.csv",csv_text(["REGISTRY_ID","NAICS_CODE","PGM_SYS_ACNRM","PGM_SYS_ID"],
                    [[key,"622110","RCRAINFO","private-unretained"],[other,"624110","RCRAINFO","private-unretained"]]))
                z.writestr("FRS_PROGRAM_LINKS.csv",csv_text(["REGISTRY_ID","PGM_SYS_ACRNM","PGM_SYS_ID"],
                    [[key,"RCRAINFO","private-unretained"],[key,"RCRAINFO","private-unretained"]]))
            tables,screen=x.scan(p,{x.identity("Hospital A","100 MAIN ST","CITY","AL","35000"):[("hospital","AL","010001")]})
            out=root/"projection.sqlite3";summary={**x.project(tables,out),**screen}
            self.assertEqual(summary["stored_rows"],1);self.assertEqual(summary["candidate_pair_rows"],1)
            self.assertEqual(summary["reported_program_link_source_rows"],2)
            self.assertEqual(summary["excluded_without_healthcare_code"],1)
            self.assertEqual(summary["confirmed_property_links"],0)
            self.assertNotIn(b"Main St",out.read_bytes());self.assertNotIn(b"private-unretained",out.read_bytes())
            x.recover(out,summary)
    def test_ambiguity_and_real_pins(self):
        by_identity,pins,counts=x.load_directory()
        self.assertEqual(len(pins),5);self.assertEqual(sum(counts.values()),29125)
        self.assertTrue(by_identity)
        a="100000000001";b="100000000002"
        summary=x.summarize(([(a,"AL"),(b,"AL")],[(a,"hospital","AL","010001"),(b,"hospital","AL","010001")],
                             [(a,"622110"),(b,"622110")],[]))
        self.assertEqual(summary["one_to_one_candidate_pairs"],0);self.assertEqual(summary["ambiguous_candidate_pairs"],2)
    def test_version_and_archive_scope(self):
        h={"etag":"a","last_modified":"fixed","bytes":10}
        x.stable(h,h,h)
        with self.assertRaises(ValueError):x.stable(h,{**h,"etag":"b"},h)
        with self.assertRaises(ValueError):x.stable(h,{**h,"bytes":9},h)
        self.assertTrue(s.prefix_for(x.KEY,"a"*64))
