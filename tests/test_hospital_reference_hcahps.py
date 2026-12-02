import csv
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as m

class HospitalReferencePatientTests(unittest.TestCase):
    def test_hospital_source_row_and_missingness(self):
        row=["010001","Reported hospital","Address","City","AL","00123","County","555-0100","H_STAR_RATING","Summary star rating","Summary star rating","3","","Not Applicable","","Not Available","1977","","18","","01/01/2025","12/31/2025"]
        keys={("010001","AL")}
        rec=m.project_row("hospital",1,row,keys)
        self.assertNotIn("555-0100",rec[1])
        self.assertEqual(rec[2:],(1,"010001","AL","one_exact_ccn_state_candidate"))
        acc=m.Reconciliation("hospital",keys);acc.add(rec);out=acc.summary(1,False)
        self.assertEqual(out["field_value_states"]["HCAHPS Answer Percent"],{"not_applicable":1})
        self.assertEqual(out["field_value_states"]["HCAHPS Linear Mean Value"],{"not_available":1})
        self.assertEqual(out["field_value_states"]["Telephone Number"],{"present":1})
        self.assertEqual(out["exact_literal_columns"],21)
        self.assertEqual(out["period_counts"],[{"state":"qualified_period","start":"2025-01-01","end":"2025-12-31","rows":1}])
        self.assertEqual(m.project_row("hospital",2,row,set())[-1],"no_exact_ccn_state_candidate")
        self.assertEqual(m.numeric_state("HCAHPS Answer Percent","101"),"numeric_outside_percent_domain")
    def test_reference_exact_bytes_and_duplicate_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);raw=p/"data.csv"
            with raw.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f);w.writerow(m.SPECS["footnote"][2]);w.writerow(["1","Text, with commas"]);w.writerow(["1","Text, with commas"])
            digest=m.sha(raw)
            a=m.write_db("footnote",raw,p/"data.sqlite3",set(),2,digest)
            self.assertEqual(a["stored_rows"],2);self.assertTrue(a["raw_csv_retained"])
            self.assertEqual(m.summarize("footnote",p/"data.sqlite3",set(),2,digest),a)
            with self.assertRaises(ValueError):m.summarize("footnote",p/"data.sqlite3",set(),2,"b"*64)
    def test_schema_and_edition_guards(self):
        self.assertEqual(len(m.HOSPITAL),22);self.assertEqual(len(m.NATIONAL),7)
        self.assertEqual(len(m.SPECS["state"][2]),8)
        self.assertEqual(m.SPECS["hospital"][3],512209)
        with self.assertRaises(ValueError):m.project_row("hospital",1,["invalid"],set())
        self.assertTrue(all(m.scope(k)[0] in m.storage.KEYS for k in m.SPECS))
