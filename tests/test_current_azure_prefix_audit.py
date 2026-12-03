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
