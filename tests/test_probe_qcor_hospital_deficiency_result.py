import unittest
from urllib.parse import parse_qs
from scripts import probe_qcor_hospital_deficiency_result as m

class ResultContractTests(unittest.TestCase):
    def fixture(self):
        return b'<form action="/Deficiency_Count_Hospitals" method="post"><input type="hidden" name="token" value="fixture-secret"><input type="checkbox" name="uncorrected" value="Y"><select name="year_type"><option value="FY">Fiscal Year</option><option value="CY">Calendar Year</option></select><select name="begin_year"><option value="2025">2025</option></select><select name="end_year"><option value="2025">2025</option></select><select name="other"><option selected value="all">All</option></select></form>'
    def test_explicit_year_and_correction_filter(self):
        q=parse_qs(m.form_body(self.fixture()).decode())
        self.assertEqual(q["year_type"],["CY"])
        self.assertEqual(q["begin_year"],["2025"])
        self.assertEqual(q["end_year"],["2025"])
        self.assertEqual(q["uncorrected"],["Y"])
        self.assertEqual(q["other"],["all"])
    def test_fail_closed_when_explicit_year_unavailable(self):
        with self.assertRaises(ValueError):m.form_body(self.fixture().replace(b'2025',b'2024'))
    def test_unclosed_table_diagnostic_without_cell_values(self):
        raw=b'<table><tr><td>fixture-private</td></tr><table><tr><td>nested</td></tr></table>'
        self.assertEqual(m.table_shape_metadata(raw)["closed_tables"],1)
        self.assertEqual(m.table_shape_metadata(raw)["unclosed_table_depth"],1)
        self.assertNotIn("fixture-private",str(m.table_shape_metadata(raw)))
        with self.assertRaisesRegex(ValueError,"table structure bound"):m.result_contract(raw,"0"*64)
    def test_closed_table_diagnostic_never_emits_unknown_values(self):
        raw=b'<table><table><tr><td>State</td><td>Deficiency Count</td></tr><tr><td>fixture-private</td><td>17</td></tr></table>'
        repaired=raw+b'</table>'
        d=m.closed_table_header_diagnostic(raw,repaired)
        self.assertEqual(d["complete_raw_tables_matched"],1)
        self.assertEqual(d["raw_closed_tables"][0]["header_vocabulary"][0]["known_header_terms"],["state","deficiency count"])
        self.assertNotIn("fixture-private",str(d));self.assertNotIn("'17'",str(d))
    def test_normalized_probe_requires_exact_complete_table_parity(self):
        inner=b'<table><tr><th>State</th><th>Deficiency Count</th></tr><tr><td>fixture-private</td><td>17</td></tr></table>'
        raw=b'<table><table>'+inner
        repaired=raw+b'</table></table>'
        r=m.normalized_result_probe(raw,repaired,"0"*64)
        self.assertTrue(r["complete_raw_table_parity"])
        self.assertEqual(r["deficiency_header_candidates"],1)
        self.assertEqual(r["retained_source_rows"],0)
        self.assertNotIn("fixture-private",str(r))
        with self.assertRaisesRegex(ValueError,"complete table cell parity"):
            m.normalized_result_probe(raw,repaired.replace(b'17',b'18'),"0"*64)
    def test_report_metadata_contains_no_row_values(self):
        r=m.result_contract(b'<table><tr><th>State</th><th>Deficiency Count</th></tr><tr><td>fixture-state</td><td>17</td></tr></table>',"0"*64)
        self.assertEqual(r["deficiency_header_candidates"],1)
        self.assertEqual(r["retained_source_rows"],0)
        self.assertNotIn("fixture-state",str(r))
        self.assertFalse(r["public_promotion"])
if __name__=="__main__":unittest.main()
