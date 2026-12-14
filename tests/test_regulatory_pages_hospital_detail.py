from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from scripts import hospital_detail_admission as fiscal


class FiscalAdmissionTests(TestCase):
    def test_policy_and_duplicate_or_unqualified_content(self):
        base = fiscal.base
        roles = base.roles
        proof = fiscal.policy()
        self.assertEqual(proof["signed_counts"]["Net Income"],
                         dict(absent=9, negative=1148, positive=2404))
        self.assertEqual(proof["signed_counts"][fiscal.detail.HOLD],dict(positive=1559,absent=2002))
        m = dict(release=roles.hha.RELEASE, receipt_sha256=roles.hha.RECEIPT,
                 snf_puf=dict(roles.snf.LINEAGE), nursing_roles=dict(roles.LINEAGE),
                 hospital_property=dict(base.LINEAGE), hospital_detail=deepcopy(fiscal.LINEAGE),
                 files=[dict(roles.FILE), dict(roles.snf.FILE), dict(base.FILE),
                        dict(path=roles.snf.CAPACITY, origin="approved-checkout", sha256=roles.delivery.roles.PERIODS),
                        dict(path="web/public-directory/nursing.json", origin="approved-checkout",
                             sha256=roles.delivery.roles.DIRECTORY),
                        dict(path="web/hcris-capacity/hospital.json", origin="approved-checkout", sha256=base.hp.CAPACITY),
                        *deepcopy(fiscal.FILES)])
        self.assertTrue(fiscal.check_manifest(m, required=True))
        self.assertFalse(fiscal.check_manifest(dict(files=[])))
        for change in (
            lambda x:x.pop("hospital_property"), lambda x:x.pop("hospital_detail"),
            lambda x:x["files"].pop(), lambda x:x["files"][-1].update(bytes=123),
            lambda x:x["files"][-1].update(origin="approved-checkout"),
            lambda x:x["hospital_detail"]["components"][0].update(sha256="0"*64),
            lambda x:x["files"].append(dict(fiscal.FILES[0],path="web/extra")),
            lambda x:x["files"].append(dict(fiscal.FILES[0],path="web/extra",sha256=base.RESERVED)),
            lambda x:x["files"].append(dict(fiscal.FILES[0],path="product/cms-hospital-fiscal-detail/extra",
                                            origin="approved-checkout",sha256="0"*64)),
        ):
            other = deepcopy(m)
            change(other)
            with self.assertRaises(ValueError):
                fiscal.check_manifest(other, required=True)
        with patch.object(fiscal,"DECISION","a"*64), self.assertRaises(ValueError):
            fiscal.policy()
        for i in range(2):
            with self.assertRaises(ValueError):
                fiscal.validate(b"{}", i)

    def test_reject_private_or_write_operations(self):
        with patch.dict(fiscal.os.environ,{},clear=True), patch.object(fiscal.statement,"Reader") as reader:
            with self.assertRaises(ValueError):
                fiscal.append_projection(Path(),Path(),{})
            reader.assert_not_called()
        reader = object.__new__(fiscal.statement.Reader)
        reader.bind(fiscal.base.PROJECTION)
        with self.assertRaises(ValueError):
            reader.create(reader.obj)
        with self.assertRaises(ValueError):
            reader.list(reader.payload)
        with self.assertRaises(ValueError):
            reader.blob(reader.obj)
