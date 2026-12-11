import json
import tempfile
import unittest
from pathlib import Path

from scripts import regulatory_pages_deployment as d


class PreparedDeploymentTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/"runtime"
        self.root.mkdir()
        self.manifest=Path(self.temp.name)/"manifest.json"
        (self.root/"index.html").write_text("approved")
        record=d.bundle.record(self.root/"index.html","index.html")
        self.manifest.write_bytes(d.bundle.blob.a.encode({
            "format_version":1,"status":"STAGED_BLOB_REGULATORY_CANDIDATE",
            "release":"a"*64,"receipt_sha256":"b"*64,"source_observations":2,
            "runtime_files":1,"regulatory_files":0,"runtime_bytes":record["bytes"],
            "files":[{**record,"origin":"approved-checkout"}],"public_promotion":False,"azure_writes":0
        }))

    def test_marker_exact_scope_and_lineage(self):
        marker,h=d.prepare(self.root,self.manifest,"c"*40,"123","1")
        self.assertEqual(d.verify_prepared(self.root,self.manifest,h),marker)
        self.assertEqual(marker["runtime_manifest_sha256"],d.sha(self.manifest))
        self.assertNotIn("payload_prefix",marker)
        self.assertNotIn("azure",json.dumps(marker).lower())
        with self.assertRaises((FileExistsError,ValueError)):
            d.prepare(self.root,self.manifest,"c"*40,"123","1")
        (self.root/"private.sqlite3").write_bytes(b"private")
        with self.assertRaises(ValueError):
            d.verify_prepared(self.root,self.manifest,h)

    def test_reject_modified_bytes(self):
        _,h=d.prepare(self.root,self.manifest,"c"*40,"123","1")
        (self.root/"index.html").write_text("changed")
        with self.assertRaises(ValueError):
            d.verify_prepared(self.root,self.manifest,h)
        with self.assertRaises(ValueError):
            d.verify_prepared(self.root,self.manifest,"d"*64)

    def test_reject_wrong_lineage(self):
        with self.assertRaises(ValueError):
            d.prepare(self.root,self.manifest,"bad","123","1")
        self.assertFalse((self.root/d.MARKER).exists())


class LiveManifestScopeTests(unittest.TestCase):
    @staticmethod
    def fixture(specs):
        return {
            "source_observations":sum(spec[1] for spec in specs.values()),
            "regulatory_files":sum(spec[4]+1 for spec in specs.values()),
            "files":[{"path":"web/"+name+"/manifest.json","sha256":spec[0],
                      "bytes":123,"origin":"verified-regulatory-blob"}
                     for name,spec in specs.items()]
                + [{"path":"web/public-directory/manifest.json","sha256":"a"*64,
                    "bytes":12,"origin":"approved-checkout"}]
        }

    def test_all_admitted_release_manifest_sets(self):
        b=d.bundle.blob
        for specs in (b.PACKS,b.five_specs(),b.all_specs(),b.seven_specs(),
                      b.eight_specs(),b.nine_specs(),b.ten_specs(),b.eleven_specs(),
                      b.twelve_specs(),b.thirteen_specs(),b.fourteen_specs(),
                      b.fifteen_specs(),b.seventeen_specs(),b.eighteen_specs(),
                      b.nineteen_specs(),b.twentytwo_specs(),b.twentythree_specs()):
            with self.subTest(packs=len(specs)):
                self.assertEqual(len(d.live_manifest_pins(self.fixture(specs))),len(specs))

    def test_exact_current_scope_and_totals(self):
        specs=d.bundle.blob.twentytwo_specs()
        m=self.fixture(specs)
        self.assertEqual(len(d.live_manifest_pins(m)),22)
        self.assertEqual(m["source_observations"],4125625)
        self.assertEqual(m["regulatory_files"],3554)
        self.assertEqual({r["path"] for r in d.live_manifest_pins(m)},
                         {"web/"+name+"/manifest.json" for name in specs})

    def test_exact_clia_scope_and_totals(self):
        specs=d.bundle.blob.twentythree_specs()
        m=self.fixture(specs)
        self.assertEqual(len(d.live_manifest_pins(m)),23)
        self.assertEqual(m["source_observations"],4313268)
        self.assertEqual(m["regulatory_files"],3611)
        m["files"].remove(next(x for x in m["files"] if x["path"]=="web/cms-qcor-clia/manifest.json"))
        with self.assertRaises(ValueError):
            d.live_manifest_pins(m)

    def test_reject_wrong_or_incomplete_live_scope(self):
        specs=d.bundle.blob.twentytwo_specs()
        mutations=(
            lambda m:m["files"].pop(0),
            lambda m:m["files"][0].update(sha256="0"*64),
            lambda m:m["files"][0].update(path="web/unapproved/manifest.json"),
            lambda m:m["files"].append(dict(m["files"][0])),
            lambda m:m["files"][0].update(origin="approved-checkout"),
            lambda m:m["files"][0].update(bytes=0),
            lambda m:m.update(source_observations=1),
            lambda m:m.update(regulatory_files=3553),
        )
        for i,mutate in enumerate(mutations):
            with self.subTest(mutation=i):
                m=self.fixture(specs)
                mutate(m)
                with self.assertRaises(ValueError):
                    d.live_manifest_pins(m)



class DeployWorkflowBudgetTests(unittest.TestCase):
    def test_pages_sync_deadline_precedes_runner_cutoff(self):
        workflow=(Path(__file__).resolve().parents[1]/".github/workflows/regulatory-pages-deployment.yml").read_text()
        deploy=workflow.split("\n  deploy:\n",1)[1].split("\n  live:\n",1)[0]
        job_timeout=next(line.split(": ",1)[1] for line in deploy.splitlines()
                         if line.startswith("    timeout-minutes: "))
        action_step=deploy.split("        uses: actions/deploy-pages@v4\n",1)[1]
        self.assertTrue(action_step.startswith("        with:\n          timeout: "))
        action_timeout=int(action_step.splitlines()[1].split(": ",1)[1])
        self.assertEqual(action_timeout,1_200_000)
        self.assertEqual(int(job_timeout),22)
        self.assertGreaterEqual(int(job_timeout)*60_000-action_timeout,120_000)


class LiveWorkflowDependencyTests(unittest.TestCase):
    def test_live_verifier_dependencies_installed_before_import(self):
        # Each Actions job has a fresh runner. The provenance module imports
        # azure_verified_extension -> openpyxl before browser qualification.
        workflow=(Path(__file__).resolve().parents[1]/".github/workflows/regulatory-pages-deployment.yml").read_text()
        live=workflow.split("\n  live:\n",1)[1]
        install="      - run: python -m pip install openpyxl==3.1.5 playwright==1.51.0"
        verifier="      - name: Verify actual ordinary URL provenance and every regulatory manifest"
        self.assertEqual(live.count(install),1)
        self.assertLess(live.index(install),live.index(verifier))



if __name__=="__main__":
    unittest.main()
