import unittest
from scripts.qualify_nc_recommended_needs import area_table,dialysis_tables,HEADER,ESRD_HEADER,positive

class TestNCRecommendedNeeds(unittest.TestCase):
    def test_area_draft_and_reference(self):
        ref=["ESRD Facility Station Needs","See next table","9","8D","","",""]
        row=["Fixed MRI Scanner","Example","14","14E 4","1","February 15, 2027","March 1, 2027"]
        counts,quantities,months=area_table([HEADER,ref,row])
        self.assertEqual(counts["Fixed MRI Scanner"],1)
        self.assertEqual(quantities["Fixed MRI Scanner"],1)
        self.assertEqual(months["02"],1)
        with self.assertRaises(ValueError):area_table([HEADER,ref,row,row])
        with self.assertRaises(ValueError):area_table([HEADER,row])
    def test_dialysis_grain_and_footer(self):
        r1=["Example","000001","34-1000","Example Facility","2"]
        r2=["Example","000002","34-1001","Example Facility Two","3"]
        total=["Total 2 Facilities",None,None,None,"5"]
        r=dialysis_tables([[ESRD_HEADER,r1],[ESRD_HEADER,r2,total]])
        self.assertEqual(r["source_rows"],2)
        self.assertEqual(r["recommended_dialysis_stations"],5)
        self.assertEqual(r["distinct_county_literals"],1)
        with self.assertRaises(ValueError):dialysis_tables([[ESRD_HEADER,r1],[ESRD_HEADER,r1,total]])
        with self.assertRaises(ValueError):dialysis_tables([[ESRD_HEADER,r1],[ESRD_HEADER,r2,["Total 2 Facilities",None,None,None,"4"]]])
    def test_nonpositive_or_nonintegral(self):
        for v in ("0","-1","1.0","",None):
            with self.subTest(value=v):
                with self.assertRaises((ValueError,TypeError)):positive(v)

if __name__=="__main__":unittest.main()
