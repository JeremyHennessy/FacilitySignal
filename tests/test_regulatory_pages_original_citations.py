from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from scripts import nursing_citation_admission as gate


class OctoberEvidence(TestCase):
    def test_signed_scope_and_ineligible_content(self):
        doc=gate.policy()
        self.assertEqual(doc["coverage"]["health_citations"]["both_standard_and_complaint"],28725)
        self.assertEqual(doc["coverage"]["fire_citations"]["both_standard_and_complaint"],76)
        self.assertEqual(doc["coverage"]["health_citations"]["footnote_29"],194)
        fiscal=gate.fiscal
        base=fiscal.base
        roles=base.roles
        m=dict(release=roles.hha.RELEASE,receipt_sha256=roles.hha.RECEIPT,
               snf_puf=dict(roles.snf.LINEAGE),nursing_roles=dict(roles.LINEAGE),
               hospital_property=dict(base.LINEAGE),hospital_detail=deepcopy(fiscal.LINEAGE),
               nursing_original=dict(gate.LINEAGE),files=[dict(roles.FILE),dict(roles.snf.FILE),dict(base.FILE),
                 dict(path=roles.snf.CAPACITY,origin="approved-checkout",sha256=roles.delivery.roles.PERIODS),
                 dict(path="web/public-directory/nursing.json",origin="approved-checkout",sha256=roles.delivery.roles.DIRECTORY),
                 dict(path="web/hcris-capacity/hospital.json",origin="approved-checkout",sha256=base.hp.CAPACITY),
                 dict(path="web/cms-nursing-regulatory/manifest.json",origin="verified-regulatory-blob",
                      sha256=gate.projection.fields.BASE_PIN),*deepcopy(fiscal.FILES),dict(gate.FILE)])
        self.assertTrue(gate.check_manifest(m,required=True))
        self.assertFalse(gate.check_manifest(dict(files=[])))
        for change in (
            lambda x:x.pop("hospital_detail"),lambda x:x.pop("nursing_original"),
            lambda x:x["files"].pop(),lambda x:x["files"][-1].update(bytes=2),
            lambda x:x["files"][-1].update(origin="approved-checkout"),
            lambda x:x["files"][-3].update(sha256="f"*64),
            lambda x:x["nursing_original"].update(edition="2026-11-20"),
            lambda x:x["files"].append(dict(gate.FILE,path="web/alternate")),
            lambda x:x["files"].append(dict(gate.FILE,path="product/cms-nursing-original/extra",
                                            origin="approved-checkout",sha256="0"*64)),
        ):
            other=deepcopy(m)
            change(other)
            with self.assertRaises(ValueError):
                gate.check_manifest(other,required=True)
        for pin in gate.delivery.FILES:
            with self.assertRaises(ValueError):
                gate.check_manifest(dict(files=[dict(pin,origin="approved-checkout")]))
        with patch.object(gate,"DECISION","e"*64),self.assertRaises(ValueError):
            gate.policy()
        with self.assertRaises(ValueError):
            gate.validate(b"{}")
        with self.assertRaises(ValueError):
            gate.Reader.__new__(gate.Reader).create("blob")
        with patch.dict(gate.os.environ,{},clear=True),patch.object(gate,"Reader") as read:
            with self.assertRaises(ValueError):
                gate.append_projection(Path("."),gate.ROOT,{})
            read.assert_not_called()

    def test_all_categorical_combinations(self):
        p=gate.projection
        for s in p.FAMILIES:
            for cycle in ("1","2","3"):
                for mask in range(32):
                    for note in ([False,True] if s=="health_citations" else [False]):
                        literal=[p.fields.MEMBERS[s][2],cycle,*("Y" if mask&(1<<i) else "N" for i in range(5))]
                        self.assertEqual(p.expand(p.compact(literal,note),s),(literal,note))
        for v in (0,256,True,"257",-3,418683*256+1):
            with self.assertRaises(ValueError):
                p.expand(v,p.FAMILIES[0])
        with self.assertRaises(ValueError):
            p.expand(385,p.FAMILIES[1])
