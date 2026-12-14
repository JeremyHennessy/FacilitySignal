import copy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from scripts import nursing_role_admission as roles


class OrganizationScopeTests(TestCase):
    def fixture(self):
        return dict(release=roles.hha.RELEASE,receipt_sha256=roles.hha.RECEIPT,
                    snf_puf=dict(roles.snf.LINEAGE),nursing_roles=dict(roles.LINEAGE),
                    files=[dict(roles.FILE),dict(roles.snf.FILE),
                           dict(path=roles.snf.CAPACITY,origin="approved-checkout",sha256=roles.delivery.roles.PERIODS),
                           dict(path="web/public-directory/nursing.json",origin="approved-checkout",sha256=roles.delivery.roles.DIRECTORY)])

    def test_narrow_institutional_scope(self):
        m=self.fixture()
        self.assertTrue(roles.check_manifest(m,required=True))
        self.assertFalse(roles.check_manifest(dict(files=[])))
        for change in [
            lambda x:x.pop("snf_puf"), lambda x:x.pop("nursing_roles"),
            lambda x:x["nursing_roles"].update(property_title=True),
            lambda x:x["files"][0].update(origin="approved-checkout"),
            lambda x:x["files"][0].update(path="web/another/path"),
            lambda x:x["files"][0].update(bytes=1),
            lambda x:x["files"][0].update(sha256="f"*64),
            lambda x:x["files"][-1].update(sha256="f"*64),
            lambda x:x["files"].append(dict(roles.FILE,path="web/other",origin="approved-checkout")),
            lambda x:x["files"].append(dict(roles.FILE,path="product/cms-nursing-roles/extra"))]:
            other=copy.deepcopy(m)
            change(other)
            with self.assertRaises(ValueError):
                roles.check_manifest(other)
        with patch.object(roles,"DECISION","a"*64), self.assertRaises(ValueError):
            roles.policy()

    def test_no_connection_off_main_or_untrusted_job(self):
        with patch.dict(roles.os.environ,{},clear=True), patch.object(roles,"ReadOnlyCounts") as client:
            with self.assertRaises(ValueError):
                roles.append_projection(Path(),Path(),{})
            client.assert_not_called()
        store=roles.ReadOnlyCounts.__new__(roles.ReadOnlyCounts)
        with self.assertRaises(ValueError):
            store.create(roles.delivery.OBJECT,None,0,"")

class HospitalPropertyScopeTests(TestCase):
    def test_property_scope(self):
        from scripts import hospital_property_admission as hp
        d=hp.policy()
        self.assertEqual(len(d["fields"]["order"]),16)
        self.assertNotIn("Contract Labor: Direct Patient Care",d["fields"]["order"])
        m=OrganizationScopeTests().fixture()
        m["files"].extend([dict(hp.FILE),dict(path="web/hcris-capacity/hospital.json",origin="approved-checkout",sha256=hp.hp.CAPACITY)])
        m["hospital_property"]=dict(hp.LINEAGE)
        self.assertTrue(hp.check_manifest(m,required=True))
        for change in [
            lambda x:x.pop("nursing_roles"),
            lambda x:x.pop("hospital_property"),
            lambda x:x["files"][-1].update(sha256="0"*64),
            lambda x:x["files"][-2].update(origin="approved-checkout"),
            lambda x:x["files"].append(dict(hp.FILE,path="web/other")),
            lambda x:x["files"].append(dict(hp.FILE,path="web/other",sha256=hp.RESERVED)),
            lambda x:x["files"].append(dict(hp.FILE,path="web/other",sha256=hp.PROJECTION)),
            lambda x:x["files"].append(dict(hp.FILE,path="web/"+hp.source.FILES[1],sha256="0"*64)),
        ]:
            altered=copy.deepcopy(m)
            change(altered)
            with self.assertRaises(ValueError):
                hp.check_manifest(altered,required=True)
        with self.assertRaises(ValueError):
            hp.validate(b"{}")
        reader=hp.ComponentReader.__new__(hp.ComponentReader)
        reader.bind(hp.PROJECTION)
        for path in (reader.reserved,reader.base+"/files/unapproved.json"):
            with self.assertRaises(ValueError):
                reader.blob(path)
        with self.assertRaises(ValueError):
            reader.create(reader.obj)
