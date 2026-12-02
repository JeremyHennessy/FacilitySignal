import copy
import tempfile
import unittest
from pathlib import Path
from scripts import archive_cms_public_notices as m
from scripts import qualify_cms_public_notices as s

class ArchiveNoticeTests(unittest.TestCase):
    def fixture(self):
        rows=[("2025-01-02","PRIVATE FIXTURE NAME","Termination Notice","001234","Hospital","AL"),
              ("2025-02-03","PRIVATE FIXTURE LAB","Cancellation of Approval to receive Medicare","01D1234567","Clinical Lab","AL"),
              ("2025-03-04","PRIVATE FIXTURE OTHER","Unqualified fixture action","01-234","Clinical Lab","AL")]
        header="".join("<th>"+v+"</th>" for v in s.HEADER)
        return ("<table><tr>"+header+"</tr>"+"".join("<tr>"+"".join("<td>"+v+"</td>" for v in row)+"</tr>" for row in rows)+"</table>").encode()
    def test_private_minimal_roundtrip(self):
        raw=self.fixture();expected=s.qualify(raw);rows=m.project(raw,expected)
        self.assertEqual(rows[1][5],m.EXTRA_ACTION);self.assertIsNone(rows[2][5]);self.assertIsNone(rows[2][7])
        self.assertNotIn("PRIVATE FIXTURE",str(rows));self.assertNotIn("01-234",str(rows))
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"projection.sqlite3";m.write(rows,p);restored,summary=m.read(p,expected)
            self.assertEqual(restored,rows);self.assertEqual(summary["stored_rows"],3)
            self.assertEqual(summary["unresolved_action_rows"],1);self.assertEqual(summary["unresolved_identifier_rows"],1)
            self.assertFalse(summary["public_promotion"]);self.assertEqual(summary["provider_names_retained"],0)
    def test_fail_closed_structural_or_field_tamper(self):
        raw=self.fixture();expected=s.qualify(raw);rows=m.project(raw,expected)
        bad=copy.deepcopy(expected);bad["notice_rows"]+=1
        with self.assertRaises(ValueError):m.project(raw,bad)
        for index,value in ((5,"invented"),(7,"123456"),(4,"ZZ"),(1,"bad")):
            bad=list(rows);row=list(bad[0]);row[index]=value;bad[0]=tuple(row)
            with self.assertRaises(ValueError):m.validate(bad,expected)
    def test_exact_actual_proof(self):
        p=m.proof();self.assertEqual(p["notice_rows"],382);self.assertEqual(p["unknown_action_rows"],4)
        self.assertEqual(p["identifier_shape_counts"]["other"],2);self.assertEqual(p["missing_reported_state_rows"],1)

if __name__=="__main__":unittest.main()
