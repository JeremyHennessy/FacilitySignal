import unittest
from scripts.qualify_cms_cmp_notice_index import qualify

H = "<table><thead><tr><th>Date Action Taken</th><th>Hospital Name</th><th>Effective Date</th></tr></thead><tbody>"
def page(rows):
    return (H + rows + "</tbody></table>").encode()
def row(a="2025-02-01 (PDF)", n="Example Hospital", e="2024-01-01"):
    return f"<tr><td>{a}</td><td>{n}</td><td>{e}</td></tr>"

class NoticeIndexTests(unittest.TestCase):
    def test_multiple_dates_and_review_not_new_notices(self):
        r = qualify(page(row() + row("2026-02-04 (PDF)<br>2026-06-03 (PDF)", "Example Hospital Under Review *")))
        self.assertEqual(r["notice_index_rows"], 2)
        self.assertEqual(r["action_date_mentions"], 3)
        self.assertEqual(r["multi_action_date_rows"], 1)
        self.assertEqual(r["under_review_marker_rows"], 1)
        self.assertEqual(r["retained_source_rows"], 0)
        self.assertNotIn("Example Hospital", str(r))

    def test_malformed_dates_rejected(self):
        for a in ("2025-02-30 (PDF)", "2025-01-01 (PDF) unknown", "2020-01-01 (PDF)"):
            with self.subTest(a=a), self.assertRaises(ValueError):
                qualify(page(row(a)))

    def test_ambiguous_table_rejected(self):
        with self.assertRaises(ValueError):
            qualify(page(row()) + page(row()))

    def test_incomplete_table_rejected(self):
        with self.assertRaises(ValueError):
            qualify((H + row()).encode())
