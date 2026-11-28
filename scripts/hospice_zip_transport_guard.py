"""Offline defensive transport policy, no networking or publish path.

Use only with an untouched CPython stdlib HTTPResponse from a separately
authorized exact-origin request. Limits cover bytes passed to the parser and
decoded entity; they do not cap socket/TLS buffering or wall-clock time.
"""
from email.utils import format_datetime, parsedate_to_datetime
from http.client import HTTPException, HTTPResponse
import re

from scripts import qualify_national_hospice_service_zips as source

FRAMING_OVERHEAD = 256 * 1024
NOVEMBER_DATE = source.LAST_MODIFIED
BLOCKED_FIELDS = ("content-range", "trailer", "digest", "content-digest")
MEDIA = re.compile(r'text/csv(?:[ \t]*;[ \t]*charset[ \t]*=[ \t]*(?:utf-8|"utf-8"))?',re.I|re.ASCII)
SIZE_LINE = re.compile(rb"[0-9a-fA-F]{1,16}\r\n")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def single(headers, name):
    values=headers.get_all(name, [])
    require(len(values)<=1, "duplicate_"+name)
    if not values:
        return None
    value=values[0]
    require(type(value) is str and "\r" not in value and "\n" not in value and "\0" not in value, "malformed_"+name)
    return value.strip(" \t")


def validate_headers(response, final_url, *, method="GET", pins=source.EXACT):
    """No entity-body reads. Only fixed, closed diagnostic reason labels."""
    require(type(response) is HTTPResponse and response.version==11 and response._method==method
            and method in ("HEAD","GET") and response.fp is not None,"parser_not_trusted")
    require(response.status==200 and final_url==source.SOURCE,"status_or_location_mismatch")
    require(0<pins.size<source.MAX_BODY,"invalid_entity_cap")
    headers=response.headers
    values={key:single(headers,key) for key in ("content-type","last-modified","content-length",
             "transfer-encoding","content-encoding",*BLOCKED_FIELDS)}
    for key in BLOCKED_FIELDS:
        require(values[key] is None,"unexpected_"+key)
    require(values["content-encoding"] is None or values["content-encoding"].lower()=="identity","content_encoding_mismatch")
    require(values["content-type"] is not None and MEDIA.fullmatch(values["content-type"]) is not None,"content_type_mismatch")
    date=values["last-modified"]
    try:
        valid_date=date is not None and format_datetime(parsedate_to_datetime(date),usegmt=True)==NOVEMBER_DATE and date==NOVEMBER_DATE
    except (TypeError,ValueError,OverflowError):
        valid_date=False
    require(valid_date,"last_modified_mismatch")
    declared,transfer=values["content-length"],values["transfer-encoding"]
    require(not(declared is not None and transfer is not None),"conflicting_framing_headers")
    if declared is not None:
        require(declared==str(pins.size),"content_length_mismatch")
        require(response.chunked is False and response.length==(0 if method=="HEAD" else pins.size),"parser_content_length_mismatch")
        return "fixed_length"
    require(method=="GET","head_requires_declared_length")
    # HTTPResponse.begin uses a case-insensitive exact comparison; reject any
    # OWS/multiple/coded variants that the native parser did not actually admit.
    require(transfer=="chunked","transfer_encoding_mismatch")
    require(response.chunked is True and response.chunk_left is None
            and response.length is None,"parser_chunked_state_mismatch")
    return "chunked"


class _FrameBound:
    """Validate/account native parser I/O post-headers, without parsing CSV."""

    def __init__(self, fp, expected):
        self.fp=fp
        self.expected=expected
        self.parser_cap=expected+1+FRAMING_OVERHEAD
        self.parser_bytes=0
        self.entity_bytes=0
        self.chunk_left=0
        self.phase="chunk-size"

    def _bounded(self, amount):
        require(type(amount) is int and 0<amount<=self.parser_cap-self.parser_bytes,"chunk_framing_budget_exceeded")

    def _receive(self, data, reserved):
        require(type(data) is bytes and len(data)<=reserved,"unsafe_parser_buffer")
        self.parser_bytes+=len(data)
        return data

    def readline(self, limit):
        require(self.phase in ("chunk-size","final-crlf"),"unexpected_chunk_parser_line")
        # 16 hex digits + CRLF + a failure sentinel. Chunk extensions and
        # populated trailers are outside this source-specific policy.
        need=19 if self.phase=="chunk-size" else 3
        amount=min(need,limit,self.parser_cap-self.parser_bytes)
        self._bounded(amount)
        raw=self._receive(self.fp.readline(amount),amount)
        if self.phase=="final-crlf":
            require(raw==b"\r\n","chunk_termination_or_trailer_refused")
            self.phase="complete"
        else:
            require(SIZE_LINE.fullmatch(raw) is not None,"malformed_chunk_size")
            size=int(raw[:-2],16)
            require(size<=self.expected+1-self.entity_bytes,"chunk_entity_bound_exceeded")
            self.chunk_left=size
            self.phase="payload" if size else "final-crlf"
        return raw

    def read(self, amount):
        self._bounded(amount)
        if self.phase=="chunk-crlf":
            require(amount==2,"unexpected_chunk_delimiter_read")
            raw=self._receive(self.fp.read(2),2)
            require(raw==b"\r\n","malformed_chunk_delimiter")
            self.phase="chunk-size"
            return raw
        require(self.phase=="payload" and amount<=self.chunk_left,"unexpected_chunk_entity_read")
        raw=self._receive(self.fp.read(amount),amount)
        require(len(raw)==amount,"truncated_chunk_entity")
        self.entity_bytes+=amount
        self.chunk_left-=amount
        if not self.chunk_left:
            self.phase="chunk-crlf"
        return raw

    def flush(self):
        # HTTPResponse.close invokes flush; this read-only facade has no output.
        pass

    def close(self):
        self.fp.close()


def read_after_admission(response, final_url, before, pins=source.EXACT):
    """Exactly one native entity read, closed on hold; no checksum or output."""
    try:
        source.admit({"before":before,"after":before},pins)
        mode=validate_headers(response,final_url,pins=pins)
        framed=None
        if mode=="chunked":
            framed=_FrameBound(response.fp,pins.size)
            response.fp=framed
        try:
            raw=response.read(pins.size+1)
        except (HTTPException,OSError):
            # Native IncompleteRead may retain raw partial bytes. Do not relay it.
            raise ValueError("native_response_incomplete") from None
        require(type(raw) is bytes and len(raw)==pins.size,"entity_size_mismatch")
        if mode=="chunked":
            require(framed.phase=="complete" and framed.entity_bytes==pins.size and response.isclosed(),"chunk_termination_missing")
        else:
            require(response.length==0 and response.isclosed(),"fixed_length_incomplete")
        return raw
    finally:
        if type(response) is HTTPResponse:
            response.close()


def finish(raw, directory, sample_proof, before, after, pins=source.EXACT):
    """Only verified matching after-metadata admits the existing qualifier."""
    source.admit({"before":before,"after":after},pins)
    return source.qualify(raw,directory,sample_proof,{"before":before,"after":after},pins)
