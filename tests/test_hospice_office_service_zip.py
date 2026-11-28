from copy import deepcopy
import json
import unittest
from urllib.parse import parse_qs, urlsplit

from scripts import qualify_hospice_office_service_zip as q


def valid():
    return {"count":96,"query":{"limit":96,"offset":"0","conditions":list(deepcopy(q.CONDITIONS))},
            "results":[{"cms_certification_number_ccn":"001500","state":"AZ","zip_code":f"{1001+i:05d}"} for i in range(96)],
            "schema":{"fields":list(q.FIELDS)}}


def meta():
    return {key:q.get_pin() for key in ("before","after")}


def encode(value):
    return json.dumps(value,separators=(",",":")).encode()


class Reader:
    def __init__(self,data):
        self.data=data
        self.calls=[]
    def read(self,amount):
        self.calls.append(amount)
        if len(self.calls)>1:raise AssertionError("Unexpected retry/read")
        return self.data[:amount]


class HospiceZipTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.directory=(q.ROOT/"web/public-directory/hospice.json").read_bytes()

    def project(self,payload=None,metadata=None):
        return q.qualify(encode(valid() if payload is None else payload),self.directory,meta() if metadata is None else metadata)

    def test_exact_96_literal_grade_no_rows_or_zip_values_in_receipt(self):
        x=self.project()
        self.assertEqual(x["unique_literal_service_zip_count"],96)
        self.assertEqual(x["retained_zip_values"],0)
        self.assertEqual(x["retained_provider_rows"],0)
        self.assertEqual(x["publication_clearance"],"pending")
        self.assertNotIn("01001",json.dumps(x))
        self.assertIn("main-office state, not the service ZIP state",x["scope"])

    def test_declared_filter_and_bound_from_actual_probe(self):
        p=q.plan()
        r=p["separate_one_shot_requirements"]
        self.assertEqual(r["max_accepted_body_bytes"],32*1024-1)
        self.assertEqual(r["max_provider_requests"],1)
        keys=parse_qs(urlsplit(r["request_url"]).query)
        self.assertEqual(keys["conditions[0][value]"],["001500"])
        self.assertEqual(keys["conditions[1][value]"],["AZ"])
        self.assertEqual((keys["limit"],keys["offset"]),(["96"],["0"]))
        self.assertEqual((p["past_probe"]["bytes"],p["past_probe"]["filtered_count"]),(926,96))
        q.verify_directory(self.directory)

    def test_actual_public_directory_pins_and_preflight_drift_do_not_read_rows(self):
        with self.assertRaisesRegex(ValueError,"directory drift"):
            q.qualify(encode(valid()),self.directory+b" ",meta())
        for phase in ("before","after"):
            for k,v in (("release","2026-12-02"),("access_level","restricted"),("modified","2026-11-06"),
                        ("publisher_row_count",278273),("columns",["state","zip_code"])):
                choice=meta();choice[phase][k]=v
                with self.subTest(phase=phase,k=k),self.assertRaisesRegex(ValueError,"edition"):
                    q.qualify(None,None,choice)

    def test_wrong_filter_pagination_and_echo_rejected(self):
        for pair in (("limit",97),("offset",1),("conditions",[])):
            x=valid();x["query"][pair[0]]=pair[1]
            with self.subTest(pair=pair),self.assertRaisesRegex(ValueError,"Query echo"):
                self.project(x)
        x=valid();x["query"]["conditions"][1]["value"]="NV"
        with self.assertRaisesRegex(ValueError,"other scope"):
            self.project(x)

    def test_closed_response_requires_exact_96(self):
        for v in (95,97,"96",True):
            x=valid();x["count"]=v
            with self.subTest(v=v),self.assertRaisesRegex(ValueError,"exact filtered"):
                self.project(x)
        for n in (0,2,95,97):
            x=valid()
            x["results"]=x["results"][:n] if n<=96 else x["results"]+[x["results"][0]]
            with self.subTest(n=n),self.assertRaisesRegex(ValueError,"exact filtered"):
                self.project(x)
        x=valid();x["next"]="page 2"
        with self.assertRaisesRegex(ValueError,"envelope"):
            self.project(x)

    def test_no_zip_or_id_normalization_no_duplicate_zip(self):
        for k,v in (("cms_certification_number_ccn","01500"),("cms_certification_number_ccn","001501"),
                    ("state","az"),("state","CA"),("zip_code",1001),("zip_code","1001"),("zip_code","01001 "),
                    ("zip_code","01001-0001"),("zip_code","００００１")):
            x=valid();x["results"][0][k]=v
            with self.subTest(k=k,v=v),self.assertRaises(ValueError):
                self.project(x)
        x=valid();x["results"][1]["zip_code"]=x["results"][0]["zip_code"]
        with self.assertRaisesRegex(ValueError,"duplicate"):
            self.project(x)
        x=valid();x["results"][0]["patient_count"]=1
        with self.assertRaisesRegex(ValueError,"exact three"):
            self.project(x)

    def test_duplicate_json_keys_encoding_and_stopped_stream(self):
        with self.assertRaisesRegex(ValueError,"Duplicate JSON"):
            q.qualify(encode(valid()).replace(b'"count":96',b'"count":96,"count":96',1),self.directory,meta())
        q.admit_response(200,q.REQUEST_URL,"identity","12")
        for args in ((301,q.REQUEST_URL,None,None),(403,q.REQUEST_URL,None,None),(200,q.REQUEST_URL+"&more=1",None,None),
                     (200,q.REQUEST_URL,"gzip","1"),(200,q.REQUEST_URL,None,"32768")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                q.admit_response(*args)
        accepted=Reader(b"123")
        self.assertEqual(q.read_one_body(accepted,"3"),b"123")
        self.assertEqual(accepted.calls,[32768])
        for raw,declared in ((b"123","4"),(b"",None),(b"x"*32768,None)):
            reader=Reader(raw)
            with self.assertRaisesRegex(ValueError,"Truncated, oversized"):
                q.read_one_body(reader,declared)
            self.assertEqual(reader.calls,[32768])
