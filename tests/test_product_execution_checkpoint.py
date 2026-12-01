import json
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class ProductExecutionEvidence(unittest.TestCase):
    def test_scope_and_proof(self):
        p=json.loads((ROOT/"research/product_execution_checkpoint_20261201.json").read_text())
        r=json.loads((ROOT/p["baseline_register"]).read_text())
        self.assertEqual(p["status"],"PARTIAL")
        self.assertEqual(r["status"],"PARTIAL")
        ids={x["id"] for x in r["capabilities"]}
        self.assertTrue(all(set(x["capability_ids"])<=ids for x in p["accepted_slices"]+p["candidates"]))
        by_pr={x["pr"]:x for x in p["accepted_slices"]}
        self.assertEqual(by_pr[306]["actual_live_screenshot_review_widths"],[390,768,1024,1440])
        self.assertEqual(by_pr[306]["ordinary_and_utm_warm"],"PASS")
        n=by_pr[309]["result"]
        self.assertEqual(sum(n["source_observations_by_archive"].values()),375)
        self.assertEqual(sum(n["source_coverage_histogram"].values()),n["profiles_checked"])
        memberships=sum(int(k)*v for k,v in n["source_coverage_histogram"].items())
        self.assertEqual(memberships,324)
        self.assertEqual(sum(n["source_observations_by_archive"].values())-memberships,51)
        self.assertEqual(sum(n["planning_fid_partition"].values()),62)
        self.assertEqual(n["checksum_files"],6)
        self.assertEqual(n["azure_writes"],0)
        self.assertFalse(n["public_promotion"])
        self.assertEqual(n["confirmed_cms_provider_links"],0)
        self.assertEqual(n["private_profiles_retained_in_ci"],0)

        q=by_pr[308]
        self.assertEqual(q["live_attempt"],2)
        self.assertEqual(q["screen_checks"],264)
        self.assertEqual(q["ordinary_and_utm_warm"],"PASS")
        self.assertEqual(q["actual_live_screenshot_review_widths"],[390,768,1024,1440])
        e=by_pr[311]["result"]
        self.assertEqual(e["status"],"PASS")
        self.assertEqual(e["source_observations"],e["distinct_source_observations_attached"]+e["source_observations_without_provider_candidate"])
        self.assertEqual(e["source_observations"],14073)
        self.assertEqual(e["provider_source_records_with_candidate_emissions"],94)
        self.assertEqual(e["checksum_files"],26)
        self.assertEqual(e["azure_writes"],0)
        self.assertEqual(e["unit_conversions"],0)
        self.assertFalse(e["public_promotion"])
