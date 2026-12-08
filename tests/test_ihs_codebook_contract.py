import unittest
from scripts.qualify_ihs_codebook_contract import HEADERS, qualify, MAX_BYTES


def fixture(count="8,753", headers=HEADERS):
    return ("<html><p>There are <strong>" + count + "</strong> matches.</p>"
            "<table><tr>" + "".join("<th>" + h + "</th>" for h in headers) +
            "</tr><tr><td>TEST-ROW-DO-NOT-RETAIN</td></tr></table></html>").encode()


class CodebookContractTests(unittest.TestCase):
    def test_exact_contract_and_no_rows(self):
        result = qualify(fixture())
        self.assertEqual(result["publisher_reported_code_count"], 8753)
        self.assertEqual(result["retained_source_rows"], 0)
        self.assertNotIn("TEST-ROW-DO-NOT-RETAIN", str(result))
        self.assertFalse(result["public_promotion"])
        self.assertEqual(len(result["response_sha256"]), 64)

    def test_header_change_fails(self):
        with self.assertRaises(ValueError):
            qualify(fixture(headers=HEADERS[:-1]))

    def test_conflicting_counts_fail(self):
        with self.assertRaises(ValueError):
            qualify(fixture() + b"<p>There are 123 matches.</p>")

    def test_bounds_fail(self):
        for raw in (b"", b"x" * (MAX_BYTES + 1), fixture(count="0"), fixture(count="100001")):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                qualify(raw)

    def test_no_unique_header_fails(self):
        with self.assertRaises(ValueError):
            qualify(fixture() + fixture())

    def test_script_content_ignored(self):
        result = qualify(fixture() + b"<script>There are 23 matches.</script>")
        self.assertEqual(result["publisher_reported_code_count"], 8753)
