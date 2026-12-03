import csv
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts.cms_hospital_remaining_specs import REMAINING_SPECS, CONTRACTS, LIMIT, VHA
from scripts.cms_hospital_catalog_specs import CATALOG_SPECS

class RemainingSourceTests(unittest.TestCase):
    def test_receipt_pins(self):
        self.assertEqual(len(REMAINING_SPECS), 11)
        self.assertEqual(len(CATALOG_SPECS), 6)
        self.assertEqual(sum(v[3] for v in REMAINING_SPECS.values()), 121933)
        self.assertEqual(sum(len(v[2]) for v in REMAINING_SPECS.values()), 172)
        for k, v in REMAINING_SPECS.items():
            self.assertEqual(h.scope(k), v)
            self.assertIn(v[0], h.storage.KEYS)
            self.assertEqual(list(v[2]), CONTRACTS[v[1]]["header_fields"])
            self.assertEqual(h.provider_grain(k), "Facility ID" in v[2])
    def test_source_identity_and_literal_roundtrip(self):
        for k, contract in REMAINING_SPECS.items():
            with self.subTest(k=k), tempfile.TemporaryDirectory() as td:
                root=Path(td);raw=root/"source.csv";db=root/"p.sqlite3"
                fields=contract[2]
                values={"Facility ID":"010001","Facility Name":"Institution","State":"AL","ZIP Code":"00123",
                        "Telephone Number":"555-1234","Rate":"0.000001","Score":"N/A","lat":"44.123456","lon":"-63.123456",
                        "Start Date":"01/01/2024","End Date":"12/31/2024",
                        "HCAHPS Start Date":"01/01/2023","HCAHPS End Date":"12/31/2023"}
                v=[values.get(f,"") for f in fields];keys={("010001","AL")}
                with raw.open("w", encoding="utf-8", newline="") as f:
                    w=csv.writer(f);w.writerow(fields);w.writerow(v)
                row=h.project_row(k,1,v,keys)
                if k in VHA:
                    self.assertEqual(row[3:],("010001","AL","vha_directory_not_qualified"))
                    self.assertEqual(row[2],1)
                elif k in ("remaining-psi-precision","remaining-spending-claim"):
                    self.assertEqual(row[3:],("010001","AL","one_exact_ccn_state_candidate"))
                    self.assertEqual(h.project_row(k,1,v,set())[5],"no_exact_ccn_state_candidate")
                elif k=="remaining-cjr-provider":
                    self.assertEqual(row[3:],("010001",None,"reported_ccn_only_no_state"))
                else:
                    self.assertEqual(row[3:],(None,None,"not_provider_grain"))
                digest=h.sha(raw)
                summary=h.write_db(k,raw,db,keys,1,digest)
                self.assertEqual(summary,h.summarize(k,db,keys,1,digest))
                self.assertEqual(summary["limits"],LIMIT)
                self.assertEqual(summary["source_columns"],len(fields))
                self.assertEqual(summary["exact_literal_columns"],len(fields)-int(k in VHA))
                self.assertEqual(summary["raw_csv_retained"],k not in VHA)
                self.assertEqual(summary["confirmed_property_links"],0)
                self.assertFalse(summary["public_promotion"])
                if k in VHA:
                    self.assertEqual(summary["distinct_exact_directory_candidates"],0)
                    self.assertNotIn("555-1234",row[1])
                if k=="remaining-cjr-provider":
                    self.assertEqual(summary["named_period_counts"]["HCAHPS Start Date / HCAHPS End Date"],[{"state":"qualified_period","start":"2023-01-01","end":"2023-12-31","rows":1}])
    def test_existing_families_not_extended(self):
        self.assertFalse(set(CATALOG_SPECS)&set(REMAINING_SPECS))
        self.assertEqual(h.scope("catalog-ipf-facility"),CATALOG_SPECS["catalog-ipf-facility"])
