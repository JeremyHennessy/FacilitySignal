import unittest
from scripts.qualify_pa_daac_posted_surveys import qualify, HEADER, EDITION

def html(rows, header=HEADER):
    return ("<h1>"+EDITION+"</h1><table><tr>"+"".join("<th>"+x+"</th>" for x in header)+"</tr>"+
            "".join("<tr>"+"".join("<td>"+x+"</td>" for x in r)+"</tr>" for r in rows)+"</table>").encode()

class TestPaDaac(unittest.TestCase):
    def test_grain_and_exclusions(self):
        row = ("Hospital", '<a href="https://example.invalid/private">TEST HOSPITAL</a>', "YORK", "HM", "Building Safety")
        r = qualify(html([row,row,("Ambulatory Surgical Center","TEST ASC","BUCKS","2","Patient Care"),("Other","EXCLUDED NAME","YORK","M","Patient Care")]))
        self.assertEqual(r["source_observations"],4)
        self.assertEqual(r["eligible_observations"],3)
        self.assertEqual(r["repeated_visible_tuple_excess"],1)
        self.assertEqual(r["survey_type_counts"],{"Building Safety":2,"Patient Care":1})
        self.assertEqual(r["excluded_other_facility_types"],1)
        self.assertEqual(r["survey_documents_requested"],0)
        self.assertNotIn("TEST HOSPITAL",str(r))
        self.assertNotIn("EXCLUDED NAME",str(r))
        self.assertNotIn("example.invalid",str(r))
    def test_fail_closed(self):
        row = ("Hospital","TEST","YORK","M","Patient Care")
        for bad in [html([row], HEADER[:-1]),html([row[:-1]]),html([(*row[:-1],"Unexpected")]),html([row]).replace(b"Oct 2026",b"Sep 2026"),html([row])+html([row])]:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError): qualify(bad)

    def test_closed_source_inside_unfinished_layout(self):
        row = ("Hospital","TEST","YORK","M","Patient Care")
        source = html([row])
        result = qualify(b"<table><tr><td>"+source)
        self.assertEqual(result["unclosed_non_source_tables"],1)
        self.assertEqual(result["eligible_observations"],1)
        with self.assertRaises(ValueError): qualify(source.removesuffix(b"</table>"))
        with self.assertRaises(ValueError): qualify(source+source.removesuffix(b"</table>"))
