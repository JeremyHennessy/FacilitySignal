import csv
import json
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts.cms_hospital_payment_specs import PAYMENT_SPECS, LIMIT

class PaymentTests(unittest.TestCase):
    def test_exact_source_scopes(self):
        sizes=(14,6,7,8,12,36,17,15,50,58,74,2,2,2,2)
        self.assertEqual(len(PAYMENT_SPECS),15)
        self.assertEqual(tuple(len(v[2]) for v in PAYMENT_SPECS.values()),sizes)
        for k,v in PAYMENT_SPECS.items():
            self.assertEqual(h.scope(k),v);self.assertIn(v[0],h.storage.KEYS)
            self.assertEqual(len(set(v[2])),len(v[2]))
        self.assertEqual(set(h.SPECS),{"hospital","state","national","footnote","dates"})
    def test_literal_projection_and_no_state(self):
        keys={("010001","AL")}
        k="payment-mspb-precision";row=h.project_row(k,1,["010001","MSPB-1","0.985183","","01/01/2024","12/31/2024"],keys)
        self.assertEqual(row[2:],(None,"010001",None,"reported_ccn_only_no_state"))
        acc=h.Reconciliation(k,keys);acc.add(row);summary=acc.summary(1,True)
        self.assertEqual(summary["exact_literal_columns"],6)
        self.assertEqual(summary["distinct_exact_directory_candidates"],0)
        self.assertEqual(summary["limits"],LIMIT)
        self.assertEqual(json.loads(row[1])[2],"0.985183")
    def test_hac_named_periods_and_no_phone(self):
        k="payment-hac";fields=h.scope(k)[2];v=[""]*len(fields)
        for name,value in {"Facility Name":"Institution","Facility ID":"010001","State":"AL","Fiscal Year":"2026","PSI 90 Start Date":"07/01/2022","PSI 90 End Date":"06/30/2024","HAI Measures Start Date":"01/01/2023","HAI Measures End Date":"12/31/2024","Total HAC Score":"-0.3384","Payment Reduction":"No","CLABSI SIR":"N/A"}.items():v[fields.index(name)]=value
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);raw=p/"data.csv"
            with raw.open("w",encoding="utf-8",newline="") as f:
                w=csv.writer(f);w.writerow(fields);w.writerow(v)
            digest=h.sha(raw);keys={("010001","AL")};s=h.write_db(k,raw,p/"d.sqlite3",keys,1,digest)
            self.assertEqual(s["exact_literal_columns"],36)
            self.assertTrue(s["raw_csv_retained"]);self.assertEqual(s["restricted_presence_columns"],0)
            self.assertEqual(s["fiscal_year_literals"],{"2026":1})
            self.assertEqual(s["field_value_states"]["CLABSI SIR"],{"publisher_na_literal":1})
            self.assertEqual(s["named_period_counts"]["HAI Measures Start Date / HAI Measures End Date"],[{"state":"qualified_period","start":"2023-01-01","end":"2024-12-31","rows":1}])
            self.assertEqual(h.summarize(k,p/"d.sqlite3",keys,1,digest),s)
    def test_spending_hospital_phone_policy(self):
        k="payment-mspb-hospital"
        row=h.project_row(k,1,["010001","Institution","Address","City","AL","00123","County","555-0100","MSPB-1","Measure","1.00","","01/01/2024","12/31/2024"],{("010001","AL")})
        self.assertNotIn("555-0100",row[1]);self.assertEqual(row[2:],(1,"010001","AL","one_exact_ccn_state_candidate"))
