import tempfile
import unittest
from pathlib import Path
from scripts import qualify_hrsa_awarded_grants as q
from scripts.qualify_hrsa_grants import QualificationError

class AwardedGrantTests(unittest.TestCase):
    def screen(self,text):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"source.csv"
            p.write_text(text,encoding="utf-8")
            return q.structure(p)
    def test_counts_and_lexical_not_financial(self):
        result=self.screen("Grant Number,Award Amount,\nX,123.00\nY,-5,\nZ,\n")
        self.assertEqual(result["rows"],3)
        self.assertEqual(result["amount_label_lexical_profiles"]["Award Amount"],{"plain_decimal":2,"blank":1})
        self.assertNotIn("X",str(result))
        self.assertEqual(result["width_counts"],{"2":2,"3":1})
    def test_unnamed_nonempty_rejected(self):
        with self.assertRaises(QualificationError):
            self.screen("Grant Number,Award Amount,\nX,5,hidden\n")
    def test_duplicate_and_inner_blank_rejected(self):
        for value in ("a,A\n1,2\n","a,,b\n1,2,3\n"):
            with self.subTest(value=value),self.assertRaises(QualificationError):
                self.screen(value)
    def test_short_and_extra_rows_rejected(self):
        for value in ("a,b\n1\n","a,b\n1,2,\n"):
            with self.subTest(value=value),self.assertRaises(QualificationError):
                self.screen(value)
    def test_no_amount_inference_from_label(self):
        r=self.screen("Grant Number,Award Amount\nX,\"1,000\"\n")
        self.assertEqual(r["amount_label_lexical_profiles"]["Award Amount"],{"other_lexical_form":1})
        self.assertNotIn("total",r)
