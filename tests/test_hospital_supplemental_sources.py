import csv
import json
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts.cms_hospital_supplemental_specs import SUPPLEMENTAL_SPECS, LIMIT

class SupplementalTests(unittest.TestCase):
    def test_exact_source_contract(self):
        expected = [["nrdb-3fcy",17945,16],["mxtu-43qs",4623,15],["f4ga-b9gx",4623,12],["97xg-v3wv",196,16],["d2k3-k3ac",8,8],["zez1-ka2w",49,18],["uk3n-au7a",1,10],["7peb-i4pi",49,14]]
        self.assertEqual([(v[1],v[3],len(v[2])) for v in SUPPLEMENTAL_SPECS.values()], [tuple(v) for v in expected])
        self.assertEqual(sum(v[3] for v in SUPPLEMENTAL_SPECS.values()),27494)
        for k,v in SUPPLEMENTAL_SPECS.items():
            self.assertEqual(h.scope(k),v)
            self.assertIn(v[0],h.storage.KEYS)
            self.assertEqual(len(v[2]),len(set(v[2])))
            self.assertEqual(h.provider_grain(k), k.endswith("-hospital"))
    def test_provider_literals_and_private_phone(self):
        k="supplemental-maternal-hospital"
        fields=h.scope(k)[2]
        values=[""]*len(fields)
        for f,v in {"Facility ID":"010001","State":"AL","Telephone Number":"555-0100","Measure ID":"PC_07a","Score":"268","Sample":"1221","Category":"Middle Performer","Start Date":"01/01/2025","End Date":"12/31/2025"}.items():
            values[fields.index(f)]=v
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);raw=p/"source.csv";db=p/"p.sqlite3"
            with raw.open("w",encoding="utf-8",newline="") as f:
                writer=csv.writer(f);writer.writerow(fields);writer.writerow(values)
            keys={("010001","AL")}
            row=h.project_row(k,1,values,keys)
            self.assertEqual(row[2:],(1,"010001","AL","one_exact_ccn_state_candidate"))
            self.assertNotIn("555-0100",row[1])
            digest=h.sha(raw);summary=h.write_db(k,raw,db,keys,1,digest)
            self.assertEqual(summary["exact_literal_columns"],15)
            self.assertFalse(summary["raw_csv_retained"])
            self.assertEqual(summary["limits"],LIMIT)
            self.assertEqual(h.summarize(k,db,keys,1,digest),summary)
    def test_national_not_linked_and_missingness(self):
        k="supplemental-reh-unplanned-national"
        row=h.project_row(k,1,["REH_OP_36","Measure","Not Available","0","2","0","4","5","01/01/2024","12/31/2024"],{("010001","AL")})
        self.assertEqual(row[2:],(None,None,None,"not_provider_grain"))
        acc=h.Reconciliation(k,set());acc.add(row);s=acc.summary(1,True)
        self.assertEqual(s["field_value_states"]["National Rate"],{"not_available":1})
        self.assertEqual(s["distinct_exact_directory_candidates"],0)
        self.assertEqual(s["exact_literal_columns"],10)
