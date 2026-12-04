import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import hashlib
import openpyxl
from scripts import archive_qcor_icf_fields as m
from scripts import qualify_qcor_icf_fields as q

class ICFArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        p=self.root/"fixture.xlsx";w=openpyxl.Workbook();s=w.active;s.append(q.HEADER)
        s.append(["011300","Private name","Address","City","AL","00000","Region","AB12","2026-01-01","Complaint","KA123","Generic fixture","Standard","Sensitive narrative",None,None,None])
        s.append(["011300","Private name","Address","City","AL","00000","Region","AB12","2026-01-01","Unknown fixture","W0000","Generic fixture","Memo",None,None,None,None])
        w.save(p);w.close();self.rows=[];self.domain={"KA123"}
        self.expected=q.qualify(p,self.domain,self.rows.append)
    def test_pin(self):self.assertEqual(m.proof()["source_observations"],385707)
    def test_sqlite_exact_fields(self):
        p=self.root/"projection.sqlite3";m.write(p,self.rows);rows=m.read(p)
        self.assertEqual(rows,self.rows);s=m.summary(rows,self.expected,m.reduced_rows(rows),self.domain)
        self.assertEqual(s["tag_selector_membership"],{"selector_member":1,"single_letter_shape_only":1})
        self.assertEqual(s["survey_type_status"],{"recognized_literal":1,"unqualified_literal":1})
        self.assertEqual(s["confirmed_provider_links"],0)
        self.assertNotIn("Private name",str(rows));self.assertNotIn("Unknown fixture",str(rows))
    def test_tamper_and_two_letter_membership(self):
        with self.assertRaises(ValueError):m.validate(self.rows,self.expected,set())
        bad=list(self.rows);bad[0]=bad[0][:4]+("AK",)+bad[0][5:]
        with self.assertRaises(ValueError):m.validate(bad,self.expected,self.domain)
    def test_exact_prior_overlap(self):
        prior=m.reduced_rows(self.rows);prior[0]=(10,*prior[0][1:])
        s=m.compare_prior(self.rows,prior)
        self.assertEqual(s["exact_reduced_tuple_multiset_overlap"],2)
        self.assertEqual(s["same_ordinal_reduced_tuple_matches"],1)
        self.assertFalse(s["same_reduced_ordinal_population"])
    def test_domain_digest_and_count(self):
        with self.assertRaises(ValueError):m.domain_proof(["KA123"])
        codes=sorted("W"+str(n).zfill(4) for n in range(639));digest=hashlib.sha256("\n".join(codes).encode()).hexdigest()
        with patch.object(q,"DOMAIN_COUNTS",{"W":639}),patch.object(q,"DOMAIN_SHA",digest):
            self.assertEqual(m.domain_proof(codes),set(codes))
            with self.assertRaises(ValueError):m.domain_proof(codes[::-1])
        with self.assertRaises(ValueError):m.domain_proof(codes)
    def test_archive_key(self):self.assertTrue(m.storage.prefix_for(m.KEY,m.DIGEST).endswith(m.DIGEST))
if __name__=="__main__":unittest.main()
