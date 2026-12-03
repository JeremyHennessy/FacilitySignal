import io
import unittest
from email.message import Message
from unittest.mock import patch
from scripts import qualify_cms_hospital_remaining_contracts as q

class Response(io.BytesIO):
    def __init__(self, raw, url):
        super().__init__(raw)
        self.url = url
        self.headers = Message()
        self.headers["Content-Type"] = "text/csv"
    def geturl(self):
        return self.url

class RemainingContractsTests(unittest.TestCase):
    def test_pins(self):
        p = q.pins()
        self.assertEqual(set(p), set(q.IDS))
        self.assertEqual(len(p), 11)
    def test_header(self):
        self.assertEqual(q.header(b'\xef\xbb\xbf"Measure ID","Name, with comma"\r\n'), ["Measure ID", "Name, with comma"])
        for raw in (b"", b"A", b"A,A\n", b"A,\n", b"<html>\n", b"A,\x00B\n", b"A"*(q.MAX_HEADER+1)+b"\n"):
            with self.subTest(raw=raw[:10]):
                with self.assertRaises(ValueError):
                    q.header(raw)
    def test_exact_header_only(self):
        ident = q.IDS[0]
        meta = {k:v for k,v in q.pins()[ident].items() if k!="title"}
        class HeaderOnly(Response):
            def readline(self, size=-1):
                if self.tell() != 0:
                    raise AssertionError("unexpected data row read")
                return super().readline(size)
            def read(self, *args):
                raise AssertionError("unexpected full payload read")
        with patch.object(q.cms, "metadata", return_value=meta) as m, patch.object(q.cms, "count", return_value=4) as n, patch.object(q.cms, "response", return_value=HeaderOnly(b"Measure ID,Score\nPRIVATE_FIXTURE,1\n", meta["url"])):
            r = q.qualify(ident)
        self.assertEqual(r["header_fields"], ["Measure ID", "Score"])
        self.assertEqual(r["publisher_api_count"], 4)
        self.assertEqual(r["csv_data_rows_read"], 0)
        self.assertFalse(r["public_promotion"])
        self.assertEqual(m.call_count, 2)
        self.assertEqual(n.call_count, 2)
        self.assertNotIn("PRIVATE_FIXTURE", str(r))
    def test_changed_distribution_stops_before_csv(self):
        ident = q.IDS[0]
        meta = {k:v for k,v in q.pins()[ident].items() if k!="title"}
        meta["released"] = "2026-12-01"
        with patch.object(q.cms, "metadata", return_value=meta), patch.object(q.cms, "response") as r:
            with self.assertRaises(ValueError):
                q.qualify(ident)
            r.assert_not_called()

if __name__ == "__main__":
    unittest.main()
