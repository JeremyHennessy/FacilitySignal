import unittest
from unittest.mock import patch
from scripts.build_nursing_original_indicator_candidate import checked_literals
from scripts.verify_nursing_original_indicator_candidate import FIELDS, verify_row, digest, verify_candidate_manifest


class OriginalIndicatorContract(unittest.TestCase):
    def setUp(self):
        self.original=dict(zip(FIELDS,("2","Y","Y","N","N","Y")))
        self.original.update({"CMS Certification Number (CCN)":"000007","State":"NY",
             "Survey Date":"10/02/2026","Survey Type":"Health","Deficiency Prefix":"F",
             "Deficiency Tag Number":"101","Deficiency Category":"Fixture",
             "Deficiency Description":"Generic test wording","Scope Severity Code":"G",
             "Deficiency Corrected":"Deficient, Provider has plan of correction","Correction Date":""})
        self.current=["2026-10-02","Health","F101","Fixture","Generic test wording","G",
                      "Deficient, Provider has plan of correction","source_reports_plan",None,"blank"]
        self.row=[45,"2","Y","Y","N","N","Y"]

    def test_manifest_byte_pin_rejects_semantically_equal_reencoding(self):
        raw=b'{"published":false}'
        with patch("scripts.verify_nursing_original_indicator_candidate.CANDIDATE_PIN",digest(raw)):
            self.assertEqual(verify_candidate_manifest(raw),{"published":False})
            for changed in (raw+b"\n",b'{"published":true}'):
                with self.subTest(changed=changed),self.assertRaisesRegex(ValueError,"candidate manifest changed"):
                    verify_candidate_manifest(changed)

    def test_nonexclusive_indicators_and_literal_no_preserved(self):
        self.assertEqual(list(checked_literals(self.original)),self.row[1:])
        verify_row(self.row,self.original,self.current,"000007","NY")

    def test_wrong_provider_is_rejected(self):
        for key,state in (("000007","NJ"),("000008","NY")):
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,"provider mismatch"):
                verify_row(self.row,self.original,self.current,key,state)

    def test_value_and_alias_are_rejected(self):
        for i,value in [(1,"4"),(2,""),(3,"y"),(4,"Y")]:
            with self.subTest(value=value), self.assertRaisesRegex(ValueError,"literal mismatch"):
                r=self.row[:];r[i]=value;verify_row(r,self.original,self.current,"000007","NY")

    def test_invalid_original_literal_not_silently_normalized(self):
        for f,v in ((FIELDS[0],"0"),(FIELDS[3]," y "),(FIELDS[5],"")):
            with self.subTest(field=f),self.assertRaises(ValueError):
                checked_literals(dict(self.original,**{f:v}))

    def test_ordinal_for_other_citation_rejected_even_same_provider(self):
        alt=dict(self.original,**{"Deficiency Tag Number":"102"})
        with self.assertRaisesRegex(ValueError,"canonical row"):
            verify_row(self.row,alt,self.current,"000007","NY")


if __name__=="__main__":unittest.main()
