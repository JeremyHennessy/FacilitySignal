"""Private workspace qualification: synthetic fixtures only in HTTP tests."""
import os
import threading
import unittest
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from urllib.parse import urlencode
from scripts import private_dossier_workspace as m

class PrivateWorkspaceTests(unittest.TestCase):
    def setUp(self):
        a=("hospital","NY","000001");b=("hospital","NJ","000001");c=("nursing","NY","000001")
        providers={k:{"dataset":k[0],"state":k[1],"ccn":k[2],"name":n,"city":"Test City","directory_release":"2026-11-12"}
                   for k,n in [(a,"<script>unsafe()</script>"),(b,"Other exact state"),(c,"Other category")]}
        values={a:{"emergency_services":"reported_yes"}}
        fields={("hospital","emergency_services"):{"raw_header":"Emergency Services","meaning":"reported only","domain":{"Yes":"reported_yes"},"release":"2026-11-12","source_sha256":"a"*64}}
        observations={a:[{"edition":"epa-frs","section":"environmental_registry","source_native_key":["R1"],
                          "source_sha256":"a"*64,"relationship":"unconfirmed_candidate",
                          "source_fields":{"reported_state":"NY","reported_program_acronym_counts":[{"program_acronym":"P","reported_rows":0}],
                                           "related_annual_emissions":{"observations":[{"annual_emission":"1","unit":"LB","missing":None,"blank":""}]}},
                          "scope":"Candidate only, not current compliance."}]}
        geo={a:{"candidate_county_fips":None,"scope":"Range candidate only"}}
        self.data=(providers,values,fields,observations,geo);self.a=a;self.b=b
        self.report={"status":"PASS","dossiers_checked":3,"institutional_field_observations":1,"candidate_observations":1,
                     "candidate_source_editions":1,"with_institutional":1,"with_candidate_evidence":1,"with_geography_outcome":1,
                     "candidate_observations_by_edition":{"epa-frs":1}}
        self.token="t"*43;self.prefix="/"+self.token+"/"

    def test_profile_and_all_scalar_parity(self):
        expected=m.dossier.build_profile(self.a,*self.data)
        page=m.profile_page(self.prefix,self.data,self.a)
        parser=m.ScalarReader();parser.feed(page)
        self.assertEqual(parser.values,m.expected_scalars(expected))
        self.assertNotIn("<script>unsafe()",page)
        self.assertIn("&lt;script&gt;unsafe()",page)
        self.assertNotIn("Other exact state",page)
        self.assertNotIn("Other category",page)
        self.assertIn("Blank source value",page)
        self.assertIn("Not reported (null)",page)
        self.assertIn("unconfirmed_candidate",page)
        self.assertIn("not_established_by_this_dossier",page)
        self.assertNotIn('href="https:',page)
        report=m.verify_rendering(self.data,self.report)
        self.assertEqual(report["directory_source_records"],3)
        self.assertEqual(report["private_html_artifacts"],0)
        self.assertFalse(report["actual_local_operator_session_verified"])

    def test_search_preserves_source_and_state(self):
        states={"NY","NJ"}
        p=m.search_params({"dataset":"hospital","q":"000001","state":"NJ"},states)
        self.assertEqual(m.query_records(self.data,p),[self.b])
        p=m.search_params({"evidence":"epa-frs"},states)
        self.assertEqual(m.query_records(self.data,p),[self.a])
        page=m.search_page(self.prefix,self.data,{"dataset":"hospital","state":"NJ","q":"000001"},states)
        self.assertIn("1 matching source records",page)
        self.assertNotIn("Other category",page)
        self.assertIn("return=",page)
        for query in ["state=NY&state=NJ","page=0","q=x&unknown=1"]:
            with self.assertRaises(ValueError):
                m.search_params(m.parse_params(query,("state","q","page")),states)

    def test_loopback_security_and_exact_routes(self):
        css=m.style_bytes()
        with m.PrivateServer(("127.0.0.1",0),m.make_handler(self.data,self.report,self.token,css)) as server:
            worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
            origin="http://127.0.0.1:"+str(server.server_port)
            try:
                with urlopen(origin+self.prefix,timeout=5) as resp:
                    self.assertEqual(resp.status,200)
                    self.assertEqual(resp.headers["Cache-Control"],"no-store, max-age=0")
                    self.assertIn("frame-ancestors 'none'",resp.headers["Content-Security-Policy"])
                    self.assertIsNone(resp.headers.get("Access-Control-Allow-Origin"))
                    self.assertIn(b"3 matching source records",resp.read())
                with urlopen(origin+self.prefix+"style.css",timeout=5) as resp:self.assertEqual(resp.read(),css)
                q=urlencode({"dataset":"hospital","state":"NJ","ccn":"000001"})
                with urlopen(origin+self.prefix+"facility?"+q,timeout=5) as resp:
                    text=resp.read().decode();self.assertIn("Other exact state",text);self.assertNotIn("unsafe()",text)
                with urlopen(origin+self.prefix+"coverage",timeout=5) as resp:self.assertIn(b"Verified private research coverage",resp.read())
                for target,headers,method,code in [
                    ("/",{},"GET",404),(self.prefix+"../anything",{},"GET",404),
                    (self.prefix,{"Host":"example.com"},"GET",403),
                    (self.prefix,{"Sec-Fetch-Site":"cross-site"},"GET",403),
                    (self.prefix,{"Origin":"https://example.com"},"GET",403),
                    (self.prefix,{},"POST",405),
                    (self.prefix+"facility?dataset=hospital&state=NY&ccn=000002",{},"GET",400),
                    (self.prefix+"?dataset=hospital&dataset=nursing",{},"GET",400),
                ]:
                    with self.assertRaises(HTTPError) as err:urlopen(Request(origin+target,headers=headers,method=method),timeout=5)
                    self.assertEqual(err.exception.code,code)
                    self.assertNotIn(b"Other exact state",err.exception.read())
            finally:
                server.shutdown();worker.join(timeout=5)
