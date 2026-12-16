"""Additional edition must never replace or bypass the admitted parent."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from scripts import institutional_refresh_admission as gate


class TestRefreshAdmission(TestCase):
    def test_decision(self):
        p = gate.policy()
        self.assertEqual(p["summary"]["parent"],gate.original.DIGEST)
        self.assertNotEqual(p["linked_sha256"],gate.original.DIGEST)
        with self.assertRaises(ValueError):
            gate.validate(b"{}")
        with self.assertRaises(ValueError):
            gate.Reader.create(None,None)

    def test_release_inventory(self):
        parent = gate.original
        valid = dict(files=[dict(parent.FILE),dict(gate.FILE)],
                     water_evidence=parent.lineage(parent.policy()),institutional_refresh=gate.DECISION)
        with patch.object(parent.prior,"check_manifest",return_value=True):
            self.assertTrue(gate.check_manifest(valid,required=True))
            for change in (
                lambda m:m["files"].pop(0),
                lambda m:m["files"].pop(),
                lambda m:m["files"].append(dict(gate.FILE)),
                lambda m:m["files"].append(dict(gate.FILE,origin="other",path="web/"+gate.refresh.SOURCE)),
                lambda m:m.pop("institutional_refresh"),
                lambda m:m.update(institutional_refresh="0"*64),
                lambda m:m["files"][-1].update(bytes=1),
                lambda m:m["files"][0].update(sha256=gate.DIGEST),
                lambda m:m["files"][-1].update(path=parent.PATH),
            ):
                candidate=deepcopy(valid)
                change(candidate)
                with self.assertRaises(ValueError):
                    gate.check_manifest(candidate,required=True)
