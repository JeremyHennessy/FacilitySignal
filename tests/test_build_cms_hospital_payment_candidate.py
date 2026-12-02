import json
import unittest
from scripts import build_cms_hospital_payment_candidate as c
from scripts import archive_cms_hospital_reference_hcahps as h


class PaymentCandidateTests(unittest.TestCase):
    def test_exact_pins(self):
        p=c.proof()
        self.assertEqual(len(p),15)
        self.assertEqual(sum(x["rows"] for x in p.values()),41408)
        self.assertEqual(sum(x["columns"] for x in p.values()),305)
        self.assertEqual(sum(x["public_fields"] for x in p.values()),304)
        self.assertEqual(p["payment-mspb-precision"]["association_states"],{"reported_ccn_only_no_state":2974})
        self.assertEqual(p["payment-hrrp"]["association_states"]["no_exact_ccn_state_candidate"],222)

    def values(self,which,ccn="010001",phone="555-1234"):
        fields=h.scope(which)[2]
        data={"Facility ID":ccn,"Facility Name":"Institution","Address":"Address","City/Town":"City","State":"AL","ZIP Code":"00123","County/Parish":"County","Telephone Number":phone,"Measure ID":"TEST","Measure Name":"Test measure","Fiscal Year":"2026","Start Date":"01/01/2025","End Date":"12/31/2025","Score":"0.98","Value":"0.980001"}
        return [data.get(f,"Not Available") for f in fields]

    def test_all_grains_roundtrip(self):
        keys={("010001","AL")}
        for which,p in c.proof().items():
            with self.subTest(dataset=which):
                fields=h.scope(which)[2]
                row=h.project_row(which,1,self.values(which),keys)
                group=("matched-AL" if "State" in fields else "ccn-only") if h.provider_grain(which) else "all"
                groups=c.project(which,[row],keys)
                self.assertEqual(set(groups),{group})
                data=json.loads(c.encode_shard(groups[group].data(which,group,p["source"])))
                self.assertNotIn("555-1234",data["dictionary"])
                self.assertEqual(list(c.reverse(which,data,keys)),[row])
                self.assertEqual(c.metadata(which,p)["withheld_fields"],["Telephone Number"] if h.phone_index(which) is not None else [])
                recon=h.Reconciliation(which,keys)
                recon.add(row)
                s=recon.summary(1,h.phone_index(which) is None)
                sample=dict(p,rows=1,literal=s["projected_rows_sha256"],providers=s["distinct_exact_directory_candidates"],reported_provider_keys=s["distinct_reported_provider_keys"],association_states=s["association_states"],phone_presence_states=s["field_value_states"].get("Telephone Number"))
                out=c.summary(which,[c.reverse(which,data,keys)],keys,sample)
                self.assertEqual(out["association_states"],s["association_states"])
                self.assertEqual(out["named_period_counts"],s["named_period_counts"])
                self.assertNotIn("Telephone Number",out["field_value_states"])

    def test_unmatched_provider_retained_and_not_matched(self):
        which="payment-hrrp";keys={("010001","AL")}
        rows=[h.project_row(which,1,self.values(which),keys),h.project_row(which,2,self.values(which,"010002"),keys)]
        groups=c.project(which,rows,keys)
        self.assertEqual(set(groups),{"matched-AL","unmatched-AL"})
        p=c.proof()[which]
        for group,shard in groups.items():
            data=shard.data(which,group,p["source"])
            self.assertEqual(list(c.reverse(which,data,keys)),[rows[0 if group=="matched-AL" else 1]])
            data["group"]="matched-AL" if group=="unmatched-AL" else "unmatched-AL"
            with self.assertRaises(ValueError):
                list(c.reverse(which,data,keys))

    def test_nonuniform_phone_presence_fails_closed(self):
        which="payment-mspb-hospital";keys={("010001","AL")}
        row=h.project_row(which,1,self.values(which,phone=""),keys)
        with self.assertRaises(ValueError):
            c.project(which,[row],keys)
