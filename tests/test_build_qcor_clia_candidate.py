import tempfile,unittest
from pathlib import Path
from scripts import build_qcor_clia_candidate as b

class Lookup:
    def get(self,registry,key):
        assert registry=="clia"
        return {"record":[3,"NY"],"directory_candidates":[]} if key=="01D0001001" else None

def fixture():
    rows=[(2,"01D0001001","E1","2025-01-01","D0100","nonmemo_tag","NY","qualified_postal_code"),
          (3,"01D0001001","E1","2025-01-01","D0000","memo","NY","qualified_postal_code"),
          (4,"01D0001002","E2","2025-01-02","D0200","nonmemo_tag","NJ","qualified_postal_code")]
    q={"blank_rows":0,"rejected_rows":0,"input_rows":3,"qualified_in_memory_rows":3,"row_kinds":{"nonmemo_tag":2,"memo":1},
       "distinct_clia_identifiers":2,"source_scoped_event_keys":2,"event_keys_with_nonmemo_tags":2,
       "event_keys_without_nonmemo_tags":0,"header":b.archive.proof()["header"],"field_presence_nonblank":[3]*15}
    s=b.archive.validate(rows,q);pin={"summary":s,"publisher":{"projected_rows_sha256":b.archive.digest(rows)}}
    lookup=Lookup();pairs,actual=b.qual.analyze(rows,lookup,3);actual["candidate_rows_sha256"]=b.archive.digest(pairs)
    meta={"source_sha256":b.archive.DIGEST,"fields":b.FIELDS}
    return b.project(rows,pairs),meta,lookup,actual,q,pin

class CLIAProjection(unittest.TestCase):
    def test_exact_proof(self):
        self.assertEqual(b.proof()["source_observations"],187643)
    def test_preserve_unmatched_and_shard_parity(self):
        rows,meta,lookup,expected,q,pin=fixture()
        self.assertEqual(rows[-1][-2:],["no_clia_registry_candidate",None])
        summary=b.validate(rows,lookup,expected,q,pin)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"pack";b.write_pack(p,meta,rows,summary);result=b.verify_pack(p,meta,lookup,expected,q,pin)
            self.assertEqual((result["source_rows"],result["shards"]),(3,2))
            (p/"shards/NY.json").write_text("{}")
            with self.assertRaises(ValueError):b.verify_pack(p,meta,lookup,expected,q,pin)
    def test_fake_association_rejected(self):
        rows,meta,lookup,expected,q,pin=fixture();rows[-1][-2:]=["clia_registry_candidate",4]
        with self.assertRaises(ValueError):b.validate(rows,lookup,expected,q,pin)
    def test_missing_row_rejected(self):
        rows,meta,lookup,expected,q,pin=fixture()
        with self.assertRaises(ValueError):b.validate(rows[:-1],lookup,expected,q,pin)
    def test_wrong_namespace(self):
        with self.assertRaises(ValueError):b.project([(2,"01D0001001")],[(2,"clia_registry_candidate",("iqies",3))])
