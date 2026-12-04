import unittest
from scripts import regulatory_blob_delivery as d
from scripts import extend_hha_private_delivery as e
from scripts import regulatory_pages_deployment as pages

def index(specs):
    return {"format_version":1,"domain":d.DOMAIN,
            "scope":"overlapping source observations; not unique inspections, facilities or current compliance",
            "packs":{k:{"archive":{"path":k+".zip","bytes":10,"sha256":"a"*64},
                        "qualification":{"manifest_sha256":v[0],"source_observations":v[1],"shards":v[4],
                                         "summary":{"publication_status":"CANDIDATE_NOT_APPROVED"} if k in (d.HOSPICE_NAME,d.HHA_FACTUAL_NAME) else {}}}
                     for k,v in specs.items()},
            "source_observations":sum(v[1] for v in specs.values()),"shards":sum(v[4] for v in specs.values())}

class HhaPrivateDeliveryTests(unittest.TestCase):
    def test_candidate_receipt(self):
        q=e.proof();self.assertEqual(q["source_observations"],134770);self.assertEqual(len(q["projected_fields"]),30)
        self.assertFalse(q["public_promotion"])
    def test_private_scope_and_prior_parity(self):
        old=index(d.twentyfour_private_specs());new=index(d.twentyfive_private_specs())
        e.compare(old,new)
        self.assertEqual(len(new["packs"]),25);self.assertEqual(new["source_observations"],4526547)
        self.assertEqual(new["shards"],3697)
        new["packs"][d.HOSPICE_NAME]["archive"]["sha256"]="b"*64
        with self.assertRaises(ValueError):e.compare(old,new)
    def test_reject_status_and_manifest_mutation(self):
        for key,value in (("summary",{"publication_status":"APPROVED"}),("manifest_sha256","b"*64)):
            x=index(d.twentyfive_private_specs());x["packs"][d.HHA_FACTUAL_NAME]["qualification"][key]=value
            with self.assertRaises(ValueError):d.validate_index(x)
    def test_storage_boundary(self):
        prefix=d.PREFIX+"/"+ "a"*64+"/files/"
        self.assertEqual(d.safe_name(prefix+d.HHA_FACTUAL_NAME+".zip"),prefix+d.HHA_FACTUAL_NAME+".zip")
        with self.assertRaises(ValueError):d.safe_name(prefix+"unqualified.zip")
    def test_public_guard_rejects_hha(self):
        specs=d.twentyfive_private_specs()
        m={"files":[{"origin":"verified-regulatory-blob","path":"web/"+name+"/manifest.json","sha256":v[0],"bytes":10}
                    for name,v in specs.items()],
           "source_observations":sum(v[1] for v in specs.values()),"regulatory_files":sum(v[4]+1 for v in specs.values())}
        with self.assertRaises(ValueError):pages.live_manifest_pins(m)
if __name__=="__main__":unittest.main()
