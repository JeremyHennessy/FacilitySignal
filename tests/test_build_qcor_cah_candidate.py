import copy
import tempfile
import unittest
from pathlib import Path
from scripts import build_qcor_cah_candidate as m
from scripts import archive_qcor_cah_fields as archive

class CandidateTests(unittest.TestCase):
    def test_real_proof_and_prior(self):
        p=m.proof();r=m.local_prior()
        self.assertEqual(len(r),56226)
        self.assertEqual(p["summary"]["historical_reduced_comparison"]["exact_reduced_tuple_multiset_overlap"],len(r))
    def test_projection_scope(self):
        r=[(2,"011300","E1","2025-01-02","AL","qualified_postal_code","complaint","recognized_literal","C0123","standard","recognized_literal","nonmemo_tag"),
           (3,"011301","E2","2025-01-03","AL","qualified_postal_code",None,"unqualified_literal","C0000","memo","recognized_literal","memo")]
        d={("hospital","011300"):["AL"]}
        links=archive.associations(r,d);p=m.project(r,links)
        self.assertEqual(len(p["AL"][0]),len(m.FIELDS))
        self.assertEqual(p["AL"][0][-2:],["one_exact_ccn_state_candidate","AL"])
        self.assertEqual(p["AL"][1][-2:],["no_ccn_candidate",None])
        self.assertIsNone(p["AL"][1][6])
        with self.assertRaises(ValueError):m.project(r,links[::-1])
    def test_shard_files(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"pack";m.write_pack(p,{"AL":[[2,"fixture"]]}, {},{"source_sha256":"a"*64})
            self.assertEqual({x.name for x in (p/"shards").iterdir()},{"AL.json"})
            with self.assertRaises(ValueError):m.write_pack(p,{}, {},{"source_sha256":"a"*64})
