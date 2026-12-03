import unittest
from scripts import regulatory_blob_delivery as d
from scripts import extend_clia_delivery as e

class CliaDeliveryTests(unittest.TestCase):
    def index(self,specs):
        return {"format_version":1,"domain":d.DOMAIN,
                "scope":"overlapping source observations; not unique inspections, facilities or current compliance",
                "packs":{k:{"archive":{"path":k+".zip","bytes":10,"sha256":"a"*64},
                    "qualification":{"manifest_sha256":v[0],"source_observations":v[1],"shards":v[4],"summary":{}}}
                    for k,v in specs.items()},
                "source_observations":sum(v[1] for v in specs.values()),"shards":sum(v[4] for v in specs.values())}
    def test_exact_scope(self):
        self.assertEqual(e.proof()["source_observations"],187643)
        old=self.index(d.twentytwo_specs());new=self.index(d.twentythree_specs())
        e.compare(old,new);self.assertEqual(len(new["packs"]),23)
        self.assertEqual(new["source_observations"],4313268);self.assertEqual(new["shards"],3588)
        new["packs"][d.HCAHPS_NAME]["archive"]["sha256"]="b"*64
        with self.assertRaises(ValueError):e.compare(old,new)
    def test_fail_closed(self):
        new=self.index(d.twentythree_specs());new["packs"].pop(d.CLIA_NAME)
        with self.assertRaises(ValueError):d.validate_index(new)
        new=self.index(d.twentythree_specs());new["packs"][d.CLIA_NAME]["qualification"]["manifest_sha256"]="b"*64
        with self.assertRaises(ValueError):d.validate_index(new)
        with self.assertRaises(ValueError):e.compare(self.index(d.nineteen_specs()),self.index(d.twentythree_specs()))
    def test_boundary_and_old_release(self):
        d.validate_index(self.index(d.twentytwo_specs()))
        prefix=d.PREFIX+"/"+"a"*64+"/files/"
        self.assertEqual(d.safe_name(prefix+d.CLIA_NAME+".zip"),prefix+d.CLIA_NAME+".zip")
        with self.assertRaises(ValueError):d.safe_name(prefix+"unqualified.zip")
