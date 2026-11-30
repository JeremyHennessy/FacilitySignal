import sqlite3
import unittest
from scripts import cross_source_candidate_evidence as m


class CrossSourceEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.execute("CREATE TABLE provider_candidates(source_ordinal INTEGER, dataset TEXT, provider_state TEXT, ccn TEXT)")
        self.a = ("hospital", "MN", "001234")
        self.b = ("nursing", "MN", "001234")
        self.c = ("hospital", "WI", "001234")
        self.db.executemany("INSERT INTO provider_candidates VALUES(?,?,?,?)",
                            [(1,*self.a),(1,*self.b),(2,*self.c)])
        self.eligible = {self.a,self.b,self.c}

    def test_editions_and_provider_grains_stay_separate(self):
        rows = m.read_pairs(self.db,"hrsa-awarded",self.eligible,3)
        active = m.read_pairs(self.db,"hrsa-active",self.eligible,3)
        s = m.summarize(rows | active)
        self.assertEqual(s["candidate_pairs"],6)
        self.assertEqual(s["distinct_directory_provider_keys"],3)
        self.assertEqual(s["cross_edition_provider_keys"],3)
        self.assertEqual(s["by_edition"]["hrsa-awarded"]["ambiguous_source_native_keys"],1)
        self.assertEqual(s["pairwise_edition_overlap"]["hrsa-awarded|hrsa-active"],3)
        self.assertEqual(s["confirmed_property_links"],0)
        self.assertFalse(s["public_promotion"])
        profile = m.exact_profile(rows | active,self.a)
        self.assertEqual(len(profile),2)
        self.assertEqual({x["edition"] for x in profile},{"hrsa-awarded","hrsa-active"})
        self.assertEqual(len({x["source_sha256"] for x in profile}),2)
        self.assertTrue(all(x["relationship"]=="unconfirmed_candidate" for x in profile))

    def test_count_and_directory_membership_fail_closed(self):
        for expected,eligible in [(2,self.eligible),(4,self.eligible),(3,{self.a,self.b})]:
            with self.assertRaises(ValueError):
                m.read_pairs(self.db,"hrsa-awarded",eligible,expected)

    def test_duplicate_pair_fails_closed(self):
        self.db.execute("INSERT INTO provider_candidates VALUES(?,?,?,?)",(1,*self.a))
        with self.assertRaises(ValueError):
            m.read_pairs(self.db,"hrsa-awarded",self.eligible,4)

    def test_composite_source_keys_are_not_concatenated(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE provider_candidates(program_key TEXT, activity_location TEXT, dataset TEXT, provider_state TEXT, ccn TEXT)")
        db.executemany("INSERT INTO provider_candidates VALUES(?,?,?,?,?)",
                       [("AB","C",*self.a),("A","BC",*self.a)])
        rows = m.read_pairs(db,"epa-rcra",self.eligible,2)
        self.assertEqual(len(rows),2)
        self.assertEqual(m.summarize(rows)["by_edition"]["epa-rcra"]["source_native_keys_with_candidates"],2)

    def test_npdes_empty_activity_location_sentinel(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute("CREATE TABLE provider_candidates(program_key TEXT, activity_location TEXT, dataset TEXT, provider_state TEXT, ccn TEXT)")
        db.execute("INSERT INTO provider_candidates VALUES(?,?,?,?,?)",("MN1234567","",*self.a))
        rows = m.read_pairs(db,"epa-npdes",self.eligible,1)
        self.assertEqual(m.exact_profile(rows,self.a)[0]["source_native_key"],["MN1234567",""])
        db.execute("UPDATE provider_candidates SET activity_location='unexpected'")
        with self.assertRaises(ValueError):
            m.read_pairs(db,"epa-npdes",self.eligible,1)

    def test_wrong_schema_rejected(self):
        with self.assertRaises(ValueError):
            m.read_pairs(self.db,"epa-rcra",self.eligible,3)


if __name__ == "__main__":
    unittest.main()
