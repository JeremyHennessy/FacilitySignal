import csv
import json
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts.cms_hospital_oas_specs import OAS_SPECS, OUTPATIENT, NATIONAL, LIMIT

class OasScopeTests(unittest.TestCase):
    def test_exact_six_scopes(self):
        self.assertEqual(len(OAS_SPECS),6);self.assertEqual(len(OUTPATIENT),20);self.assertEqual(len(NATIONAL),7)
        self.assertEqual(len({x[1] for x in OAS_SPECS.values()}),6)
        for k,p in OAS_SPECS.items():
            self.assertEqual(h.scope(k),p);self.assertIn(p[0],h.storage.KEYS)
        self.assertEqual(set(h.SPECS),{"hospital","state","national","footnote","dates"})
    def values(self,ccn):
        return [ccn,"Institution","Address","City","AL","00123","County","555-0100","O_TEST","Question","Answer","Not Applicable","","98","100","","19","","01/01/2025","12/31/2025"]
    def test_exact_hospital_and_separate_asc(self):
        keys={("010001","AL"),("01C0001000","AL")}
        a=h.project_row("oas-hopd-hospital",1,self.values("010001"),keys)
        b=h.project_row("oas-asc-facility",1,self.values("01C0001000"),keys)
        self.assertEqual(a[3:],("010001","AL","one_exact_ccn_state_candidate"))
        self.assertEqual(b[3:],("01C0001000","AL","asc_directory_not_qualified"))
        for k,row in (("oas-hopd-hospital",a),("oas-asc-facility",b)):
            self.assertNotIn("555-0100",row[1]);self.assertIsNone(json.loads(row[1])[7])
            x=h.Reconciliation(k,keys);x.add(row);summary=x.summary(1,False)
            self.assertEqual(summary["exact_literal_columns"],19)
            self.assertEqual(summary["distinct_measure_literals"],1)
            self.assertEqual(summary["limits"],LIMIT)
            self.assertEqual(summary["distinct_exact_directory_candidates"],int(k=="oas-hopd-hospital"))
    def test_benchmark_raw_and_exact_header(self):
        k="oas-hopd-national";row=["O_TEST","Question","Answer","Not Available","2","01/01/2025","12/31/2025"]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);raw=p/"raw.csv"
            with raw.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f);w.writerow(NATIONAL);w.writerow(row)
            digest=h.sha(raw);summary=h.write_db(k,raw,p/"source.sqlite3",set(),1,digest)
            self.assertEqual(summary,h.summarize(k,p/"source.sqlite3",set(),1,digest))
            self.assertEqual(summary["field_value_states"]["OAS CAHPS Answer Percent"],{"not_available":1})
            self.assertEqual(summary["association_states"],{"not_provider_grain":1})
            self.assertTrue(summary["raw_csv_retained"])
