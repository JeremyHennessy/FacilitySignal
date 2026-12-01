import unittest
from scripts import build_cms_certification_regulatory as c

class CertificationTest(unittest.TestCase):
    def test_source_pins(self):
        self.assertEqual(sum(x["source_rows"] for x in c.source_pins().values()),799990)
        self.assertEqual(len(c.load_directory()),48004)
    def test_source_specific_identity(self):
        self.assertNotEqual(c.bucket("clia","010001"),c.bucket("qies","010001"))
        row=[1,"NY","1",None,"01/02/2024",None,"00",None,None,None,None,None,None]
        d={("hospital","010001"):"NY",("nursing","010001"):"NY"}
        self.assertEqual(c.expected_pairs("qies","010001",row,d),["hospital"])
        self.assertEqual(c.expected_pairs("clia","010001",row,d),[])
        c.check_item("qies","010001",{"record":row,"directory_candidates":[["hospital","NY","same_state",1,None,1]]},d)
        with self.assertRaises(ValueError):c.check_item("clia","010001",{"record":row,"directory_candidates":[["hospital","NY","same_state",1,None,1]]},d)
    def test_safe_projection(self):
        self.assertIsNone(c.token("arbitrary free text"))
        self.assertIsNone(c.date_text("unqualified narrative"))
        self.assertEqual(c.date_text("Not Available"),"Not Available")
        self.assertEqual(c.date_text("01/02/2024"),"01/02/2024")

if __name__=="__main__":unittest.main()
