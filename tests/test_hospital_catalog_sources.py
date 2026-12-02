import csv
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts.cms_hospital_catalog_specs import CATALOG_SPECS, LIMIT

class CatalogSourceTests(unittest.TestCase):
    def test_current_exact_contracts(self):
        expected=[["4jcv-atw7",5786,47],["axe7-s95e",54,34],["wue8-3vwe",1,37],["q9vs-r7wp",1411,78],["dc76-gh7x",52,44],["bzsr-4my4",1305,4]]
        self.assertEqual([[v[1],v[3],len(v[2])] for v in CATALOG_SPECS.values()],expected)
        for k,v in CATALOG_SPECS.items():
            self.assertEqual(h.scope(k),v)
            self.assertIn(v[0],h.storage.KEYS)
            self.assertEqual(h.provider_grain(k), k in ("catalog-asc-quality-facility","catalog-ipf-facility"))
    def sample(self,k):
        values={"Facility ID":"010001","Facility Name":"Example institution","State":"AL","NPI":"1000000000","ZIP Code":"00123","Year":"2025","ASC-1 Rate*":"N/A","Start Date":"01/01/2024","End Date":"12/31/2024","FAPH Measure Start Date":"07/01/2023","FAPH Measure End Date":"06/30/2024","Data Last Updated":"12-Nov-26","Data Last Updated Details":"Publisher update"}
        if k=="catalog-asc-quality-facility":values["Facility ID"]="05C0001234"
        return [values.get(f,"") for f in h.scope(k)[2]]
    def test_all_grains_sqlite_roundtrip(self):
        for k,contract in CATALOG_SPECS.items():
            with self.subTest(k=k),tempfile.TemporaryDirectory() as td:
                root=Path(td);raw=root/"source.csv";db=root/"p.sqlite3";fields=contract[2];v=self.sample(k);keys={("010001","AL"),("05C0001234","AL")}
                with raw.open("w",encoding="utf-8",newline="") as f:
                    w=csv.writer(f);w.writerow(fields);w.writerow(v)
                row=h.project_row(k,1,v,keys)
                if k=="catalog-asc-quality-facility":self.assertEqual(row[2:],(None,"05C0001234","AL","asc_directory_not_qualified"))
                elif k=="catalog-ipf-facility":
                    self.assertEqual(row[2:],(None,"010001","AL","one_exact_ccn_state_candidate"))
                    self.assertEqual(h.project_row(k,1,v,set())[5],"no_exact_ccn_state_candidate")
                else:self.assertEqual(row[2:],(None,None,None,"not_provider_grain"))
                summary=h.write_db(k,raw,db,keys,1,h.sha(raw))
                self.assertEqual(summary,h.summarize(k,db,keys,1,h.sha(raw)))
                self.assertEqual(summary["limits"],LIMIT)
                self.assertEqual(summary["exact_literal_columns"],len(fields))
                self.assertTrue(summary["raw_csv_retained"])
                self.assertEqual(summary["confirmed_property_links"],0)
                self.assertEqual(summary["public_promotion"],False)
                if "Year" in fields:self.assertEqual(summary["reporting_year_literals"],{"2025":1})
                if k=="catalog-ipf-facility":self.assertEqual(summary["named_period_counts"]["FAPH Measure Start Date / FAPH Measure End Date"],[{"state":"qualified_period","start":"2023-07-01","end":"2024-06-30","rows":1}])
                if k=="catalog-asc-quality-facility":self.assertEqual(summary["field_value_states"]["ASC-1 Rate*"],{"publisher_na_literal":1})
