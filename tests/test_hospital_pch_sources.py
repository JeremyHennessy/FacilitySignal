import csv
import hashlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts.cms_hospital_pch_specs import PCH_SPECS, LIMIT

class PchSourceTests(unittest.TestCase):
    def test_exact_ten_contracts(self):
        self.assertEqual(len(PCH_SPECS),10)
        self.assertEqual(tuple(len(v[2]) for v in PCH_SPECS.values()),(22,7,6,15,5,18,9,14,15,5))
        self.assertEqual(len({v[1] for v in PCH_SPECS.values()}),10)
        for k,v in PCH_SPECS.items():
            self.assertEqual(h.scope(k),v);self.assertIn(v[0],h.storage.KEYS)
            self.assertEqual(len(v[2]),len(set(v[2])))
            self.assertEqual(h.provider_grain(k),"Facility ID" in v[2])
        self.assertEqual(set(h.SPECS),{"hospital","state","national","footnote","dates"})
    def values(self,which):
        fields=h.scope(which)[2]
        items={"Facility ID":"050146","Facility Name":"Institution","Hospital Type":"Acute Care Hospitals","Address":"Address","City/Town":"City","State":"CA","ZIP Code":"00123","County/Parish":"County","Telephone Number":"555-0100","Measure ID":"PCH-TEST","HCAHPS Measure ID":"H_TEST","Measure Description":"Example","Measure Name":"Example","HCAHPS Answer Percent":"Not Applicable","Rate":"3.14","National Rate":"Not Available","Start Date":"01/01/2025","End Date":"12/31/2025","Total Cases":"20"}
        return [items.get(f,"") for f in fields]
    def test_nonstandard_hospital_identity_positions(self):
        keys={("050146","CA")}
        for which in ("pch-engagement-hospital","pch-complications-hospital","pch-safety-hospital","pch-palliative-hospital"):
            raw=self.values(which)
            row=h.project_row(which,1,raw,keys)
            self.assertEqual(row[2:],(None,"050146","CA","one_exact_ccn_state_candidate"))
            self.assertEqual(json.loads(row[1]),raw)
            self.assertEqual(h.project_row(which,1,raw,set())[5],"no_exact_ccn_state_candidate")
    def test_phone_restriction_and_benchmarks(self):
        keys={("050146","CA")}
        k="pch-hcahps-hospital"
        row=h.project_row(k,1,self.values(k),keys)
        self.assertEqual(row[2:],(1,"050146","CA","one_exact_ccn_state_candidate"))
        self.assertNotIn("555-0100",row[1])
        self.assertIsNone(json.loads(row[1])[7])
        for k in ("pch-hcahps-state","pch-hcahps-national","pch-complications-national","pch-engagement-national","pch-palliative-national"):
            raw=self.values(k);row=h.project_row(k,1,raw,keys)
            self.assertEqual(row[2:],(None,None,None,"not_provider_grain"))
            self.assertEqual(json.loads(row[1]),raw)
    def test_exact_header_and_reversible_archive(self):
        for k in PCH_SPECS:
            with self.subTest(dataset=k),tempfile.TemporaryDirectory() as td:
                fields=h.scope(k)[2];raw=self.values(k);keys={("050146","CA")}
                root=Path(td);source=root/"source.csv";db=root/"projection.sqlite3"
                with source.open("w",encoding="utf-8",newline="") as f:
                    writer=csv.writer(f);writer.writerow(fields);writer.writerow(raw)
                digest=hashlib.sha256(source.read_bytes()).hexdigest()
                out=h.write_db(k,source,db,keys,1,digest)
                self.assertEqual(out,h.summarize(k,db,keys,1,digest))
                self.assertEqual(out["limits"],LIMIT)
                self.assertEqual(out["telephone_literals_retained"],0)
                self.assertEqual(out["exact_literal_columns"],len(fields)-int("Telephone Number" in fields))
                self.assertEqual(out["raw_csv_retained"],"Telephone Number" not in fields)
                self.assertTrue(all(sum(v.values())==1 for v in out["field_value_states"].values()))
                self.assertEqual(out["patient_records_retained"],0)
                with self.assertRaises(ValueError):
                    list(h.reader(k,io.StringIO("Wrong header\n"),keys))
