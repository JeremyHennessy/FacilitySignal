import unittest
from scripts.qualify_nursing_original_context_reuse import context, exact_flags


class OriginalContextTests(unittest.TestCase):
    provider={"address":"TEST ST", "city":"EXAMPLE CITY", "zip":"00123", "state":"NY"}

    def test_tag_version_original_literal(self):
        res=context(self.provider,set(),"fire_citations",9)
        self.assertEqual(res["Location"],"TEST ST,EXAMPLE CITY,NY,00123")
        self.assertEqual(res["Tag Version"],"New")
        self.assertEqual(res["Processing Date"],"2026-10-01")
        self.assertEqual(res["ZIP Code"],"00123")

    def test_nonblank_footnote_does_not_become_a_boolean(self):
        self.assertEqual(context(self.provider,{9},"health_citations",9)["Survey Footnote"],"29")
        self.assertEqual(context(self.provider,{9},"health_citations",10)["Survey Footnote"],"")
        self.assertEqual(exact_flags("health_citations",{"Survey Footnote":"29"}),("Survey Footnote","29"))

    def test_new_edition_literal_breaks_contract(self):
        for family,key,value in (("health_citations","Survey Footnote"," 29"),
                                 ("health_citations","Survey Footnote","3"),
                                 ("fire_citations","Tag Version","Old")):
            with self.subTest(family=family),self.assertRaisesRegex(ValueError,"out-of-domain"):
                exact_flags(family,{key:value})

    def test_integer_postal_code_cannot_lose_a_leading_zero(self):
        with self.assertRaisesRegex(ValueError,"location strings"):
            context(dict(self.provider,zip=123),set(),"fire_citations",3)


if __name__=="__main__":unittest.main()
