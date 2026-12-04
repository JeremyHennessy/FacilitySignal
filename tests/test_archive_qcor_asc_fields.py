import tempfile,unittest
from pathlib import Path
import openpyxl
from scripts import archive_qcor_asc_fields as m
from scripts import qualify_qcor_asc_fields as q

class ASCArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        p=self.root/"source.xlsx";w=openpyxl.Workbook();s=w.active;s.append(q.HEADER)
        s.append(["01C0001000","Private name","Address","City","AL","00000","Region","AB12","2026-01-01","Complaint","Q0181","Generic fixture","Standard","Sensitive narrative",None,None,None])
        s.append(["01C0001002","Private name","Address","City","WA","00000","Region","AB13","2026-01-02","Unknown fixture","Q0000","Generic fixture","Memo",None,None,None,None])
        w.save(p);w.close();self.rows=[];self.expected=q.qualify(p,self.rows.append)
    def test_actual_proof(self):
        self.assertEqual(m.proof()["source_observations"],61524)
    def test_sqlite_full_projection(self):
        p=self.root/"data.sqlite3";m.write(p,self.rows);rows=m.read(p)
        self.assertEqual(rows,self.rows);s=m.summary(rows,self.expected,m.reduced_rows(rows))
        self.assertEqual(s["enriched_row_kinds"],{"nonmemo_tag":1,"memo":1})
        self.assertEqual(s["survey_type_status"],{"recognized_literal":1,"unqualified_literal":1})
        self.assertEqual(s["confirmed_provider_links"],0)
        self.assertEqual(s["identifier_namespace"],"ASC_REPORTED_LONG_IDENTIFIER")
        self.assertNotIn("Private name",str(rows));self.assertNotIn("Unknown fixture",str(rows))
        self.assertTrue(s["historical_reduced_comparison"]["same_reduced_ordinal_population"])
    def test_tamper_rejected(self):
        bad=list(self.rows);bad[0]=bad[0][:4]+("WA",)+bad[0][5:]
        with self.assertRaises(ValueError):m.validate(bad,self.expected)
        bad=list(self.rows);bad[0]=bad[0][:1]+("011300",)+bad[0][2:]
        with self.assertRaises(ValueError):m.validate(bad,self.expected)
    def test_prior_overlap_not_identity(self):
        prior=m.reduced_rows(self.rows);prior[0]=(10,*prior[0][1:])
        r=m.compare_prior(self.rows,prior)
        self.assertEqual(r["exact_reduced_tuple_multiset_overlap"],2)
        self.assertEqual(r["same_ordinal_reduced_tuple_matches"],1)
        self.assertFalse(r["same_reduced_ordinal_population"])
        self.assertFalse(r["same_raw_workbook"])
    def test_unresolved_kind(self):
        self.assertEqual(m.enriched_kind("Q0000","Standard","recognized_literal"),"unresolved_tag_kind")
        self.assertEqual(m.enriched_kind("Q0181",None,"unqualified_literal"),"unresolved_tag_kind")
        self.assertEqual(m.enriched_kind("Q0000","Memo","recognized_literal"),"memo")
    def test_archive_key(self):
        self.assertTrue(m.storage.prefix_for(m.KEY,m.DIGEST).endswith(m.DIGEST))
if __name__=="__main__":unittest.main()
