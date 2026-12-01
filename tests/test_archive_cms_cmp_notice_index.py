import tempfile
import unittest
from pathlib import Path

from scripts import archive_cms_cmp_notice_index as m


class CMPNoticeArchiveTests(unittest.TestCase):
    def fixture(self):
        return b"""<table><tr><th>Date Action Taken</th><th>Hospital Name</th><th>Effective Date</th></tr>
<tr><td><a href="/files/document/example-1.pdf">2025-01-02 (PDF)</a></td><td>Example Hospital Under Review *</td><td>2024-12-01</td></tr>
<tr><td><a href="/files/document/example-2.pdf">2025-02-03 (PDF)</a><br><a href="/files/document/example-3.pdf">2025-02-04 (PDF)</a></td><td>Example Campus</td><td>2025-01-01</td></tr></table>"""
    def test_native_row_and_reference_grains(self):
        rows=m.parse(self.fixture(),2,3,1,1,0)
        self.assertEqual([r[3] for r in rows],[1,0])
        self.assertEqual(len(rows[1][-1]),2)
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"candidate.sqlite3";m.project(rows,p)
            restored,s=m.reconcile(p,2,3,1,1,0)
            self.assertEqual(rows,restored)
            self.assertEqual(s["source_observations"],2)
            self.assertEqual(s["action_date_mentions"],3)
            self.assertFalse(s["public_promotion"])
            self.assertEqual(s["monetary_amounts_retained"],0)
    def test_reject_nonofficial_link_and_duplicate_reference(self):
        for raw in (self.fixture().replace(b"/files/document/example-1.pdf",b"https://example.test/example.pdf"),
                    self.fixture().replace(b"example-3.pdf",b"example-2.pdf"),
                    self.fixture().replace(b"/files/document/example-1.pdf",b"/files/document/%2e%2e.pdf")):
            with self.assertRaises(ValueError):m.parse(raw,2,3,1,1,0)
    def test_unresolved_reference_is_counted_without_url(self):
        raw=self.fixture().replace(b"example-3.pdf",b"example-3.doc")
        rows=m.parse(raw,2,3,1,1,1)
        self.assertIsNone(rows[1][-1][1][1])
        self.assertEqual(rows[1][-1][1][3],"unresolved_non_pdf_suffix")
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/"candidate.sqlite3";m.project(rows,p)
            restored,s=m.reconcile(p,2,3,1,1,1)
            self.assertEqual(rows,restored)
            self.assertEqual(s["unresolved_document_references"],1)
            self.assertEqual(s["pdf_path_qualified_references"],2)
            with self.assertRaises(ValueError):m.reconcile(p,2,3,1,1,0)
        with self.assertRaises(ValueError):m.parse(raw,2,3,1,1,0)
        for href in ("/files/document/%2fexample","https://example.test/files/document/example","/files/document/example?token=fixture"):
            with self.assertRaises(ValueError):m.reference(href)
    def test_partial_release_blocks_reacquisition(self):
        class Store:
            def __init__(self, rows): self.rows=rows; self.prefix=None
            def list(self, prefix): self.prefix=prefix; return iter(self.rows)
        empty=Store([])
        m.require_empty_release(empty,m.PRIOR_DIGEST)
        self.assertEqual(empty.prefix,m.storage.prefix_for(m.KEY,m.PRIOR_DIGEST)+"/files")
        for rows in ([{"name":"projection.sqlite3"}],[{"name":"audit.json"}],[{"name":"unexpected"}]):
            with self.assertRaises(ValueError):m.require_empty_release(Store(rows),m.PRIOR_DIGEST)
    def test_require_date_mention_and_exact_marker(self):
        with self.assertRaises(ValueError):m.parse(self.fixture().replace(b"Under Review *",b"Unspecified"),2,3,1,1,0)
        with self.assertRaises(ValueError):m.parse(self.fixture().replace(b'<a href="/files/document/example-1.pdf">2025-01-02 (PDF)</a>',b"2025-01-02 (PDF)"),2,3,1,1,0)


if __name__=="__main__":unittest.main()
