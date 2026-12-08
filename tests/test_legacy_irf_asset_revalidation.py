"""Fail-closed browser-byte verification for legacy IRF without a browser."""
import ast,base64,hashlib
from pathlib import Path
from types import SimpleNamespace as S
import unittest

file=Path(__file__).parents[1]/"scripts/verify_pages_live_visual.py"
nodes=[n for n in ast.parse(file.read_text()).body if isinstance(n,ast.FunctionDef)
       and n.name in ("sha","verify_irf_asset")]
assert len(nodes)==2
space={"hashlib":hashlib,"base64":base64}
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(file),"exec"),space)
verify,sha=space["verify_irf_asset"],space["sha"]
BODY="const alpha='é';".encode()
URL="https://jeremyhennessy.github.io/FacilitySignal/web/pages.js?v=123"

class CDP:
    def __init__(self,data=BODY,b64=True): self.data=data;self.b64=b64;self.calls=0
    def send(self,method,params):
        self.calls+=1
        assert method=="Network.getResponseBody" and params=={"requestId":"one"}
        return {"body":base64.b64encode(self.data).decode() if self.b64 else self.data.decode(),"base64Encoded":self.b64}

class IrfEvidence(unittest.TestCase):
    def case(self,status=304,headers=None):
        h=headers if headers is not None else {"if-none-match":'"abc"'}
        req=S(method="GET",redirected_from=None,redirected_to=None,all_headers=lambda:h)
        resp=S(url=URL,status=status,request=req,from_service_worker=False,
               body=lambda:BODY if status==200 else self.fail("304 .body() is forbidden"))
        return dict(response=resp,url=URL,expected=sha(BODY),warm=True,
                    cold_validators={"etag":'"abc"',"last-modified":"Fri, 04 Dec 2026 22:00:00 GMT"},
                    cdp=CDP(),events=[{"requestId":"one","response":{"url":URL,"status":304}}],
                    extras=[("one",304)])
    def test_200_bytes(self):
        x=self.case(status=200);self.assertEqual(verify(**x)["sha256"],sha(BODY))
        self.assertEqual(x["cdp"].calls,0)
        x["response"].body=lambda:b"stale"
        with self.assertRaisesRegex(AssertionError,"Stale"):verify(**x)
    def test_real_304_exact_cached_bytes(self):
        for b64 in (True,False):
            x=self.case();x["cdp"]=CDP(b64=b64)
            x["events"][0]["response"]["status"]=200 if b64 else 304
            self.assertEqual(verify(**x),{"wire_status":304,"sha256":sha(BODY)})
            self.assertEqual(x["cdp"].calls,1)
    def test_modified_since_only_if_no_etag_request(self):
        x=self.case(headers={"if-modified-since":"Fri, 04 Dec 2026 22:00:00 GMT"})
        self.assertEqual(verify(**x)["wire_status"],304)
        y=self.case(headers={"if-none-match":'"wrong"',"if-modified-since":"Fri, 04 Dec 2026 22:00:00 GMT"})
        with self.assertRaisesRegex(AssertionError,"validator"):verify(**y)
    def test_unmapped_and_ambiguous_wire_rejected(self):
        for change in ({"warm":False},{"cold_validators":None},{"events":[]},{"extras":[]},
                       {"extras":[("one",304),("one",304)]},{"extras":[("one",302)]}):
            x=self.case();x.update(change)
            with self.subTest(change=change),self.assertRaises(AssertionError):verify(**x)
        x=self.case();x["events"]*=2
        with self.assertRaises(AssertionError):verify(**x)
    def test_redirect_untrusted_service_worker_and_wrong_url(self):
        for field,value in (("status",302),("url",URL+"/other"),("from_service_worker",True)):
            x=self.case();setattr(x["response"],field,value)
            with self.subTest(field=field),self.assertRaises(AssertionError):verify(**x)
        for field,value in (("redirected_from",object()),("redirected_to",object()),("method","HEAD")):
            x=self.case();setattr(x["response"].request,field,value)
            with self.subTest(field=field),self.assertRaises(AssertionError):verify(**x)
        x=self.case();x["events"][0]["response"]["fromServiceWorker"]=True
        with self.assertRaises(AssertionError):verify(**x)
    def test_changed_cache_body_rejected_even_with_good_validator(self):
        x=self.case();x["cdp"]=CDP(b"stale")
        with self.assertRaisesRegex(AssertionError,"Stale revalidated"):verify(**x)
if __name__=="__main__":unittest.main()
