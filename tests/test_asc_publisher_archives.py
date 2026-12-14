import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from zipfile import ZipFile

from scripts import audit_asc_publisher_archives as a


class AscAlternativeTests(unittest.TestCase):
    def test_unknown_text_and_rows_never_leave_archive(self):
        f = io.BytesIO()
        with ZipFile(f, "w") as z:
            z.writestr("secretname.csv", "CCN,Survey Agency,private text\n001123,secret,data\n")
            z.writestr("unknown.pdf", "private")
        out = a.inspect_archive(f)
        self.assertEqual(out[0]["headers"][0]["potential_authority_headers"], ["surveyagency"])
        self.assertEqual(out[0]["headers"][0]["unknown"], 1)
        self.assertEqual(out[1]["schema"], "uninspected")
        self.assertNotRegex(json.dumps(out), "001123|secret|private")
        with patch.object(a, "LIMIT", 2), self.assertRaises(ValueError):
            a.inspect_archive(f)

    def test_forbidden_response_stops_without_retry(self):
        with patch.object(a, "build_opener") as opener:
            opener.return_value.open.side_effect = HTTPError("https://example.org", 403, "held", {}, None)
            out = a.inspect_one("https://example.org")
            self.assertEqual((out["http"], out["rows_admitted"]), (403, 0))
            self.assertFalse(out["authority_verified"])
            opener.return_value.open.assert_called_once()

    def test_exact_triples_preserve_multiplicity_and_ignore_bad_keys(self):
        from scripts.audit_asc_publisher_event_overlap import compare, read_public
        ccn = "01C0000001"
        exact = (ccn, "E1", "2020-01-01")
        result = compare([exact, exact, (ccn, "E2", "2020-01-01"),
                          (ccn, "E1", "2020-01-02"), (ccn, "E1", "01/01/20"),
                          ("1C0000001", "E1", exact[2]), (ccn, 1, exact[2])], {exact: 1})
        self.assertEqual(result["matching_tuples"], 1)
        self.assertEqual(result["equal_row_multiplicity"], 0)
        self.assertEqual(result["distinct_tuples"], 3)
        self.assertEqual(result["excluded_first_reason"], dict(date=1, provider=1, event=1))
        self.assertNotIn(ccn, json.dumps(result))
        self.assertEqual(len(read_public()), 13755)
