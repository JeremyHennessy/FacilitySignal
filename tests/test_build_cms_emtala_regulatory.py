import unittest
from unittest.mock import patch
from scripts import build_cms_emtala_regulatory as m
class EMTALARecordTest(unittest.TestCase):
    def test_projection(self):
        values=("000001","DO NOT PROJECT","Short-term","DO NOT PROJECT","DO NOT PROJECT","NY","00000","ABC123","2026-01-01","Complaint","A0001","Generic","Deficiency","NARRATIVE","NARRATIVE","NARRATIVE","NARRATIVE")
        vocab={3:{"Complaint"},4:{"A0001"},6:{"Deficiency"},8:{"Short-term"}}
        ccn,state,row=m.project_row(2,values,vocab,{("A0001","Generic","Deficiency")})
        self.assertEqual((ccn,state),("000001","NY"))
        self.assertEqual(row,[2,"ABC123","2026-01-01","Complaint","A0001","Generic","Deficiency","tag","Short-term"])
        self.assertIsNone(m.project_row(2,values,vocab,set())[2][5])
        self.assertNotIn("NARRATIVE",str(row))
        with self.assertRaises(ValueError):m.project_row(2,values,{**vocab,4:{"A0002"}},set())
    def test_missing_survey_type_exactly_and_unknown_nonblank_rejected(self):
        values=["000001","DO NOT PROJECT","Short-term","DO NOT PROJECT","DO NOT PROJECT","NY","00000","ABC123","2026-01-01",None,"A0001","Generic","Deficiency",None,None,None,None]
        vocab={3:{"Complaint"},4:{"A0001"},6:{"Deficiency"},8:{"Short-term"}}
        ccn,state,row=m.project_row(2,tuple(values),vocab,set())
        self.assertEqual(row[3],"")
        known=({},vocab,set(),set(),set())
        with patch.object(m,"EXPECTED_ROWS",1),patch.object(m,"EXPECTED_MISSING_SURVEY_TYPE",1):
            self.assertEqual(m.summarize([(ccn,state,row,[])],known)["missing_survey_type_rows"],1)
        with patch.object(m,"EXPECTED_ROWS",1),patch.object(m,"EXPECTED_MISSING_SURVEY_TYPE",0):
            with self.assertRaisesRegex(ValueError,"exact missing survey type count"):
                m.summarize([(ccn,state,row,[])],known)
        values[9]="unreviewed nonblank"
        with self.assertRaisesRegex(ValueError,"unqualified structured source vocabulary"):
            m.project_row(2,tuple(values),vocab,set())
if __name__=="__main__":unittest.main()
