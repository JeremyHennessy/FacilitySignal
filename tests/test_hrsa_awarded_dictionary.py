import hashlib
import tempfile
import unittest
from pathlib import Path
from openpyxl import Workbook
from scripts import qualify_hrsa_grants as prior
from scripts.qualify_hrsa_awarded_dictionary import review, AWARDED_DICT

class AwardedDictionaryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)/"dictionary.xlsx"
        book = Workbook()
        sheet = book.active
        sheet.append(["Attribute Name","Physical Column Name","Definition","Data Restriction","Data Type","Business Rule / Format","Valid Values"])
        sheet.append(["Financial Assistance","FA","Fixture only","Public","decimal",None,None])
        sheet.append(["CCN","CCN","Fixture only","Public","text",None,None])
        book.save(self.path)
        book.close()
        labels = ["Financial Assistance","CCN"]
        self.proof = {"dictionary_receipt":{"url":AWARDED_DICT,"bytes":self.path.stat().st_size,"sha256":hashlib.sha256(self.path.read_bytes()).hexdigest()}, "profile":{"fields":[{"header":x} for x in labels],"named_columns":2}, "dictionary":prior.inspect_dictionary(self.path,labels)}

    def test_exact_metadata(self):
        result = review(self.path,self.proof)
        self.assertEqual(result["fields_reviewed"],2)
        self.assertEqual(result["fields"]["Financial Assistance"]["metadata"]["Definition"],"Fixture only")
        self.assertFalse(result["financial_values_qualified"])
        self.assertEqual(result["confirmed_facility_links"],0)

    def test_digest_drift(self):
        self.proof["dictionary_receipt"]["sha256"] = "0"*64
        with self.assertRaises(prior.QualificationError):
            review(self.path,self.proof)

    def test_label_drift(self):
        self.proof["dictionary"]["exact_label_candidates"]["CCN"] = []
        with self.assertRaises(prior.QualificationError):
            review(self.path,self.proof)
