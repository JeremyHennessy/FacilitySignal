import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from scripts import build_cms_cmp_notice_candidate as m

class CMPNoticeDeliveryTests(unittest.TestCase):
    def fixture(self):
        actions=[(1,"Example Hospital","CMP Notice","2025-01-02","mdy_only",[["hospital","AA","123456"]]),
                 (2,"Other Hospital","CMP Notice",None,"ambiguous",[])]
        rows=[(1,"Example Hospital","2024-01-01",0,[("2025-01-02","https://www.cms.gov/files/document/a.pdf","0"*64,"pdf_path_qualified")]),
              (2,"Other Hospital","2024-01-01",0,[("2025-01-03",None,"1"*64,"unresolved_non_pdf_suffix")])]
        expected=m.qual.analyze(rows,actions,2,2)
        meta={"source_sha256":"2"*64}
        return rows,actions,expected,meta
    def test_projection_omits_urls_and_preserves_missingness(self):
        rows,actions,expected,meta=self.fixture()
        records=m.project(rows,actions)
        self.assertNotIn("https://",str(records))
        self.assertEqual(records[0][-1][0][2:],[ [1],["hospital","AA","123456"]])
        self.assertEqual(records[1][-1][0][2:],[[],None])
        summary=m.validate_records(records,actions,expected)
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)/"pack";m.write_pack(root,meta,records,summary)
            self.assertEqual(m.verify_pack(root,meta,actions,expected)["source_rows"],2)
            p=root/"shards/notices.json";p.write_text(p.read_text()+" ")
            with self.assertRaises(ValueError):m.verify_pack(root,meta,actions,expected)
    def test_tampered_candidate_and_name_rejected(self):
        rows,actions,expected,meta=self.fixture();records=m.project(rows,actions)
        bad=copy.deepcopy(records);bad[1][-1][0][2]=[2]
        with self.assertRaises(ValueError):m.validate_records(bad,actions,expected)
        bad=copy.deepcopy(records);bad[0][1]="fixture@example.test"
        with self.assertRaises(ValueError):m.validate_records(bad,actions,expected)
if __name__=="__main__":unittest.main()
