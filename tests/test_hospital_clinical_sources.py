import csv
import json
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as a
from scripts.cms_hospital_clinical_specs import CLINICAL_SPECS, LIMIT

class HospitalClinicalTests(unittest.TestCase):
    def test_exact_scopes(self):
        self.assertEqual(len(CLINICAL_SPECS),15)
        self.assertEqual(len({v[1] for v in CLINICAL_SPECS.values()}),15)
        sizes={"complications":(18,10,10),"unplanned":(20,14,14),"infections":(15,7,6),"timely":(16,8,8),"imaging":(14,7,6)}
        for which,(key,ident,fields,count,grain) in CLINICAL_SPECS.items():
            group,level=which.split("-")
            self.assertEqual(len(fields),sizes[group][("hospital","state","national").index(level)])
            self.assertEqual(a.provider_grain(which),level=="hospital")
            self.assertIn(key,a.storage.KEYS)
            self.assertEqual(len(set(fields)),len(fields))
            self.assertEqual(a.scope(which),CLINICAL_SPECS[which])
            self.assertTrue(grain)
        self.assertEqual(set(a.SPECS),{"hospital","state","national","footnote","dates"})
    def test_clinical_literal_and_association(self):
        which="complications-hospital";fields=a.scope(which)[2]
        row=["010001","Example Hospital","Street","City","AL","00123","County","555-0100","PSI_90","Reported measure","Not Available","Not Applicable","0.96","0.65","1.28","2","01/01/2025","12/31/2025"]
        keys={("010001","AL")}
        rec=a.project_row(which,1,row,keys)
        self.assertNotIn("555-0100",rec[1]);self.assertIsNone(json.loads(rec[1])[7])
        self.assertEqual(rec[2:],(1,"010001","AL","one_exact_ccn_state_candidate"))
        self.assertEqual(a.project_row(which,2,row,set())[-1],"no_exact_ccn_state_candidate")
        acc=a.Reconciliation(which,keys);acc.add(rec);out=acc.summary(1,False)
        self.assertEqual(out["limits"],LIMIT);self.assertEqual(out["exact_literal_columns"],17)
        self.assertEqual(out["field_value_states"]["Denominator"],{"not_applicable":1})
        self.assertEqual(json.loads(rec[1])[fields.index("Score")],"0.96")
        self.assertIn("measure-specific",next(x for x in out["field_inventory"] if x["field"]=="Score")["unit"])
        self.assertEqual(out["distinct_exact_directory_candidates"],1)
    def test_separate_benchmark_and_roundtrip(self):
        which="unplanned-national";fields=a.scope(which)[2]
        values=["EDAC","Reported return days","Not Applicable","Not Applicable","Not Applicable","Not Applicable","Not Applicable","","01/01/2024","12/31/2025","1","2","3","4"]
        self.assertEqual(len(values),len(fields))
        rec=a.project_row(which,1,values,{("010001","AL")})
        self.assertEqual(rec[2:],(None,None,None,"not_provider_grain"))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);raw=p/"data.csv"
            with raw.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f);w.writerow(fields);w.writerow(values);w.writerow(values)
            digest=a.sha(raw)
            summary=a.write_db(which,raw,p/"data.sqlite3",set(),2,digest)
            self.assertEqual(summary["stored_rows"],2);self.assertTrue(summary["raw_csv_retained"])
            self.assertEqual(summary["exact_literal_columns"],14)
            self.assertEqual(summary["association_states"],{"not_provider_grain":2})
            self.assertEqual(a.summarize(which,p/"data.sqlite3",set(),2,digest),summary)
    def test_wrong_header_fails(self):
        import io
        with self.assertRaises(ValueError):list(a.reader("infections-national",io.StringIO("wrong,header\n1,2\n"),set()))
