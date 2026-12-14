"""Synthetic October row and private store boundary tests."""
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scripts import deliver_nursing_citation_fields as d
from test_deliver_hospital_periods import Memory


class OriginalIndicators(unittest.TestCase):
    def test_complete_normalized_row_including_closed_domain_values(self):
        orig=d.original
        provider=dict(state="AZ",ccn="123456",name="Example 100% é",address="1 Main",city="Sample",zip="00001")
        base=["2026-07-20","Health","F0012","Category","Text, with comma","C",
              "Deficient, provider has plan of correction","source_reports_plan",None,"blank"]
        for family,note in (("health_citations","29"),("fire_citations","New")):
            if family=="fire_citations":
                base[1:3]=["Fire Safety","K0101"]
            spec=orig.layout(family)
            values=("3","Y","Y","N","N","Y")
            extra=orig.context.context(provider,{2},family,2)
            extra.update(zip(orig.pins.FIELDS,values))
            cols=orig.source.literal_fields(family,provider,base,extra)
            data=dict(zip(map(orig.clean_key,orig.source.COLUMNS[family]),cols))
            digest=sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
            self.assertEqual(orig.literal(family,provider,base,digest,spec),values+(note,))
            with self.assertRaises(ValueError):
                orig.literal(family,dict(provider,zip="00002"),base,digest,spec)

    def test_exact_trust_boundary(self):
        env=dict(GITHUB_REPOSITORY="JeremyHennessy/FacilitySignal",GITHUB_REF="refs/heads/main",
                 GITHUB_EVENT_NAME="push",GITHUB_WORKFLOW_REF=d.WORKFLOW,GITHUB_JOB="deliver",
                 GITHUB_RUN_ATTEMPT="1",GITHUB_RUN_ID="2",GITHUB_SHA="a"*40)
        self.assertEqual(d.trusted(env),("bootstrap-2-1","a"*40))
        for name in env:
            with self.assertRaises(ValueError):
                d.trusted(dict(env,**{name:"wrong"}))
        self.assertEqual(len(d.names()),416)
        self.assertEqual(d.DIGEST,"9db4997fba770b35506d32f03d8eb940656d0ae11c8569f930efb1ace7933467")
        with self.assertRaises(ValueError):
            d.validate([b"wrong",b"wrong"])
        store=d.Store.__new__(d.Store)
        store.bind()
        with self.assertRaises(ValueError):
            store.bind()
        with self.assertRaises(ValueError):
            store.create(store.obj,None,0,"application/zip")
        with self.assertRaises(ValueError):
            store.blob("other")
        with self.assertRaises(ValueError):
            store.delete_probe()

    def test_conditional_readback_and_partial_resume(self):
        run=("bootstrap-3-1","c"*40)
        with TemporaryDirectory() as tmp:
            out=Path(tmp)
            (out/"companion").mkdir()
            (out/"companion"/"manifest.json").write_bytes(b"fixture")
            (out/"context.json").write_bytes(b"{}")
            with patch.object(d,"names",return_value=["manifest.json"]), patch.object(d.original,"check",return_value={}):
                parts=d.bundle(out)
                self.assertEqual(parts,d.bundle(out))
                pins=[d.archive.bytes_record(f["path"],data) for f,data in zip(d.FILES,parts)]
                with patch.object(d,"FILES",pins):
                    s=Memory()
                    d.Store.bind(s)
                    s.writable=True
                    s.objects[s.obj]=parts[0]
                    s.objects[s.payload+"/extra"]=b"extra"
                    with self.assertRaises(ValueError):
                        d.publish(s,tmp,parts,*run)
                    self.assertNotIn(s.complete,s.objects)
                    del s.objects[s.payload+"/extra"]
                    proof,writes=d.publish(s,tmp,parts,*run)
                    self.assertEqual(writes,1)
                    s.writable=False
                    self.assertEqual(d.publish(s,tmp,parts,*run),(proof,0))
                    self.assertEqual(d.verify(s,tmp,proof["receipt_sha256"],*run),proof)
                    with self.assertRaises(ValueError):
                        d.verify(s,tmp,"0"*64,*run)
                    for name in (s.obj,s.reserved,s.complete):
                        saved=s.objects[name]
                        s.objects[name]=b"!"+saved[1:]
                        with self.assertRaises(ValueError):
                            d.publish(s,tmp,parts,*run)
                        s.objects[name]=saved
                    original=s.list
                    s.list=lambda prefix: (dict(item,etag="other") for item in original(prefix))
                    with self.assertRaises(ValueError):
                        d.verify(s,tmp,None,*run)
                    s.closed=False
                    with self.assertRaises(ValueError):
                        d.publish(s,tmp,parts,*run)
