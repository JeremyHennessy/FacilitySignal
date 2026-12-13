import csv
import io
import unittest

from scripts.qualify_hospital_chow_q3_2026 import (
    HEADER, associate, effective_date, lookup_payloads, parse_csv, sha,
)

class ChowAdmissionTests(unittest.TestCase):
    def configure(self, **updates):
        return {"ENROLLMENT STATE": "CA", "CCN": "012345",
                "PROVIDER TYPE CODE": "00-09", "ENROLLMENT ID": "S12345678901234",
                "ASSOCIATE ID": "1234567890", "NPI": "0123456789",
                "ORGANIZATION NAME": "Fixture", **updates}

    def sample(self, header=HEADER, row=None):
        out = io.StringIO(newline="")
        w = csv.writer(out, lineterminator="\r\n")
        w.writerow(header)
        w.writerow(row if row is not None else ["quoted, sample ¿"] + [""] * 22)
        return out.getvalue().encode("latin-1")

    def test_strict_publisher_bytes(self):
        b = self.sample()
        n, row = next(parse_csv(b, sha(b)))
        self.assertEqual((n, row[0], len(row)), (1, "quoted, sample ¿", 23))
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            list(parse_csv(b+b"\n", sha(b)))

    def test_wrong_header(self):
        b = self.sample(header=HEADER[::-1])
        with self.assertRaisesRegex(ValueError, "header/order"):
            list(parse_csv(b, sha(b)))

    def test_short_row(self):
        b = self.sample(row=[""]*22)
        with self.assertRaisesRegex(ValueError, "column count"):
            list(parse_csv(b, sha(b)))

    def test_exact_listing_preserves_leading_zero(self):
        index={("CA","012345"):[("hospital","CA","012345")]}
        self.assertEqual(associate(self.configure(),index,{}),
                         ("unique_exact_candidate",(("hospital","CA","012345"),)))
        self.assertEqual(associate(self.configure(CCN="12345"),index,{})[0],
                         "unsupported_directory_key_format")

    def test_does_not_use_another_state(self):
        self.assertEqual(associate(self.configure(),{},{"012345":{"TX"}}),
                         ("ccn_found_only_in_other_states",()))

    def test_same_identifier_can_have_two_typed_candidates(self):
        i={("CA","012345"):[("hospital","CA","012345"),("rehabilitation","CA","012345")]}
        a, b=associate(self.configure(),i,{})
        self.assertEqual((a,len(b)),("ambiguous_exact_directory_candidates",2))

    def test_do_not_use_name_npi_or_pac_for_side_link(self):
        self.assertEqual(associate(self.configure(CCN=""),{},{}),("not_reported_identity",()))
        self.assertEqual(associate(self.configure(),{},{}),("not_in_pinned_directory",()))

    def test_nonhospital_seller_type_preserved_not_joined(self):
        i={("CA","012345"):[("hospital","CA","012345")]}
        self.assertEqual(associate(self.configure(**{"PROVIDER TYPE CODE":"00-06"}),i,{}),
                         ("outside_hospital_type",()))

    def test_long_reported_ccn_not_truncated(self):
        i={("CA","012345"):[("hospital","CA","012345")]}
        self.assertEqual(associate(self.configure(CCN="01234500"),i,{})[0],
                         "unsupported_directory_key_format")

    def test_date_parser_fails_closed(self):
        self.assertEqual(effective_date("06/01/2026").isoformat(),"2026-06-01")
        for x in ("2015-12-31","12/31/2015","02/29/2026","10/01/2026","6/01/2026",""):
            self.assertIsNone(effective_date(x),x)

    def test_requires_all_exact_source_bytes(self):
        with self.assertRaisesRegex(ValueError,"three exact"):
            lookup_payloads({"hospital":b""})
        with self.assertRaisesRegex(ValueError,"directory hash"):
            lookup_payloads({"hospital":b"","long-term-hospital":b"",
                             "rehabilitation":b""})

if __name__ == "__main__":
    unittest.main()
