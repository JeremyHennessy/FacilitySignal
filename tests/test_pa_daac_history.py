import unittest
from scripts.qualify_pa_daac_history import qualify, compare, HEADER, EDITIONS

def html(rows, heading=EDITIONS[0][1], close=True):
    return ("<h1>"+heading+"</h1><table><tr>"+"".join("<th>"+x+"</th>" for x in HEADER)+"</tr>"+
            "".join("<tr>"+"".join("<td>"+x+"</td>" for x in r)+"</tr>" for r in rows)+("</table>" if close else "")).encode()

class TestPaHistory(unittest.TestCase):
    def test_exact_overlap_not_identity(self):
        a=("Hospital","TEST PRIVATE NAME","YORK","HM","Building Safety")
        b=("Hospital","TEST PRIVATE NAME","BUCKS","HM","Building Safety")
        c=("Hospital","TEST PRIVATE NAME","YORK","M","Patient Care")
        d=("Other","OUT OF SCOPE","YORK","M","Patient Care")
        sa,ka,oa=qualify(html([a,a,b,d]),*EDITIONS[0])
        sb,kb,ob=qualify(html([a,c],heading=EDITIONS[1][1]),*EDITIONS[1])
        r=compare((ka,oa),(kb,ob))
        self.assertEqual(sa["eligible_observations"],3)
        self.assertEqual(sa["composite_category_rows"],3)
        self.assertEqual(sb["single_character_category_rows"],1)
        self.assertEqual(r["shared_native_name_type_county_tuples"],1)
        self.assertEqual(r["left_only_native_name_type_county_tuples"],1)
        self.assertEqual(r["left_posting_rows_at_shared_tuples"],2)
        self.assertEqual(r["shared_full_visible_tuple_literals"],1)
        self.assertEqual(r["left_full_tuple_rows_at_shared_literals"],2)
        self.assertEqual(r["property_links"],0)
        for summary in (sa,sb,r):
            self.assertNotIn("TEST PRIVATE NAME",str(summary))
            self.assertNotIn("OUT OF SCOPE",str(summary))
    def test_wrong_edition_and_incomplete_table_fail(self):
        row=("Hospital","TEST","YORK","M","Patient Care")
        with self.assertRaises(ValueError): qualify(html([row]),*EDITIONS[1])
        with self.assertRaises(ValueError): qualify(html([row],close=False),*EDITIONS[0])
    def test_unclosed_layout_not_source(self):
        row=("Hospital","TEST","YORK","M","Patient Care")
        s,_,_=qualify(b"<table><tr><td>"+html([row]),*EDITIONS[0])
        self.assertEqual(s["unclosed_non_source_tables"],1)
        self.assertEqual(s["eligible_observations"],1)
    def test_category_drift_fails(self):
        row=("Hospital","TEST","YORK","not qualified","Patient Care")
        with self.assertRaises(ValueError): qualify(html([row]),*EDITIONS[0])
