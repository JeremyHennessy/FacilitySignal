import hashlib
import io
import json
import stat
import unittest
import zipfile

from scripts import verify_snf_private_browser_aggregate as g

def zipped(b, name=g.MEMBER, *, extras=False, symlink=False):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w", zipfile.ZIP_DEFLATED) as z:
        if symlink:
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, b)
        else:
            z.writestr(name, b)
        if extras:
            z.writestr("must-not-open.csv", b"not needed")
    return f.getvalue()

def wire():
    R, J, A = 10001, 20001, 30001
    repo = {"id": g.REPOSITORY_ID, "full_name": g.REPOSITORY}
    run = {"id":R, "repository":repo, "head_repository":dict(repo), "head_sha":g.EXPECTED_MAIN,
           "workflow_id":g.WORKFLOW_ID, "head_branch":"main", "path":g.WORKFLOW,
           "event":"workflow_dispatch", "run_attempt":1, "status":"completed", "conclusion":"success",
           "actor":{"login":"JeremyHennessy"}, "triggering_actor":{"login":"JeremyHennessy"}}
    steps = [{"name":n, "status":"completed", "conclusion":"success", "number":i+4,
              "started_at":f"2026-12-11T21:{22+i:02}:00Z",
              "completed_at":f"2026-12-11T21:{22+i:02}:20Z"} for i,n in enumerate(g.STEPS)]
    jobs = {"total_count":1, "jobs":[{"id":J, "run_id":R, "run_attempt":1, "name":"private_browser",
             "head_sha":g.EXPECTED_MAIN, "status":"completed", "conclusion":"success", "steps":steps}]}
    art = {"total_count":1, "artifacts":[{"name":g.ARTIFACT, "id":A, "expired":False,
            "created_at":"2026-12-11T21:26:05Z", "workflow_run":{"id":R, "head_branch":"main",
            "head_sha":g.EXPECTED_MAIN, "repository_id":g.REPOSITORY_ID, "head_repository_id":g.REPOSITORY_ID}}]}
    rec = {"status":"PASS_PRIVATE_SCOPED_BROWSER", "commit":g.EXPECTED_MAIN, "run":str(R), "attempt":"1",
           "projection_sha256":"ce2d72f7e76a7a5d6543deeed4c440816d90d898b4b835a31691c1c851b49016",
           "trusted_delivery_receipt_sha256":"b05a98bcfe47c88d8823063ec5811f293b244d5f6967b4dd6214851812604e9b",
           "staging_receipt_sha256":"3"*64, "reports":13408, "widths":[390,1440],
           "checks":list(g.CHECKS), "azure_writes":0, "publisher_downloads":0,
           "public_serving_allowed":False, "native_accepted":False}
    return run, jobs, art, rec

def bind(artifact, data):
    artifact["artifacts"][0]["size_in_bytes"] = len(data)
    artifact["artifacts"][0]["digest"] = "sha256:" + hashlib.sha256(data).hexdigest()

def test_case(self, *, field=None, code=None, raw=None, path=g.MEMBER, extras=False,
              symlink=False, bad_main=False, altered=False):
    run, jobs, art, rec = wire()
    if field and field[0] == 3:
        _, ks, x = field
        rec[ks[0]] = x
    data = zipped(json.dumps(rec).encode() if raw is None else raw, path, extras=extras, symlink=symlink)
    bind(art, data)
    if field and field[0] != 3:
        i, ks, x = field
        obj = (run,jobs,art)[i]
        for k in ks[:-1]:
            obj = obj[k]
        obj[ks[-1]] = x
    if altered:
        data = data[:-1] + bytes([data[-1] ^ 1])
    args = run, jobs, art, data, ("1"*40 if bad_main else g.EXPECTED_MAIN)
    if code:
        with self.assertRaisesRegex(g.Refused, "^" + code + "$"):
            g.verify(*args)
    else:
        v = g.verify(*args)
        self.assertEqual(v["status"], "VERIFIED_PRIVATE_QUALIFICATION_ONLY")
        self.assertIs(v["public_serving_allowed"], False)
        self.assertIs(v["native_accepted"], False)

class Acceptance(unittest.TestCase):
    def test_legitimate_aggregate_and_exact_boundary(self):
        test_case(self)
        test_case(self, bad_main=True, code="MAIN_MOVED")

    def test_wrong_run_identity(self):
        for k,x in [
            ("workflow_id", 12), ("head_sha", "5"*40), ("head_branch","draft"),
            ("event","push"), ("path",".github/workflows/another.yml"), ("id", True),
        ]:
            with self.subTest(k=k):
                test_case(self, field=(0,[k],x),code="WRONG_RUN_IDENTITY")
        for k in ["actor","triggering_actor","repository","head_repository"]:
            with self.subTest(k=k):
                test_case(self, field=(0,[k],{}),code="WRONG_RUN_IDENTITY")

    def test_invalid_attempt_result_and_steps(self):
        for k,x in [("status","in_progress"),("run_attempt",2),("conclusion","failure")]:
            test_case(self,field=(0,[k],x),code="RUN_NOT_ACCEPTABLE")
        test_case(self,field=(1,["jobs",0,"run_id"],456),code="WRONG_JOB")
        test_case(self,field=(1,["jobs",0,"head_sha"],"123"),code="WRONG_JOB")
        test_case(self,field=(1,["jobs",0,"run_attempt"],2),code="WRONG_JOB")
        test_case(self,field=(1,["jobs",0,"name"],"prepare"),code="WRONG_JOB")
        test_case(self,field=(1,["total_count"],2),code="JOB_SET")
        test_case(self,field=(1,["jobs",0,"steps",3,"conclusion"],"skipped"),code="REQUIRED_STEP_NOT_PASSED")
        test_case(self,field=(1,["jobs",0,"steps",3,"name"],g.STEPS[2]),code="REQUIRED_STEP_NOT_PASSED")
        test_case(self,field=(1,["jobs",0,"steps",3,"number"],12),code="STEP_ORDER")
        test_case(self,field=(1,["jobs",0,"steps",3,"completed_at"],"2026-12-11T21:26:02Z"),code="STEP_TIME_ORDER")

    def test_artifact_provenance_and_reject_raw_zip_members(self):
        for k,x in [("expired",True),("name","public"),("id",False)]:
            test_case(self,field=(2,["artifacts",0,k],x),code="WRONG_ARTIFACT_PROVENANCE")
        test_case(self,field=(2,["artifacts",0,"workflow_run","id"],666),code="WRONG_ARTIFACT_PROVENANCE")
        test_case(self,field=(2,["artifacts",0,"workflow_run","head_repository_id"],667),code="WRONG_ARTIFACT_PROVENANCE")
        test_case(self,field=(2,["artifacts",0,"workflow_run","head_sha"],"e"*40),code="WRONG_ARTIFACT_PROVENANCE")
        test_case(self,field=(2,["artifacts",0,"created_at"],"2026-12-11T21:24:30Z"),code="ARTIFACT_BEFORE_CLEANUP_OR_WRONG_UPLOAD")
        test_case(self,field=(2,["total_count"],2),code="ARTIFACT_SET")
        test_case(self,field=(2,["artifacts",0,"size_in_bytes"],2),code="ARTIFACT_SIZE")
        test_case(self,altered=True,code="ARTIFACT_DIGEST")
        test_case(self,extras=True,code="ZIP_CONTENTS")
        test_case(self,path="../"+g.MEMBER,code="ZIP_CONTENTS")
        test_case(self,symlink=True,code="UNSAFE_ZIP_ENTRY")
        test_case(self,raw=b" "*4097,code="UNSAFE_ZIP_ENTRY")

    def test_payload_cross_run_and_boundary(self):
        for k,x,code in [
            ("native_accepted",True,"RECEIPT_BOUNDARY"),("public_serving_allowed",0,"RECEIPT_BOUNDARY"),
            ("azure_writes",False,"RECEIPT_BOUNDARY"),("publisher_downloads",1,"RECEIPT_BOUNDARY"),
            ("run",10001,"RECEIPT_WRONG_RUN"),("attempt","2","RECEIPT_WRONG_RUN"),
            ("commit","d"*40,"RECEIPT_WRONG_RUN"),("staging_receipt_sha256","redacted","RECEIPT_SOURCE_PIN"),
            ("projection_sha256","1"*64,"RECEIPT_SOURCE_PIN"),("widths",[390.0,1440],"RECEIPT_CHECK_MATRIX"),
            ("checks",list(reversed(g.CHECKS)),"RECEIPT_CHECK_MATRIX"),("reports",13409,"RECEIPT_CHECK_MATRIX"),
            ("unexpected","sensitive-shaped text must not echo","RECEIPT_SCHEMA"),
        ]:
            with self.subTest(k=k):
                test_case(self,field=(3,[k],x),code=code)
        test_case(self,raw=b'{"status":"PASS","status":"FAIL"}',code="DUPLICATE_KEY")
        test_case(self,raw=b'{"secret":NaN}',code="BAD_JSON")
        test_case(self,raw=b'\xff',code="BAD_JSON")

if __name__ == "__main__":
    unittest.main()
