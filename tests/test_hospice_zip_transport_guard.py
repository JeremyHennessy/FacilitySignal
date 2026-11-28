from dataclasses import replace
from http.client import HTTPResponse, IncompleteRead
import io
from unittest import TestCase
from unittest.mock import patch

from scripts import hospice_zip_transport_guard as g

q=g.source
DATA=b"fixture-normal-entity"
PINS=replace(q.EXACT,size=len(DATA))
BASE=[("Content-Type","text/csv"),("Last-Modified",q.LAST_MODIFIED)]


class FakeSocket:
    def __init__(self,data):
        self.stream=io.BytesIO(data)

    def makefile(self,mode):
        if mode!="rb":raise AssertionError("Native parser not using binary stream")
        return self.stream


def response(body,headers,method="GET",status="200 OK",version="HTTP/1.1"):
    lines="".join(f"{k}: {v}\r\n" for k,v in headers)
    sock=FakeSocket(f"{version} {status}\r\n{lines}\r\n".encode("ascii")+body)
    r=HTTPResponse(sock,method=method)
    r.begin()
    return r


def chunked(data, split=8, finish=b"0\r\n\r\n"):
    parts=[data[i:i+split] for i in range(0,len(data),split)]
    return b"".join(f"{len(x):x}".encode()+b"\r\n"+x+b"\r\n" for x in parts)+finish


class WireTest(TestCase):
    def read(self,r):
        return g.read_after_admission(r,q.SOURCE,q.edition(PINS),PINS)

    def test_two_exact_modes_use_one_native_entity_read(self):
        native=HTTPResponse.read
        for fields,body,want in [(BASE+[("Content-Length",str(len(DATA)))],DATA,"fixed_length"),
                                  (BASE+[("Transfer-Encoding","chunked")],chunked(DATA),"chunked")]:
            r=response(body,fields)
            self.assertEqual(g.validate_headers(r,q.SOURCE,pins=PINS),want)
            amounts=[]
            with patch.object(HTTPResponse,"read",lambda obj,n:(amounts.append(n),native(obj,n))[1]):
                self.assertEqual(self.read(r),DATA)
            self.assertEqual(amounts,[len(DATA)+1])
            self.assertTrue(r.isclosed())

    def test_head_and_get_modes_use_native_parser_state_correctly(self):
        for fields,state in [(BASE+[("Content-Length",str(len(DATA)))],"fixed_length"),
                             (BASE+[("Transfer-Encoding","chunked")],"chunked")]:
            r=response(b"",fields,method="HEAD")
            with patch.object(HTTPResponse,"read",side_effect=AssertionError("HEAD body read")):
                if state=="fixed_length":
                    self.assertEqual(g.validate_headers(r,q.SOURCE,method="HEAD",pins=PINS),state)
                else:
                    with self.assertRaisesRegex(ValueError,"head_requires_declared_length"):
                        g.validate_headers(r,q.SOURCE,method="HEAD",pins=PINS)
                with self.assertRaisesRegex(ValueError,"parser_not_trusted"):self.read(r)

    def test_reject_conflicting_duplicate_missing_and_indeterminate_framing_prebody(self):
        cl=("Content-Length",str(len(DATA))); te=("Transfer-Encoding","chunked")
        for fields,why in [(BASE+[cl,te],"conflicting_framing_headers"),(BASE+[cl,cl],"duplicate_content-length"),
                           (BASE+[te,te],"duplicate_transfer-encoding"),(BASE,"transfer_encoding_mismatch"),
                           (BASE+[("Transfer-Encoding","gzip, chunked")],"transfer_encoding_mismatch"),
                           (BASE+[("Transfer-Encoding","Chunked")],"transfer_encoding_mismatch"),
                           (BASE+[("Content-Length",str(len(DATA)+1))],"content_length_mismatch")]:
            r=response(chunked(DATA),fields)
            with self.subTest(why=why), patch.object(HTTPResponse,"read",side_effect=AssertionError("read on hold")):
                with self.assertRaisesRegex(ValueError,why):self.read(r)
            self.assertTrue(r.isclosed())

    def test_metadata_mime_last_modified_partial_encoding_and_digest_section(self):
        h=[("Content-Length",str(len(DATA)))]
        for extra,why in [(BASE+[("Content-Encoding","gzip")],"content_encoding_mismatch"),
             (BASE+[("Content-Encoding","identity"),("Content-Encoding","identity")],"duplicate_content-encoding"),
             (BASE+[("Content-Range","bytes 0-1/40")],"unexpected_content-range"),
             (BASE+[("Trailer","Content-Digest")],"unexpected_trailer"),
             (BASE+[("Digest","sha-256=:fixture:")],"unexpected_digest"),
             ([("Content-Type","text/csv; charset=latin-1"),BASE[1]],"content_type_mismatch"),
             ([("Content-Type","text/csv; charset=utf-8; charset=utf-8"),BASE[1]],"content_type_mismatch"),
             ([BASE[0]],"last_modified_mismatch"),
             ([BASE[0],("Last-Modified","Thu, 05 Nov 2026 20:05:40 GMT")],"last_modified_mismatch")]:
            r=response(DATA,extra+h)
            with self.subTest(why=why), patch.object(HTTPResponse,"read",side_effect=AssertionError("read on hold")):
                with self.assertRaisesRegex(ValueError,why):self.read(r)
        for status in ("206 Partial Content","302 Found"):
            r=response(DATA,BASE+h,status=status)
            with patch.object(HTTPResponse,"read",side_effect=AssertionError("read on hold")):
                with self.assertRaisesRegex(ValueError,"status_or_location"):self.read(r)
        headers=[("Content-Type",'Text/CSV ; Charset="UTF-8"'),BASE[1],("Content-Encoding","Identity"),*h]
        self.assertEqual(self.read(response(DATA,headers)),DATA)

    def test_does_not_trust_unsuitable_transport_or_false_native_state(self):
        class Arbitrary:
            chunked=True
            def read(self,*args):raise AssertionError("untrusted transport read")
            def close(self):raise AssertionError("untrusted transport closed")
        with self.assertRaisesRegex(ValueError,"parser_not_trusted"):self.read(Arbitrary())
        r=response(chunked(DATA),BASE+[("Transfer-Encoding","chunked")])
        r.chunked=False
        with patch.object(HTTPResponse,"read",side_effect=AssertionError("read on false parser state")):
            with self.assertRaisesRegex(ValueError,"parser_chunked_state_mismatch"):self.read(r)
        r=response(DATA,BASE+[("Content-Length",str(len(DATA)))],version="HTTP/1.0")
        with self.assertRaisesRegex(ValueError,"parser_not_trusted"):self.read(r)

    def test_end_of_entity_and_end_of_chunk_framing_must_be_exact(self):
        fields=BASE+[("Transfer-Encoding","chunked")]
        r=response(DATA[:-1],BASE+[("Content-Length",str(len(DATA)))])
        with self.assertRaisesRegex(ValueError,"entity_size_mismatch"):self.read(r)
        r=response(chunked(DATA+b"x"),fields)
        with self.assertRaisesRegex(ValueError,"entity_size_mismatch"):self.read(r)
        r=response(chunked(DATA,finish=b"0\r\n"),fields)
        with self.assertRaisesRegex(ValueError,"termination_or_trailer"):self.read(r)
        r=response(chunked(DATA,finish=b"0\r\nA: x\r\n\r\n"),fields)
        with self.assertRaisesRegex(ValueError,"termination_or_trailer"):self.read(r)
        r=response(b"2;x=y\r\nab\r\n0\r\n\r\n",fields)
        # HTTPResponse turns chunk-size ValueError into IncompleteRead.
        with self.assertRaises((ValueError,IncompleteRead)):self.read(r)
        r=response(chunked(DATA).replace(DATA[:8]+b"\r\n",DATA[:8]+b"ZZ"),fields)
        with self.assertRaisesRegex(ValueError,"malformed_chunk_delimiter"):self.read(r)
        with patch.object(g,"FRAMING_OVERHEAD",8):
            r=response(chunked(DATA,split=1),fields)
            with self.assertRaises((ValueError,IncompleteRead)):self.read(r)

    def test_before_hold_forbids_read_and_after_hold_forbids_qualifier_or_hash(self):
        r=response(DATA,BASE+[("Content-Length",str(len(DATA)))])
        good=q.edition(PINS)
        bad={**good,"release":"2026-12-02"}
        with patch.object(HTTPResponse,"read",side_effect=AssertionError("read before metadata")):
            with self.assertRaises(ValueError):g.read_after_admission(r,q.SOURCE,bad,PINS)
        self.assertTrue(r.isclosed())
        with patch.object(q,"qualify",side_effect=AssertionError("no digest on metadata mismatch")) as f:
            with self.assertRaises(ValueError):g.finish(DATA,b"",b"",good,bad,PINS)
            f.assert_not_called()
        with patch.object(q,"qualify",return_value={"qualifier_called":True}) as f:
            self.assertEqual(g.finish(DATA,b"",b"",good,good,PINS),{"qualifier_called":True})
            f.assert_called_once_with(DATA,b"",b"",{"before":good,"after":good},PINS)
