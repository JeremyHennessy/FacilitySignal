import unittest
from types import SimpleNamespace
from scripts import audit_current_azure_prefix as m

class PrefixMetadataAuditTests(unittest.TestCase):
    def test_current_exact_repository_sources(self):
        ledger=m.load(m.LEDGER);catalog=m.load(m.CATALOG)
        expected=m.expected_sources(ledger,catalog)
        self.assertEqual(len(catalog["datasets"]),77)
        self.assertEqual(sum(x["archived_verified_rows"]==x["source_rows"] for x in catalog["datasets"]),77)
        self.assertGreaterEqual(len(expected),len(ledger["receipts"]))
        self.assertEqual(sum(any(o.startswith("hospital_catalog:") for o in v["origins"]) for v in expected.values()),76)
        self.assertEqual(sum("hospital_general_archive" in v["origins"] for v in expected.values()),1)
    def test_scope_and_folder_classification(self):
        prefix=m.a.PREFIX+"/"
        key="hcris-hha-2024";digest="a"*64;root=m.source.prefix_for(key,digest)
        names={root+"/files/projection.sqlite3":(123,'"a"',False),root+"/files/audit.json":(34,'"b"',False),root+"/complete.json":(456,'"c"',False),
               root+"/files":(0,'"d"',True),prefix+"foreign/private-path":(10,'"e"',False),m.a.POINTER:(2,'"f"',False),
               m.delivery.PREFIX+"/"+"b"*64+"/complete.json":(17,'"g"',False)}
        sources,deliveries,layers,totals,other=m.classify(names)
        self.assertEqual(set(sources),{(key,digest)})
        self.assertEqual(len(sources[(key,digest)]),3)
        self.assertEqual(set(deliveries),{"b"*64})
        self.assertEqual(other,{"unclassified":1})
        self.assertEqual(sum(v["objects"] for v in totals.values()),len(names))
        self.assertEqual(sum(v["bytes"] for v in totals.values()),sum(x[0] for x in names.values()))
    def test_exact_payload_membership_and_historic_pin(self):
        files=[{"path":"projection.sqlite3","bytes":5,"sha256":"a"*64},{"path":"audit.json","bytes":6,"sha256":"b"*64}]
        members={"complete.json":"receipt","files/projection.sqlite3":"db","files/audit.json":"audit"}
        items={"receipt":(1,'"a"',False),"db":(5,'"b"',False),"audit":(6,'"c"',False)}
        self.assertEqual(m.payload_metadata(items,members,{"files":files},files),{"payload_files":2,"payload_bytes":11})
        with self.assertRaises(ValueError):m.payload_metadata({**items,"db":(4,'"b"',False)},members,{"files":files})
        with self.assertRaises(ValueError):m.payload_metadata(items,{**members,"unexpected":"db"},{"files":files})
        with self.assertRaises(ValueError):m.payload_metadata(items,members,{"files":files},[dict(files[0],sha256="c"*64),files[1]])
    def test_scan_prefix_boundary_and_no_metadata_leak(self):
        class Container:
            def __init__(self,names):self.names=names
            def list_blobs(self,**kw):
                self.kw=kw
                return [SimpleNamespace(name=x,size=1,etag='"a"',metadata={"secret":"not emitted"}) for x in self.names]
        p=m.a.PREFIX+"/"
        c=Container([p+"x"]);result=m.scan(SimpleNamespace(container=c))
        self.assertEqual(c.kw["name_starts_with"],p)
        self.assertNotIn("secret",str(result))
        for names in ([p+"x",p+"x"],["outside/prefix"]):
            with self.assertRaises(ValueError):m.scan(SimpleNamespace(container=Container(names)))

    def test_october_standalone_search_is_aggregate_only(self):
        p=m.a.PREFIX+"/"
        items={p+"undisclosed.zip":(37083011,"private",False),
               p+"prior/nursing-homes_2026-10-28.zip":(37083011,"private",False),
               p+"other":(70241,"private",False), p+"not-a-file":(2022,"private",True)}
        out=m.nursing_candidates(items)
        self.assertEqual(out["october_zip"],dict(same_size=2,same_size_and_exact_basename=1,same_size_and_digest_in_path=0))
        self.assertEqual(out["context"]["same_size"],0)
        self.assertEqual(out["companion_manifest"]["same_size"],1)
        self.assertNotIn("undisclosed",str(out))
        self.assertNotIn("private",str(out))

    def test_separate_held_scope_and_inherited_metadata(self):
        full={k:{"archive":{"sha256":v[0]},"qualification":{"manifest_sha256":v[0],"source_observations":v[1]}}
              for k,v in m.delivery.thirtythree_private_specs().items()}
        base={k:full[k] for k in m.delivery.twentyfive_private_specs()}
        result=m.regulatory_comparison(base,full)
        self.assertEqual(result["matching_inherited_packs"],25)
        self.assertEqual(sum(result["held_populations"].values()),476550)
        self.assertEqual(result["admitted_from_held"],0)
        key=next(iter(base))
        for changed in (base,{**full,key:dict(full[key],archive={})},{**full,"unknown":full[key]}):
            with self.assertRaises(ValueError):
                m.regulatory_comparison(base,changed)
