import json
import unittest
from scripts import build_cms_hospital_catalog_candidate as c
from scripts import archive_cms_hospital_reference_hcahps as h


class CatalogCandidateTests(unittest.TestCase):
    def test_exact_pins(self):
        for family,n,rows,cols in (("catalog",4,1518,193),):
            p=c.proof(family)
            self.assertEqual(len(p),n)
            self.assertEqual(sum(x["rows"] for x in p.values()),rows)
            self.assertEqual(sum(x["public_fields"] for x in p.values()),cols)

    def values(self,which,ccn="010001",phone="555-1234"):
        fields=h.scope(which)[2]
        data={"Facility ID":ccn,"Facility Name":"Institution","Address":"Address","City/Town":"City","State":"AL","ZIP Code":"00123","County/Parish":"County","Telephone Number":phone,"Measure ID":"TEST","Measure Name":"Test measure","Fiscal Year":"2026","Start Date":"01/01/2025","End Date":"12/31/2025","Score":"0.98","Value":"0.980001"}
        return [data.get(f,"Not Available") for f in fields]

    def test_all_grains_roundtrip(self):
        keys={("010001","AL")}
        for which,p in c.proof("catalog").items():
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
                self.assertEqual(out["period_counts"],s["period_counts"])
                self.assertEqual(out["named_period_counts"],s["named_period_counts"])
                self.assertEqual(out["reporting_year_literals"],s["reporting_year_literals"])
                self.assertNotIn("Telephone Number",out["field_value_states"])

    def test_unmatched_provider_retained_and_not_matched(self):
        which="catalog-ipf-facility";keys={("010001","AL")}
        rows=[h.project_row(which,1,self.values(which),keys),h.project_row(which,2,self.values(which,"010002"),keys)]
        groups=c.project(which,rows,keys)
        self.assertEqual(set(groups),{"matched-AL","unmatched-AL"})
        p=c.proof("catalog")[which]
        for group,shard in groups.items():
            data=shard.data(which,group,p["source"])
            self.assertEqual(list(c.reverse(which,data,keys)),[rows[0 if group=="matched-AL" else 1]])
            data["group"]="matched-AL" if group=="unmatched-AL" else "unmatched-AL"
            with self.assertRaises(ValueError):
                list(c.reverse(which,data,keys))

    def test_sensitive_scopes_excluded_from_candidate_proof(self):
        pins=c.proof("catalog")
        self.assertNotIn("catalog-asc-quality-facility",pins)
        self.assertNotIn("catalog-data-updates",pins)
        for which,p in pins.items():
            fields={f["field"] for f in c.metadata(which,p)["fields"]}
            self.assertNotIn("NPI",fields)
            self.assertNotIn("Telephone Number",fields)
            self.assertNotIn("Data Last Updated Details",fields)

    def test_missing_ordinal_fails_closed(self):
        which="catalog-ipf-state"; keys=set()
        row=h.project_row(which,2,self.values(which),keys)
        p=c.proof("catalog")[which]
        groups=c.project(which,[row],keys)
        with self.assertRaises(ValueError):
            c.summary(which,[c.reverse(which,groups["all"].data(which,"all",p["source"]),keys)],keys,p)
