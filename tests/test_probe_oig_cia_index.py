import unittest
from scripts.probe_oig_cia_index import qualify, qualify_remaining, ContractError

def page(rows, header="Showing 1–2 of 334 Agreements Sorted by Latest Update"):
    return ("<html><body><p>"+header+"</p>"+rows+"</body></html>").encode()

ROWS = "<h2>PRIVATE NAME</h2><p>Place • Corporate Integrity Agreement • Effective Nov 05, 2026</p><h2>PRIVATE OTHER</h2><p>Place • Integrity Agreement • Closed Oct 07, 2026</p>"

class ProbeTest(unittest.TestCase):
    def test_scope_and_privacy(self):
        result = qualify(page(ROWS))
        self.assertEqual(result["qualified_page_observations"], 2)
        self.assertEqual(result["catalog_advertised_count"], 334)
        self.assertEqual(result["types"], {"Corporate Integrity Agreement": 1, "Integrity Agreement": 1})
        self.assertEqual(result["status_date_labels"], {"Effective": 1, "Closed": 1})
        self.assertNotIn("PRIVATE", str(result))
        self.assertEqual(result["retained_rows"], 0)
        self.assertFalse(result["public_promotion"])
    def test_incomplete_page(self):
        with self.assertRaisesRegex(ContractError, "metadata_count"):
            qualify(page(ROWS, "Showing 1–3 of 334 Agreements Sorted by Latest Update"))
    def test_unknown_type(self):
        with self.assertRaisesRegex(ContractError, "metadata_count"):
            qualify(page(ROWS.replace("Corporate Integrity Agreement", "Unknown Agreement")))
    def test_invalid_date(self):
        with self.assertRaisesRegex(ContractError, "date_domain"):
            qualify(page(ROWS.replace("Nov 05", "Nov 99")))
    def test_duplicate_header(self):
        with self.assertRaisesRegex(ContractError, "page_header"):
            qualify(page(ROWS+"Showing 1–2 of 334 Agreements Sorted by Latest Update"))
    def test_nonfirst_page(self):
        with self.assertRaisesRegex(ContractError, "page_range"):
            qualify(page(ROWS, "Showing 21–22 of 334 Agreements Sorted by Latest Update"))

    def test_second_page_exact_range_and_total(self):
        rows = "<p>Place • Corporate Integrity Agreement • Effective May 04, 2026</p>" * 20
        result = qualify(page(rows, "Showing 21–40 of 334 Agreements Sorted by Latest Update"), page=2)
        self.assertEqual(result["qualified_page_observations"], 20)
        self.assertEqual(result["scope"], "second_page_metadata_only")
        for header in ("Showing 1–20 of 334 Agreements Sorted by Latest Update", "Showing 21–40 of 335 Agreements Sorted by Latest Update", "Showing 21–39 of 334 Agreements Sorted by Latest Update"):
            with self.assertRaises(ContractError):
                qualify(page(rows, header), page=2)

    def test_page_scope(self):
        with self.assertRaisesRegex(ContractError, "page_scope"):
            qualify(page(ROWS), page=18)

    def test_final_page_exact_partial_range(self):
        rows = "<p>Place • Integrity Agreement • Closed May 04, 2026</p>" * 14
        result = qualify(page(rows, "Showing 321–334 of 334 Agreements Sorted by Latest Update"), page=17)
        self.assertEqual(result["qualified_page_observations"], 14)
        with self.assertRaises(ContractError):
            qualify(page(rows, "Showing 321–334 of 335 Agreements Sorted by Latest Update"), page=17)

    def test_remaining_batch_no_repeat_and_no_identity_claim(self):
        from contextlib import redirect_stdout
        import io
        visited = []
        def fetch(n):
            visited.append(n)
            first, last = (n-1)*20+1, min(n*20,334)
            rows = "<p>PRIVATE • Integrity Agreement • Closed May 04, 2026</p>" * (last-first+1)
            return qualify(page(rows, f"Showing {first}–{last} of 334 Agreements Sorted by Latest Update"), page=n)
        with redirect_stdout(io.StringIO()) as out:
            result = qualify_remaining(fetch)
        self.assertEqual(visited, list(range(3,18)))
        self.assertEqual(result["page_observations"],294)
        self.assertFalse(result["snapshot_consistency_established"])
        self.assertNotIn("PRIVATE",out.getvalue())

    def test_remaining_stops_at_first_failure(self):
        visited = []
        def fetch(n):
            visited.append(n)
            raise ContractError("transport")
        with self.assertRaisesRegex(ContractError,"transport"):
            qualify_remaining(fetch)
        self.assertEqual(visited,[3])
