import unittest
from scripts import regulatory_blob_delivery as d
from scripts import extend_final_catalog_delivery as e

class FinalCatalogDeliveryTests(unittest.TestCase):
    def index(self,specs):
        return {"format_version":1,"domain":d.DOMAIN,
                "scope":"overlapping source observations; not unique inspections, facilities or current compliance",
                "packs":{k:{"archive":{"path":k+".zip","bytes":10,"sha256":"a"*64},
                    "qualification":{"manifest_sha256":v[0],"source_observations":v[1],"shards":v[4],"summary":{}}}
                    for k,v in specs.items()},
                "source_observations":sum(v[1] for v in specs.values()),"shards":sum(v[4] for v in specs.values())}
    def test_exact_candidate_scope(self):
        self.assertEqual(e.proof()["source_observations"],123238)
        old=self.index(d.nineteen_specs());new=self.index(d.twentytwo_specs())
        e.compare(old,new)
        self.assertEqual(len(new["packs"]),22)
        self.assertEqual(new["source_observations"],4125625)
        self.assertEqual(new["shards"],3532)
        new["packs"][d.ASC_FACTUAL_NAME]["archive"]["sha256"]="b"*64
        with self.assertRaises(ValueError):e.compare(old,new)
    def test_exact_set_and_manifest_pins(self):
        new=self.index(d.twentytwo_specs());new["packs"].pop(d.UPDATE_CELL_NAME)
        with self.assertRaises(ValueError):d.validate_index(new)
        new=self.index(d.twentytwo_specs());new["packs"][d.REMAINING_VHA_NAME]["qualification"]["manifest_sha256"]="b"*64
        with self.assertRaises(ValueError):d.validate_index(new)
    def test_storage_boundary(self):
        prefix=d.PREFIX+"/"+"a"*64+"/files/"
        for name in d.FINAL_CANDIDATES:self.assertEqual(d.safe_name(prefix+name+".zip"),prefix+name+".zip")
        with self.assertRaises(ValueError):d.safe_name(prefix+"unqualified.zip")
