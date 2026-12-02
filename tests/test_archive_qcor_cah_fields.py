import tempfile,unittest
from pathlib import Path
from scripts import archive_qcor_cah_fields as m
from scripts import qualify_qcor_cah_fields as q
import openpyxl

class CAHArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        p=self.root/"source.xlsx";w=openpyxl.Workbook();s=w.active;s.append(q.HEADER)
        s.append(["011300","Private name","Address","City","AL","00000","Region","AB12","2026-01-01","Complaint","C0886","Generic fixture","Standard","Sensitive narrative",None,None])
        s.append(["011302","Private name","Address","City","WA","00000","Region","AB13","2026-01-02","Unknown fixture","C0000","Generic fixture","Standard",None,None,None])
        w.save(p);w.close();self.rows=[];self.expected=q.qualify(p,self.rows.append)
        self.directory={("hospital","011300"):["AL"],("hospital","011302"):["OR"]}
    def test_proof(self):
        self.assertEqual(m.proof()["source_observations"],56226)
    def test_sqlite_and_association_parity(self):
        links=m.associations(self.rows,self.directory);prior=m.reduced_rows(self.rows);p=self.root/"data.sqlite3"
        m.write(p,self.rows,links);rows,restored=m.read(p)
        self.assertEqual((rows,restored),(self.rows,links))
        s=m.summary(rows,links,self.expected,prior,self.directory)
        self.assertEqual(s["association_states"],{"one_exact_ccn_state_candidate":1,"ccn_state_mismatch":1})
        self.assertEqual(s["confirmed_property_links"],0)
        self.assertTrue(s["historical_reduced_comparison"]["same_reduced_ordinal_population"])
        self.assertFalse(s["historical_reduced_comparison"]["same_raw_workbook"])
    def test_tampered_row_and_link(self):
        links=m.associations(self.rows,self.directory);prior=m.reduced_rows(self.rows)
        bad=list(self.rows);bad[0]=bad[0][:4]+("WA",)+bad[0][5:]
        with self.assertRaises(ValueError):m.validate(bad,self.expected)
        with self.assertRaises(ValueError):m.summary(self.rows,[(2,"no_ccn_candidate",None),links[1]],self.expected,prior,self.directory)
    def test_overlapping_editions_do_not_deduplicate(self):
        prior=m.reduced_rows(self.rows);prior[0]=(10,*prior[0][1:])
        result=m.compare_prior(self.rows,prior)
        self.assertEqual(result["exact_reduced_tuple_multiset_overlap"],2)
        self.assertEqual(result["same_ordinal_reduced_tuple_matches"],1)
        self.assertFalse(result["same_reduced_ordinal_population"])
