import json
import unittest
from scripts import build_cms_hospital_remaining_candidate as c
from scripts import archive_cms_hospital_reference_hcahps as h

class RemainingFactualTests(unittest.TestCase):
    def test_exact_archive_population_and_partition(self):
        a=c.proof("structured");b=c.proof("vha")
        self.assertEqual(len(a),8);self.assertEqual(len(b),3)
        self.assertFalse(set(a)&set(b))
        self.assertEqual(set(a)|set(b),set(c.REMAINING_SPECS))
        self.assertEqual(sum(p["rows"] for p in [*a.values(),*b.values()]),121933)
        self.assertEqual(sum(p["public_fields"] for p in [*a.values(),*b.values()]),169)

    def sample(self,k,ident="010001",state="AL"):
        v={"Facility ID":ident,"Facility Name":"Example institution","State":state,
           "Telephone Number":"555-1234","Address":"Example address","ZIP Code":"00123",
           "Measure ID":"TEST","Rate":"0.000001","Score":"N/A","lat":"44.123456","lon":"-63.123456",
           "Start Date":"01/01/2024","End Date":"12/31/2024"}
        return [v.get(f,"") for f in h.scope(k)[2]]

    def test_roundtrip_preserves_all_permitted_fields_and_grains(self):
        keys={("010001","AL")}
        for family in c.FAMILIES:
            for k,p in c.proof(family).items():
                with self.subTest(dataset=k):
                    row=h.project_row(k,1,self.sample(k),keys)
                    groups=c.project(k,[row],keys)
                    expected=("vha-unlinked-AL" if k in c.VHA else
                              "ccn-only" if k=="remaining-cjr-provider" else
                              "matched-AL" if k in ("remaining-psi-precision","remaining-spending-claim") else "all")
                    self.assertEqual(set(groups),{expected})
                    d=json.loads(c.encode_shard(groups[expected].data(k,expected,p["source"])))
                    self.assertEqual(list(c.reverse(k,d,keys)),[row])
                    self.assertNotIn("555-1234",d["dictionary"])
                    self.assertEqual(c.metadata(k,p)["withheld_fields"],["Telephone Number"] if k in c.VHA else [])
                    recon=h.Reconciliation(k,keys);recon.add(row)
                    s=recon.summary(1,h.phone_index(k) is None)
                    pin=dict(p,rows=1,literal=s["projected_rows_sha256"],providers=s["distinct_exact_directory_candidates"],reported_provider_keys=s["distinct_reported_provider_keys"],association_states=s["association_states"],phone_presence_states=s["field_value_states"].get("Telephone Number"))
                    got=c.summary(k,[c.reverse(k,d,keys)],keys,pin)
                    self.assertEqual(got["association_states"],s["association_states"])
                    self.assertEqual(got["named_period_counts"],s["named_period_counts"])
                    self.assertNotIn("Telephone Number",got["field_value_states"])

    def test_unmatched_spending_and_vha_not_inferred(self):
        keys={("010001","AL")}
        k="remaining-spending-claim"
        row=h.project_row(k,1,self.sample(k,"010002"),keys)
        shard=c.project(k,[row],keys)["unmatched-AL"].data(k,"unmatched-AL","a"*64)
        self.assertEqual(list(c.reverse(k,shard,keys)),[row])
        shard["group"]="matched-AL"
        with self.assertRaises(ValueError):list(c.reverse(k,shard,keys))
        k="remaining-vha-provider"
        row=h.project_row(k,1,self.sample(k),keys)
        self.assertEqual(row[5],"vha_directory_not_qualified")
        shard=c.project(k,[row],keys)["vha-unlinked-AL"].data(k,"vha-unlinked-AL","a"*64)
        shard["group"]="matched-AL"
        with self.assertRaises(ValueError):list(c.reverse(k,shard,keys))

    def test_missing_ordinal_and_private_phone_presence_fail_closed(self):
        k="remaining-maternal-state";p=c.proof("structured")[k]
        row=h.project_row(k,2,self.sample(k),set())
        d=c.project(k,[row],set())["all"].data(k,"all",p["source"])
        with self.assertRaises(ValueError):c.summary(k,[c.reverse(k,d,set())],set(),p)
        k="remaining-vha-behavioral";v=self.sample(k);v[h.phone_index(k)]=""
        row=h.project_row(k,1,v,set())
        with self.assertRaises(ValueError):c.project(k,[row],set())
