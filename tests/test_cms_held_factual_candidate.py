import json
import tempfile
import unittest
from pathlib import Path
from scripts import build_cms_held_factual_candidate as c
from scripts import archive_cms_hospital_reference_hcahps as h

class HeldFactualCandidateTests(unittest.TestCase):
    def test_exact_pins_and_field_exclusions(self):
        for family,rows,fields in (("asc",5786,46),("updates",1305,3)):
            p=c.proof(family)
            self.assertEqual(p["rows"],rows)
            self.assertEqual(len(c.public_fields(family)),fields)
            self.assertEqual(c.metadata(family,p)["withheld_fields"],[c.FAMILIES[family][1]])
            self.assertNotIn(c.FAMILIES[family][1],{f["field"] for f in c.public_fields(family)})
    def test_asc_exact_source_rows_without_npi_or_inferred_link(self):
        which=c.FAMILIES["asc"][0]
        fields=h.scope(which)[2]
        private="1234567890"
        fixture={"Facility Name":"Institution","Facility ID":"05C0001234","NPI":private,"City/Town":"City","State":"AL","ZIP Code":"00123","Year":"2025","ASC-1 Rate*":"0.0"}
        raw=[fixture.get(f,"") for f in fields]
        row=h.project_row(which,1,raw,set())
        ordinal,values,group=c.project_row("asc",row)
        self.assertEqual((ordinal,group),(1,"unmatched-AL"))
        self.assertNotIn(private,values)
        self.assertEqual(values,raw[:fields.index("NPI")]+raw[fields.index("NPI")+1:])
        self.assertEqual(c.routing("asc",values)[1],("05C0001234","AL","asc_directory_not_qualified"))
        raw[0]="Institution "+private
        with self.assertRaises(ValueError):
            c.project_row("asc",h.project_row(which,1,raw,set()))
    def test_updates_guard_and_narrative_exclusion(self):
        which=c.FAMILIES["updates"][0]
        raw=["https://data.cms.gov/provider-data/topics/hospitals","Hospital General Information.csv","12-Nov-26","PRIVATE_NARRATIVE"]
        row=h.project_row(which,1,raw,set())
        self.assertEqual(c.project_row("updates",row),(1,raw[:3],"all"))
        self.assertEqual(c.project_row("updates",h.project_row(which,2,["",*raw[1:]],set())),(2,["",*raw[1:3]],"all"))
        for bad in (["https://example.invalid",raw[1],raw[2]],[raw[0]+"?secret=x",raw[1],raw[2]],[raw[0],"file@example.invalid",raw[2]],[raw[0],raw[1],"not a date"]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):c.routing("updates",bad)
    def test_compact_public_projection_digest_and_corruption(self):
        family="updates";which=c.FAMILIES[family][0]
        p=dict(c.proof(family),rows=2,reported_provider_keys=0,association_states={"not_provider_grain":2})
        values=[["https://data.cms.gov/provider-data/topics/hospitals","Hospital.csv","12-Nov-26"],["","Hospital.csv","01/01/2026"]]
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);sd=root/"shards";sd.mkdir()
            recon=c.PublicReconciliation(family);shard=c.Shard()
            for i,v in enumerate(values,1):
                self.assertEqual(recon.add(i,v),"all");shard.add(i,v)
            name=which+"-all";f=sd/(name+".json");f.write_bytes(c.encode_shard(shard.data(which,"all",p["source"])))
            summary=recon.result(p)
            manifest={"format_version":1,"scope":c.SCOPE,"sources":{which:c.metadata(family,p)},"shards":{name:{"bytes":f.stat().st_size,"sha256":c.sha(f),"rows":2,"dataset":which,"group":"all"}},"summary":{which:summary}}
            (root/"manifest.json").write_bytes(c.a.encode(manifest))
            verified=c.verify_pack(family,root,p)
            self.assertEqual(verified["public_projection_sha256"],summary["public_projection_sha256"])
            self.assertFalse(verified["public_promotion"])
            f.write_bytes(f.read_bytes()+b" ")
            with self.assertRaises(ValueError):c.verify_pack(family,root,p)
