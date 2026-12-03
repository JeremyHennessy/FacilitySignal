import json
import unittest
from scripts import qualify_cms_hospital_held_fields as q

class HeldFieldTests(unittest.TestCase):
    def test_receipts(self):
        p=q.pins()
        self.assertEqual({k:v["rows"] for k,v in p.items()},{q.ASC:5786,q.UPDATES:1305})
        self.assertTrue(all(v["public_fields"] is None for v in p.values()))

    def test_asc_membership_and_nonmembership(self):
        valid=[str(i) for i in range(1234567890,1234567990) if q.npi_valid(str(i))]
        a,b,c=valid[:3]
        rows=[(a,"NS",("key","NS"),"asc_directory_not_qualified"),
              (a,"NY",("other","NY"),"asc_directory_not_qualified"),
              (b,"NS",("key","NS"),"asc_directory_not_qualified"),
              (c,"",None,"unqualified_reported_key"),
              ("N/A","",None,"unqualified_reported_key"),
              ("","",None,"unqualified_reported_key"),
              (a+" "+b,"",None,"unqualified_reported_key")]
        result=q.asc_profile(rows,lambda x:("NS",) if x==a else None)
        self.assertEqual(result["rows"],7)
        self.assertEqual(result["npi_states"]["valid_in_pinned_type2"],2)
        self.assertEqual(result["npi_states"]["valid_not_in_pinned_type2"],2)
        self.assertEqual(result["type2_practice_state"],{"same":1,"different":1})
        self.assertEqual(result["reported_keys_with_multiple_valid_npis"],1)
        self.assertEqual(result["valid_npis_with_multiple_reported_keys"],1)
        self.assertEqual(result["npi_states"]["multiple_ten_digit_tokens"],1)
        for literal in (a,b,c,"other"):
            self.assertNotIn('"'+literal+'"',json.dumps(result))

    def test_updates_no_literals(self):
        rows=[("https://data.cms.gov/provider-data/a","private-file.csv","11/12/2026","Corrected data; sample@example.invalid"),
              ("","", "2026-02-30", "Call (555) 555-1234\n<test>"),
              ("https://example.invalid","","","")]
        result=q.updates_profile(rows)
        self.assertEqual(result["rows"],3)
        self.assertEqual(result["shape_markers"]["email_shape"],1)
        self.assertEqual(result["shape_markers"]["phone_shape"],1)
        self.assertEqual(result["shape_markers"]["markup_shape"],1)
        self.assertEqual(result["location_and_date_states"]["date_other_literal"],1)
        for value in ("sample@example.invalid","private-file.csv","555-1234","example.invalid","<test>"):
            self.assertNotIn(value,json.dumps(result))
        self.assertEqual(sum(result["narrative_length_bands"].values()),3)

if __name__=="__main__":
    unittest.main()
