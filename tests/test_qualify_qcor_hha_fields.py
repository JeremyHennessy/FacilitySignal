import json,tempfile,unittest
from datetime import datetime
from pathlib import Path
import openpyxl
from scripts import qualify_qcor_hha_fields as q

class HHAFields(unittest.TestCase):
    def test_prior_pin(self):
        self.assertEqual(q.validate_prior()["rows"],95789)
    def test_literal_guards(self):
        self.assertEqual(q.category("Complaint",q.SURVEY_TYPES),("Complaint","recognized_literal"))
        self.assertEqual(q.category("arbitrary unqualified text",q.SURVEY_TYPES),(None,"unqualified_literal"))
        self.assertEqual(q.category(" Complaint ",q.SURVEY_TYPES),(None,"unqualified_literal"))
        self.assertEqual(q.state("NY"),("NY","qualified_postal_code"))
        self.assertEqual(q.state("arbitrary"),(None,"unqualified_literal"))
    def test_exact_header_and_retained_shape_only(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.xlsx";b=openpyxl.Workbook();w=b.active;w.append(q.HEADER)
            w.append(["330001","HELD NAME","HELD STREET","HELD CITY","NY","00000","1","E1",datetime(2026,1,1),"Complaint","G0123","HELD DESCRIPTION","Standard","HELD NARRATIVE",None,None,None])
            w.append(["330001","HELD NAME","HELD STREET","HELD CITY","NY","00000","1","E1",datetime(2026,1,1),"unknown literal","G0000","HELD DESCRIPTION","Memo",None,None,None,None])
            b.save(p);b.close()
            rows=[];a=q.qualify(p,rows.append)
            self.assertEqual(a["source_observations"],2)
            self.assertEqual(a["row_kinds"],{"nonmemo_tag":1,"memo":1})
            self.assertEqual(a["survey_type_status"],{"recognized_literal":1,"unqualified_literal":1})
            self.assertEqual(a["source_scoped_event_keys"],1)
            self.assertFalse(a["survey_authority_field_present"]);self.assertFalse(a["correction_fields_present"])
            self.assertEqual(a["retained_row_level_records"],0)
            for forbidden in ("HELD NAME","HELD STREET","HELD DESCRIPTION","HELD NARRATIVE","unknown literal"):
                self.assertNotIn(forbidden,json.dumps(a));self.assertNotIn(forbidden,str(rows))
            self.assertEqual(rows[0][6],"Complaint");self.assertEqual(rows[1][6],None)
    def test_changed_header_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"bad.xlsx";b=openpyxl.Workbook();b.active.append(list(q.HEADER)+["UNREVIEWED EXTRA"]);b.save(p);b.close()
            with self.assertRaises(ValueError):q.qualify(p)
