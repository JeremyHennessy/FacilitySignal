import tempfile,unittest
from pathlib import Path
import openpyxl
from scripts import qualify_qcor_asc_fields as m

class ASCFieldRecoveryTests(unittest.TestCase):
    def fixture(self,rows,header=m.HEADER):
        td=tempfile.TemporaryDirectory();self.addCleanup(td.cleanup)
        p=Path(td.name)/"source.xlsx";w=openpyxl.Workbook();s=w.active;s.append(header)
        for row in rows:s.append(row)
        w.save(p);w.close();return p
    def row(self,**kw):
        vals=["01C0001000","Private fixture name","Private street","City","AL","00000","Region","AB12","2026-01-01","Standard","C0886","Drugs and biologicals","Standard","Sensitive narrative",None,None,None]
        for key,v in kw.items():vals[int(key.removeprefix("c"))]=v
        return vals
    def test_recovery_grain_and_missingness(self):
        r=m.qualify(self.fixture([self.row(),self.row(c10="C0000",c12="Standard"),self.row(c4=None,c9=None,c12="Memo",c10="E0000")]))
        self.assertEqual(r["source_observations"],3)
        self.assertEqual(r["source_scoped_event_keys"],1)
        self.assertEqual(r["row_kinds"],{"nonmemo_tag":1,"memo":2})
        self.assertEqual(r["enriched_row_kinds"],{"nonmemo_tag":1,"unresolved_tag_kind":1,"memo":1})
        self.assertEqual(r["state_status"],{"qualified_postal_code":2,"missing":1})
        self.assertEqual(r["recognized_survey_types"],{"Standard":2})
        self.assertEqual(r["names_addresses_narratives_retained"],0)
        self.assertNotIn("Private fixture name",str(r));self.assertNotIn("Sensitive narrative",str(r))
    def test_unknown_literal_is_not_exposed(self):
        r=m.qualify(self.fixture([self.row(c4="unknown state",c9="Sensitive person",c12="Other unknown",c11="Secret description")]))
        self.assertEqual(r["unqualified_literal_counts"],{"survey_type":1,"tag_type":1,"reported_state":1})
        for v in ("unknown state","Sensitive person","Other unknown","Secret description"):self.assertNotIn(v,str(r))
    def test_header_drift_fails_closed(self):
        with self.assertRaises(ValueError):m.qualify(self.fixture([self.row()],header=m.HEADER[:-1]+("Unexpected",)))
    def test_invalid_tag_rejected(self):
        with self.assertRaises(ValueError):m.qualify(self.fixture([self.row(c10="BAD TAG")]))
    def test_event_keys_preserve_date_and_provider(self):
        r=m.qualify(self.fixture([self.row(),self.row(c8="2026-01-02"),self.row(c0="01C0001002")]))
        self.assertEqual(r["source_scoped_event_keys"],3)
        self.assertEqual(r["distinct_provider_keys"],2)

    def test_exact_official_link(self):
        caption="Download full ASC 2567 dataset (Excel/XLSX)"
        self.assertEqual(m.resolve_download('<a href="/downloadASC2567">'+caption+'</a>'),m.URL)
        for url in ("https://elsewhere.example/downloadASC2567","/downloadXRAY2567","/downloadASC2567?changed=1"):
            with self.assertRaises(ValueError):m.resolve_download('<a href="'+url+'">'+caption+'</a>')
