import unittest
from scripts import regulatory_blob_delivery as d
from scripts import extend_hospital_additional_quality_delivery as e

class HospitalAdditionalQualityDeliveryTests(unittest.TestCase):
    def index(self,specs):
        return {"format_version":1,"domain":d.DOMAIN,
                "scope":"overlapping source observations; not unique inspections, facilities or current compliance",
                "packs":{k:{"archive":{"path":k+".zip","bytes":10,"sha256":"a"*64},
                    "qualification":{"manifest_sha256":v[0],"source_observations":v[1],"shards":v[4],"summary":{}}}
                    for k,v in specs.items()},
                "source_observations":sum(v[1] for v in specs.values()),"shards":sum(v[4] for v in specs.values())}
    def test_prior_and_extended_exact_scope(self):
        old=self.index(d.fifteen_specs());new=self.index(d.seventeen_specs())
        d.validate_index(old)
        e.compare(old,new)
        self.assertEqual(new["source_observations"],3995083)
        self.assertEqual(new["shards"],3146)
        self.assertEqual(len(d.fifteen_specs()),15)
        self.assertEqual(len(d.seventeen_specs()),17)
        new["packs"][d.CAH_NAME]["archive"]["sha256"]="b"*64
        with self.assertRaises(ValueError):e.compare(old,new)
    def test_private_boundary(self):
        p=d.PREFIX+"/"+"a"*64+"/files/"
        self.assertEqual(d.safe_name(p+d.PCH_NAME+".zip"),p+d.PCH_NAME+".zip")
        self.assertEqual(d.safe_name(p+d.SUPPLEMENTAL_NAME+".zip"),p+d.SUPPLEMENTAL_NAME+".zip")
        with self.assertRaises(ValueError):d.safe_name(p+"unqualified.zip")
    def test_missing_prior_family_rejected(self):
        new=self.index(d.seventeen_specs());new["packs"].pop(d.CAH_NAME)
        with self.assertRaises(ValueError):d.validate_index(new)
