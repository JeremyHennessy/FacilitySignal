import unittest
from scripts.qualify_nc_directory_candidates import compare

def src(kind,i,street,provider=None,ps=None):
    return (kind,i,"L"+str(i),street,"Raleigh","NC","27601",provider,ps or ("missing" if kind=="hospital" else "not_in_source"))

def dest(ccn,street,state="NC",city="Raleigh",zip="27601"):
    return dict(ccn=ccn,address=street,state=state,city=city,zip=zip)

class TestNCDirectoryCandidates(unittest.TestCase):
    def test_intersection_without_duplicate_pair(self):
        rows=[src("hospital",1," 1 Main St ","123456","six_digit_source_literal"),src("ambulatory_surgical",2,"1 MAIN ST")]
        r=compare(rows,[dest("123456","1 main st"),dest("654321","1 MAIN ST")])
        self.assertEqual(r["candidate_pairs"],4)
        self.assertEqual(r["counts"]["provider_literal_nc_exact_address"],1)
        self.assertEqual(r["cross_kind_address_pairs"],1)
        self.assertEqual(r["counts"]["hospital_ambiguous_address_records"],1)
        self.assertFalse(r["provider_ccn_equivalence"])
        self.assertEqual(r["confirmed_site_links"],0)
    def test_conflict_is_not_equivalence(self):
        rows=[src("hospital",1,"1 Main St","123456","six_digit_source_literal"),src("hospital",2,"2 Main St","654321","six_digit_source_literal"),src("hospital",3,"3 Main St","222222","six_digit_source_literal")]
        r=compare(rows,[dest("123456","1 Main Street"),dest("654321","2 Main St","SC")])
        self.assertEqual(r["counts"]["provider_literal_nc_address_different"],1)
        self.assertEqual(r["counts"]["provider_literal_other_state"],1)
        self.assertEqual(r["counts"]["provider_literal_absent"],1)
        self.assertEqual(r["candidate_pairs"],1)
    def test_missing_and_duplicate_directory_id(self):
        rows=[src("hospital",1,"1 Main St","123456","six_digit_source_literal")]
        r=compare(rows,[dest("123456","",zip="")])
        self.assertEqual(r["counts"]["provider_literal_nc_address_incomplete"],1)
        with self.assertRaises(ValueError):
            compare(rows,[dest("123456","1 Main St"),dest("123456","2 Main St")])
    def test_native_site_without_provider(self):
        rows=[src("hospital",1,"1 Main St"),src("ambulatory_surgical",2,"1 Main St")]
        r=compare(rows,[dest("123456","1 Main St",zip="27601-1234")])
        self.assertEqual(r["candidate_pairs"],0)
        self.assertEqual(r["cross_kind_address_groups"],1)

if __name__=="__main__":
    unittest.main()
