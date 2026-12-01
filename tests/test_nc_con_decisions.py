import tempfile,unittest
from pathlib import Path
from scripts import archive_nc_con_decisions as m

def fixture(months=range(1,11)):
    header="<tr>"+"".join("<th>"+v+"</th>" for v in m.HEADER)+"</tr>"
    tables=[]
    for i in months:
        values=["Wake","J-0128"+str(i).zfill(2)+"-26","Example Hospital","061205","HOSPITAL",
                "Develop two beds and acquire MRI; relocation",f"{i}/1/2026",f"{i}/20/2026","Conditional Approval","Findings"]
        tables.append("<table>"+header+"<tr>"+"".join("<td>"+v+"</td>" for v in values)+"</tr></table>")
    return "<html><body>"+"".join(tables)+"</body></html>"

class NCDecisionTests(unittest.TestCase):
    def test_complete_scope_restore_and_minimization(self):
        rows,topics=m.parse(fixture())
        self.assertEqual(len(rows),10)
        self.assertEqual(rows[0][3],"061205")
        self.assertIn((1,"mri_mention"),topics)
        self.assertIn((1,"bed_mention"),topics)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"projection.sqlite3";s=m.project(rows,topics,p)
            self.assertEqual(m.recover(p,s),(10,len(topics)))
            self.assertEqual(s["confirmed_installed_units"],0)
            self.assertFalse(s["public_promotion"])
            self.assertNotIn(b"Example Hospital",p.read_bytes())
            self.assertNotIn(b"Develop two beds",p.read_bytes())
    def test_missing_month_fails(self):
        with self.assertRaises(ValueError):m.parse(fixture(range(1,10)))
    def test_width_and_decision_drift_fail(self):
        with self.assertRaises(ValueError):m.parse(fixture().replace("<td>Wake</td>","",1))
        with self.assertRaises(ValueError):m.parse(fixture().replace("Conditional Approval","other",1))
    def test_missing_fid_is_not_a_ccn(self):
        rows,_=m.parse(fixture().replace("061205","",1))
        self.assertIsNone(rows[0][3]);self.assertEqual(rows[0][4],"missing")
