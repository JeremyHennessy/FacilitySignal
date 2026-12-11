"""Unit-test the exact acceptance helper without launching the product suite."""
import ast
import base64
import hashlib
from pathlib import Path
from types import SimpleNamespace
import subprocess
import sys
import unittest

path=Path(__file__).resolve().parents[1]/"scripts/test_greenfield_product.py"
tree=ast.parse(path.read_text(encoding="utf-8"))
nodes=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="verified_revalidated_asset"]
assert len(nodes)==1
namespace={"hashlib":hashlib}
exec(compile(ast.Module(body=nodes,type_ignores=[]),str(path),"exec"),namespace)
verify=namespace["verified_revalidated_asset"]

class CacheBody:
    def __init__(self,body,encoded=False):
        self.body=body;self.encoded=encoded;self.calls=[]
    def send(self,method,params):
        self.calls.append((method,params))
        assert method=="Network.getResponseBody" and params=={"requestId":"one"}
        return {"body":base64.b64encode(self.body).decode("ascii") if self.encoded else self.body.decode("utf-8"),
                "base64Encoded":self.encoded}

class AssetRevalidationTests(unittest.TestCase):
    def fixture(self,encoded=False):
        url="http://127.0.0.1:8120/product/product.js?v=abc"
        body="const label='é';".encode("utf-8")
        response=SimpleNamespace(url=url,status=304,request=SimpleNamespace(
            redirected_from=None,redirected_to=None,headers={"if-modified-since":"Fri, 04 Dec 2026 20:23:54 GMT"}))
        cdp=CacheBody(body,encoded)
        return dict(response=response,url=url,expected=hashlib.sha256(body).hexdigest(),
                    warm=True,cold_verified=True,cdp=cdp,
                    events=[{"requestId":"one","response":{"url":url,"status":304,"fromServiceWorker":False}}],
                    extras=[("one",304)])

    def test_exact_utf8_and_base64_body(self):
        for encoded in (False,True):
            with self.subTest(encoded=encoded):
                x=self.fixture(encoded)
                proof=verify(**x)
                self.assertEqual(proof["sha256"],x["expected"])
                self.assertEqual(proof["wire_status"],304)
                self.assertEqual(len(x["cdp"].calls),1)

    def test_effective_200_with_wire_304(self):
        x=self.fixture();x["events"][0]["response"]["status"]=200
        self.assertEqual(verify(**x)["browser_status"],200)

    def test_missing_or_ambiguous_evidence_fails_closed(self):
        for change in (
            {"warm":False},{"cold_verified":False},{"cdp":None},{"events":[]},
            {"extras":[]},{"extras":[("one",200)]},{"extras":[("one",304),("one",304)]},
        ):
            with self.subTest(change=change):
                x=self.fixture();x.update(change)
                with self.assertRaises(AssertionError):verify(**x)
        x=self.fixture();x["events"]*=2
        with self.assertRaises(AssertionError):verify(**x)

    def test_other_url_redirect_and_missing_validator_fail_closed(self):
        for field,value in (("status",302),("url","http://127.0.0.1:8120/product/other.js")):
            with self.subTest(field=field):
                x=self.fixture();setattr(x["response"],field,value)
                with self.assertRaises(AssertionError):verify(**x)
        for field,value in (("redirected_to",object()),("redirected_from",object()),("headers",{})):
            with self.subTest(field=field):
                x=self.fixture();setattr(x["response"].request,field,value)
                with self.assertRaises(AssertionError):verify(**x)

    def test_wrong_cached_bytes_and_service_worker_fail_closed(self):
        x=self.fixture();x["cdp"].body=b"wrong"
        with self.assertRaises(AssertionError):verify(**x)
        x=self.fixture();x["events"][0]["response"]["fromServiceWorker"]=True
        with self.assertRaises(AssertionError):verify(**x)


class RestoredRuntimeCliTests(unittest.TestCase):
    def test_home_care_profile_is_registered_and_exclusive(self):
        script=path.with_name("qualify_portfolio_restored_runtime.py")
        cmd=[sys.executable,str(script)]
        help_result=subprocess.run([*cmd,"--help"],capture_output=True,text=True,check=True)
        self.assertIn("--home-care-combined",help_result.stdout)
        rejected=subprocess.run([*cmd,"--sealed","unused.tar","--receipt","unused.json",
            "--home-care-combined","--clia-registry-notice-chronology"],capture_output=True,text=True)
        self.assertNotEqual(rejected.returncode,0)
        self.assertIn("one exact candidate profile",rejected.stderr)
        self.assertNotIn("unrecognized arguments",rejected.stderr)

if __name__=="__main__":
    unittest.main()
