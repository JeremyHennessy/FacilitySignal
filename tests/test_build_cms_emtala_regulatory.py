import unittest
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
if __name__=="__main__":unittest.main()
