import csv,io,unittest
from scripts import qualify_census_hospital_geography as x

def row(**kw):
    d={"ccn":"010001","name":"Example institutional hospital","address":"100 MAIN ST","city":"CITY","state":"AL","zip":"35000"}
    d.update(kw);return d

def csv_bytes(rows):
    f=io.StringIO(newline="");csv.writer(f).writerows(rows);return f.getvalue().encode()

class CensusPilotTests(unittest.TestCase):
    def test_selection_uses_only_eligible_scope(self):
        self.assertEqual(x.eligible(row()),"eligible")
        self.assertEqual(x.eligible(row(state="PR")),"outside_50_states_dc")
        self.assertEqual(x.eligible(row(name="Army Hospital")),"protected_or_restricted_category")
        self.assertEqual(x.eligible(row(address="PO BOX 1")),"incomplete_or_nonstreet")
    def test_output_and_no_provider_detail(self):
        r=["1","input","Match","Exact","100 MAIN ST, CITY, AL, 35000","-85,32","1","R","01","001","123456","1234"]
        s=x.audit(csv_bytes([r,["2","input","No_Match"]]),{"1":row(),"2":row(ccn="010002")})
        self.assertEqual(s["exact_range_candidates"],1)
        self.assertEqual(s["qualified_building_links"],0)
        self.assertNotIn("MAIN ST",str(s))
        self.assertEqual(s["match_states"],{"exact_range_state_zip_corroborated":1,"No_Match":1})
        with self.assertRaisesRegex(ValueError,"membership"):x.audit(csv_bytes([r,r]),{"1":row()})
        r[8]="02"
        self.assertEqual(x.audit(csv_bytes([r]),{"1":row()})["match_states"],{"geography_review":1})
    def test_complete_state_scope(self):
        records=[row(state=st,ccn=str(i).zfill(6)) for st in x.FIPS for i in range(3)]
        picks,counts=x.select(records)
        self.assertEqual(len(picks),153)
        self.assertEqual(counts,{"eligible":153})
    def test_real_public_pack_pin(self):
        records,h=x.load_pack()
        self.assertEqual(len(records),5435)
        self.assertEqual(len(h),64)
        self.assertEqual(len(x.select(records)[0]),153)
