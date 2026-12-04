import unittest
from scripts import regulatory_blob_delivery as d
from scripts import extend_hospice_private_delivery as e
from scripts import regulatory_pages_deployment as pages

def index(specs):
    return {"format_version":1,"domain":d.DOMAIN,
            "scope":"overlapping source observations; not unique inspections, facilities or current compliance",
            "packs":{k:{"archive":{"path":k+".zip","bytes":10,"sha256":"a"*64},
                        "qualification":{"manifest_sha256":v[0],"source_observations":v[1],"shards":v[4],
                                         "summary":{"publication_status":"CANDIDATE_NOT_APPROVED"} if k==d.HOSPICE_NAME else {}}}
                     for k,v in specs.items()},
            "source_observations":sum(v[1] for v in specs.values()),"shards":sum(v[4] for v in specs.values())}

class HospicePrivateDeliveryTests(unittest.TestCase):
    def test_pinned_candidate(self):
        q=e.proof();self.assertEqual(q["eligible_observations"],78509);self.assertEqual(q["held_observations"],10532)
        self.assertFalse(q["public_promotion"])
    def test_exact_private_scope(self):
        old=index(d.twentythree_specs());new=index(d.twentyfour_private_specs())
        e.compare(old,new)
        self.assertEqual(len(new["packs"]),24);self.assertEqual(new["source_observations"],4391777)
        self.assertEqual(new["shards"],3642)
        new["packs"][d.CLIA_NAME]["archive"]["sha256"]="b"*64
        with self.assertRaises(ValueError):e.compare(old,new)
    def test_private_only_status(self):
        x=index(d.twentyfour_private_specs())
        x["packs"][d.HOSPICE_NAME]["qualification"]["summary"]["publication_status"]="APPROVED"
        with self.assertRaises(ValueError):d.validate_index(x)
    def test_bad_manifest_and_old_release(self):
        d.validate_index(index(d.twentythree_specs()))
        x=index(d.twentyfour_private_specs());x["packs"][d.HOSPICE_NAME]["qualification"]["manifest_sha256"]="b"*64
        with self.assertRaises(ValueError):d.validate_index(x)
    def test_storage_boundary(self):
        prefix=d.PREFIX+"/"+"a"*64+"/files/"
        self.assertEqual(d.safe_name(prefix+d.HOSPICE_NAME+".zip"),prefix+d.HOSPICE_NAME+".zip")
        with self.assertRaises(ValueError):d.safe_name(prefix+"unqualified.zip")
    def test_public_manifest_guard_rejects_private_pack(self):
        specs=d.twentyfour_private_specs()
        m={"files":[{"origin":"verified-regulatory-blob","path":"web/"+name+"/manifest.json","sha256":v[0],"bytes":10}
                    for name,v in specs.items()],
           "source_observations":sum(v[1] for v in specs.values()),"regulatory_files":sum(v[4]+1 for v in specs.values())}
        with self.assertRaises(ValueError):pages.live_manifest_pins(m)
if __name__=="__main__":unittest.main()
