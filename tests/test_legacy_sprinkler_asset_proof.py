"""Gate contract: the sprinkler path retains exact warm Chromium bytes."""
import ast
import base64
import hashlib
from pathlib import Path
from types import SimpleNamespace
import unittest

path=Path(__file__).resolve().parents[1]/"scripts/verify_pages_live_visual.py"
tree=ast.parse(path.read_text())
defs={n.name:n for n in tree.body if isinstance(n,ast.FunctionDef)}
scope={"base64":base64,"sha":lambda buf:hashlib.sha256(buf).hexdigest()}
exec(compile(ast.Module(body=[defs["verify_irf_asset"]],type_ignores=[]),str(path),"exec"),scope)
verify=scope["verify_irf_asset"]
assert any(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=="verify_irf_asset" for n in ast.walk(defs["sprinkler_policy_entry"]))
assert not any(isinstance(n,ast.Call) and isinstance(n.func,ast.Attribute) and n.func.attr=="body" and isinstance(n.func.value,ast.Subscript) for n in ast.walk(defs["sprinkler_policy_entry"]))

class SprinklerAssetProof(unittest.TestCase):
    def make(self):
        url="https://example.invalid/web/public-intelligence.json"
        bytes_='{"name":"é"}'.encode()
        req=SimpleNamespace(method="GET",redirected_from=None,redirected_to=None,
                            all_headers=lambda:{"if-none-match":'"pinned"'})
        def unavailable():raise AssertionError("body() must not be used for a 304")
        response=SimpleNamespace(url=url,status=304,chunks=bytes_,body=unavailable,
                                 request=req,from_service_worker=False)
        calls=[]
        def send(method,params):
            calls.append((method,params));return {"body":base64.b64encode(bytes_).decode(),"base64Encoded":True}
        proof=dict(response=response,url=url,expected=hashlib.sha256(bytes_).hexdigest(),warm=True,
                   cold_validators={"etag":'"pinned"'},cdp=SimpleNamespace(send=send),
                   events=[{"requestId":"cand","response":{"url":url,"status":200}}],
                   extras=[("cand",304)])
        return proof,calls
    def test_warm_304_uses_loaded_cache_bytes(self):
        q,calls=self.make();out=verify(**q)
        self.assertEqual(out,{"wire_status":304,"sha256":q["expected"]})
        self.assertEqual(calls,[("Network.getResponseBody",{"requestId":"cand"})])
    def test_cold_200_uses_actual_normal_body(self):
        q,calls=self.make();q.update(warm=False,cold_validators=None)
        q["response"].status=200;q["response"].body=lambda:q["response"].chunks
        self.assertEqual(verify(**q),{"browser_status":200,"sha256":q["expected"]})
        self.assertEqual(calls,[])
    def test_uncertain_cache_or_wrong_bytes_are_denied(self):
        for field,value in [("warm",False),("extras",[]),("extras",[("cand",302)]),
                            ("cold_validators",{"etag":'"different"'}),("expected","wrong"),
                            ("events",[]),("extras",[("cand",304),("cand",304)])]:
            with self.subTest(field=field,value=value):
                q,_=self.make();q[field]=value
                with self.assertRaises(AssertionError):verify(**q)
    def test_redirects_and_service_workers_never_pass(self):
        for kind in ["status","redirect","serviceworker","cdp-worker"]:
            with self.subTest(kind=kind):
                q,_=self.make()
                if kind=="status":q["response"].status=302
                if kind=="redirect":q["response"].request.redirected_to=object()
                if kind=="serviceworker":q["response"].from_service_worker=True
                if kind=="cdp-worker":q["events"][0]["response"]["fromServiceWorker"]=True
                with self.assertRaises(AssertionError):verify(**q)

class DialysisAssetProof(unittest.TestCase):
    """Same strict byte proof for the evidenced dialysis gate failure."""
    def test_dialysis_route_uses_strict_proof_for_all_pinned_assets(self):
        route=defs["dialysis_combined_entry"]
        calls=[n for n in ast.walk(route) if isinstance(n,ast.Call)]
        proof=[n for n in calls if isinstance(n.func,ast.Name) and n.func.id=="verify_irf_asset"]
        self.assertEqual(len(proof),1)
        self.assertEqual({k.arg for k in proof[0].keywords},
                         {"warm","cold_validators","cdp","events","extras"})
        self.assertFalse(any(isinstance(n.func,ast.Attribute) and n.func.attr=="body"
                             and isinstance(n.func.value,ast.Subscript) for n in calls))
        source=ast.unparse(route)
        for required in ("web/dialysis-service-evidence.json",
                         "web/public-directory/dialysis.json",
                         "VERSIONS","DIALYSIS_ASSET_OBSERVATION",
                         "validated_304_assets"):
            self.assertIn(required,source)
        self.assertTrue(any(isinstance(n,ast.Assert) and ast.unparse(n.test)=="len(seen) == 1"
                            for n in ast.walk(route)))

if __name__=="__main__":unittest.main()
