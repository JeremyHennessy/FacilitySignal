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
