import json,tempfile,unittest
from datetime import datetime
from pathlib import Path
import openpyxl
from scripts import diagnose_qcor_hha_field_contract as q

class HHAContractDiagnostic(unittest.TestCase):
    def test_header_and_rejected_shape_without_raw_values(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"test.xlsx";b=openpyxl.Workbook();w=b.active
            w.append(list(q.f.HEADER)+["UNKNOWN UNREVIEWED HEADER"])
            w.append(["330001","HELD NAME","HELD STREET","HELD CITY","NY","00000","1","E1",datetime(2026,1,1),"Complaint","G0123","HELD DESCRIPTION","Standard","HELD NARRATIVE",None,None,None,None])
            w.append(["330001","HELD NAME","HELD STREET","HELD CITY","NY","00000","1","JAN_TEST_123",datetime(2026,1,1),"Complaint","G0123","HELD DESCRIPTION","Standard",None,None,None,None,None])
            b.save(p);b.close()
            result=q.profile(p)
            self.assertFalse(result["header_exact_prior"]);self.assertEqual(result["header_roles"][-1]["role"],"unqualified_header_literal")
            self.assertEqual(result["source_observations"],2)
            self.assertEqual(result["prior_core_guard_passed"],1)
            self.assertEqual(result["prior_core_guard_rejected"],{"event_key_shape":1})
            self.assertEqual(result["event_shape_counts"],{"bounded_hyphen_underscore":1,"prior_qualified":1})
            for v in ("UNKNOWN UNREVIEWED HEADER","HELD NAME","HELD NARRATIVE","JAN_TEST_123","330001"):
                self.assertNotIn(v,json.dumps(result))
