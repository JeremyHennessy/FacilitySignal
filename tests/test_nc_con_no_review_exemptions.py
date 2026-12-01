import importlib.util,tempfile,unittest
from pathlib import Path
from scripts.archive_nc_con_no_review_exemptions import HEADER,parse,summarize,project,recover
def table(response="1/30/2026",fid="001234",request="Exemption",approved="Yes",record="5000"):
    vals=[record,"","Fixture Name",fid,"Fixture Business","1/1/2026",request,approved,response,"Replace MRI scanner; change of ownership; serial ABC123","Fixture Analyst"]
    return "<table><tr>"+"".join("<th>"+h+"</th>" for h in HEADER)+"</tr><tr>"+"".join("<td>"+v+"</td>" for v in vals)+"</tr></table>"
class TestExemptions(unittest.TestCase):
    def test_repeated_source_record_is_not_deduplicated(self):
        rows,topics=parse(table()+table("2/1/2026",""),{1,2})
        result=summarize(rows,topics,{1,2})
        self.assertEqual(result["stored_rows"],2)
        self.assertEqual(result["repeated_record_num_rows"],1)
        self.assertEqual(result["fid_value_states"],{"single_six_digit_fid":1,"missing":1})
        self.assertEqual(rows[0][3],"001234")
        self.assertEqual(result["description_mention_counts"],{"mri":2,"replacement":2,"ownership":2})
        self.assertNotIn("Fixture",str(rows))
        self.assertNotIn("ABC123",str(rows))
    def test_unresolved_fid(self):
        rows,topics=parse(table(fid="unknown"),{1})
        self.assertIsNone(rows[0][3])
        self.assertEqual(rows[0][4],"unresolved_fid_literal")
    def test_drift(self):
        for html in (table(request="Unqualified"),table(response="1/1/2025"),table(approved="Unknown"),table().replace("<th>fid</th>","<th>id</th>")):
            with self.subTest(html=html),self.assertRaises(ValueError):parse(html,{1})
    def test_full_fixture_sqlite_recovery(self):
        html="".join(table(f"{i}/28/2026",record=str(5000+i)) for i in range(1,11))
        rows,topics=parse(html)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"projection.sqlite3"; summary=project(rows,topics,path)
            self.assertEqual(recover(path,summary),(10,30))

    def test_known_edition_blank_span_and_extra_close(self):
        html="</table>"+table().replace("<td></td><td>Fixture Name</td><td>001234</td>",'<td colspan="3">&nbsp;</td>')
        with self.assertRaises(ValueError):parse(html,{1})
        # The dedicated NC workflow pins html5lib. Other source workflows
        # intentionally omit it: verify fail-closed behavior in that environment.
        if importlib.util.find_spec("html5lib") is None:
            with self.assertRaises(ImportError):parse(html,{1},known_edition=True)
            return
        rows,topics=parse(html,{1},known_edition=True)
        self.assertEqual(rows[0][3:6],(None,"missing","missing"))
        with self.assertRaises(ValueError):parse(html.replace("&nbsp;","Unqualified"),{1},known_edition=True)
        with self.assertRaises(ValueError):parse(html.replace('colspan="3"','colspan="2"'),{1},known_edition=True)
    def test_source_date_order_anomaly_preserved(self):
        rows,topics=parse(table(response="1/2/2026").replace("1/1/2026","1/3/2026"),{1})
        self.assertEqual(rows[0][6:8],("2026-01-03","2026-01-02"))
        self.assertEqual(summarize(rows,topics,{1})["received_after_response_rows"],1)

    def test_blank_approval_is_not_a_denial_or_approval(self):
        rows,topics=parse(table(approved="&nbsp;"),{1})
        self.assertEqual(rows[0][9],"")
        self.assertEqual(summarize(rows,topics,{1})["approval_missing_rows"],1)
