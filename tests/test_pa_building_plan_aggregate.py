import unittest
from scripts.qualify_pa_building_plan_aggregate import qualify, TITLE, SCOPE

def page(body):
    return ("<h1>"+TITLE+"</h1><p>"+SCOPE+"</p>"+body+"<p>JOSH SHAPIRO, Governor</p>").encode()

class TestBuildingPlanAggregate(unittest.TestCase):
    def test_aggregate_only(self):
        r = qualify(page("<div>PRIVATE TEST | FacID: 123456-01 | FacType: Hospital</div>"
                         "<div>PRIVATE ADDRESS</div><table><tr><td>01</td><td>01/02/2026</td><td>replace MRI and chiller</td></tr>"
                         "<tr><td>02</td><td>01/03/2026</td><td>revision to MRI</td></tr></table>"
                         "<div>OTHER | FacID: 123456-01 | FacType: Other</div><div>01 02/02/2026 boiler</div>"))
        self.assertEqual(r["header_occurrences"],2)
        self.assertEqual(r["distinct_native_id_literals"],1)
        self.assertEqual(r["date_marker_occurrences"],3)
        self.assertEqual(r["selected_type_marker_counts"],{"Hospital":2})
        self.assertEqual(r["broad_topic_marker_counts"],{"mri":2,"chillers":1})
        self.assertEqual(r["excluded_type_markers"],1)
        self.assertEqual(r["retained_rows"],0)
        for s in ("PRIVATE","123456","replace MRI"):
            self.assertNotIn(s,str(r))
    def test_nonpipe_and_unqualified_native_id(self):
        result = qualify(page("FacID: 123456-01 FacType: Hospital 01 01/02/2026 MRI "
                              "FacID: nonnumeric FacType: Hospital 01 01/03/2026 chiller"))
        self.assertEqual(result["date_marker_occurrences"],2)
        self.assertEqual(result["unqualified_id_headers"],1)
        self.assertEqual(result["unqualified_id_markers"],1)
        self.assertEqual(result["broad_topic_marker_counts"],{"mri":1})
    def test_unparsed_header_fails(self):
        with self.assertRaises(ValueError):
            qualify(page("FacID: not-an-id | FacType: Hospital 01 01/02/2026 MRI"))
    def test_missing_footer_fails(self):
        with self.assertRaises(ValueError):
            qualify(page("FacID: 123456-01 | FacType: Hospital 01 01/02/2026 MRI").replace(b"JOSH SHAPIRO, Governor",b""))
    def test_invalid_date_fails(self):
        with self.assertRaises(ValueError):
            qualify(page("FacID: 123456-01 | FacType: Hospital 01 02/30/2026 MRI"))
