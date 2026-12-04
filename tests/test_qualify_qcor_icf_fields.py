import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import hashlib
import openpyxl
from scripts import qualify_qcor_icf_fields as m

class ICFRecoveryTests(unittest.TestCase):
    def fixture(self,rows,header=m.HEADER):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup);p=Path(td.name)/"x.xlsx"
        w=openpyxl.Workbook();ws=w.active;ws.append(header)
        for row in rows:ws.append(row)
        w.save(p);w.close();return p
    def row(self,tag="KA123",typ="Standard",survey="Complaint",st="AL",event="AB12"):
        return ["011300","Private name","Address","City",st,"00000","Region",event,"2026-01-01",survey,tag,"Generic fixture",typ,"Sensitive narrative",None,None,None]
    def test_prior(self):m.validate_prior()
    def test_exact_two_letter_and_legacy_semantics(self):
        d={"KA123","KS123","KL123","W0000"}
        r=m.qualify(self.fixture([self.row(),self.row("KS123"),self.row("KL123"),self.row("W0000","Memo")]),d)
        self.assertEqual(r["source_observations"],4);self.assertEqual(r["enriched_row_kinds"],{"memo":1,"nonmemo_tag":3})
        self.assertEqual(r["tag_selector_membership"],{"selector_member":4});self.assertEqual(r["source_scoped_event_keys"],1)
    def test_unqualified_values_held(self):
        r=m.qualify(self.fixture([self.row(survey="Unqualified private fixture",typ="Unknown category",st="Unqualified state")]),{"KA123"})
        self.assertEqual(r["unqualified_literal_counts"],{"reported_state":1,"survey_type":1,"tag_type":1})
        self.assertEqual(r["enriched_row_kinds"],{"unresolved_tag_kind":1})
        for x in ("Private name","Sensitive narrative","Unqualified private fixture","Unknown category","Unqualified state","Generic fixture"):
            self.assertNotIn(x,str(r))
    def test_two_letter_requires_exact_membership(self):
        with self.assertRaises(ValueError):m.qualify(self.fixture([self.row("KL123")]),{"KA123"})
        with self.assertRaises(ValueError):m.qualify(self.fixture([self.row("ZZ123")]),{"ZZ123"})
    def test_header_drift_fails(self):
        with self.assertRaises(ValueError):m.qualify(self.fixture([self.row()],m.HEADER[:-1]+("Unexpected",)),{"KA123"})
    def test_conflicting_kind_not_deficiency(self):
        r=m.qualify(self.fixture([self.row("W0000","Standard"),self.row("W0123","Memo")]),set())
        self.assertEqual(r["enriched_row_kinds"],{"memo":1,"unresolved_tag_kind":1})
    def test_report_domain_and_exact_link(self):
        d={"KA123","KS123","KL123"};sha=hashlib.sha256("\n".join(sorted(d)).encode()).hexdigest()
        raw=b'<a href="/downloadICFIID2567">Download full ICF-IID 2567 dataset (Excel/XLSX)</a><select name="tag"><option value="KA123">x</option><option value="KS123">y</option><option value="KL123">z</option></select>'
        # Test the parser contract using a small replacement pin, not a production domain change.
        with patch.object(m,"DOMAIN_COUNTS",{"KA":1,"KS":1,"KL":1}),patch.object(m,"DOMAIN_SHA",sha):
            with self.assertRaises(ValueError):m.report_contract(raw) # 639 required
        with self.assertRaises(ValueError):m.report_contract(raw.replace(b"/downloadICFIID2567",b"/downloadASC2567"))
if __name__=="__main__":unittest.main()
