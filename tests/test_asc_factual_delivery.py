import unittest
from scripts import regulatory_blob_delivery as d
from scripts import extend_asc_factual_delivery as e

class ASCFactualDeliveryTests(unittest.TestCase):
    def index(self,specs):
        return {"format_version":1,"domain":d.DOMAIN,
                "scope":"overlapping source observations; not unique inspections, facilities or current compliance",
                "packs":{k:{"archive":{"path":k+".zip","bytes":10,"sha256":"a"*64},
                    "qualification":{"manifest_sha256":v[0],"source_observations":v[1],"shards":v[4],"summary":{}}}
                    for k,v in specs.items()},
                "source_observations":sum(v[1] for v in specs.values()),"shards":sum(v[4] for v in specs.values())}
    def test_prior_and_extended_exact_scope(self):
        old=self.index(d.eighteen_specs());new=self.index(d.nineteen_specs())
        d.validate_index(old);e.compare(old,new)
        self.assertEqual(len(d.eighteen_specs()),18)
        self.assertEqual(len(d.nineteen_specs()),19)
        self.assertEqual(new["source_observations"],4002387)
        self.assertEqual(new["shards"],3256)
        new["packs"][d.CATALOG_NAME]["archive"]["sha256"]="b"*64
        with self.assertRaises(ValueError):e.compare(old,new)
    def test_boundary_and_missing_prior_pack(self):
        prefix=d.PREFIX+"/"+"a"*64+"/files/"
        self.assertEqual(d.safe_name(prefix+d.ASC_FACTUAL_NAME+".zip"),prefix+d.ASC_FACTUAL_NAME+".zip")
        with self.assertRaises(ValueError):d.safe_name(prefix+"cms-held-factual-updates.zip")
        new=self.index(d.nineteen_specs());new["packs"].pop(d.CATALOG_NAME)
        with self.assertRaises(ValueError):d.validate_index(new)
    def test_exact_manifest_pin(self):
        new=self.index(d.nineteen_specs())
        new["packs"][d.ASC_FACTUAL_NAME]["qualification"]["manifest_sha256"]="b"*64
        with self.assertRaises(ValueError):d.validate_index(new)
