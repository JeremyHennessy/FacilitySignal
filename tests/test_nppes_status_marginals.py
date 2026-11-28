"""FS-004: aggregate-only NPPES lifecycle evidence gate, November 28 2026.

Publisher policy: https://www.cms.gov/medicare/regulations-guidance/administrative-simplification/data-dissemination
Release index: https://download.cms.gov/nppes/NPI_Files.html
CMS publishes only NPI/deactivation date for deactivated identifiers and
restores disclosure after reactivation. Do not reconstruct former identities.
Weekly files supplement a monthly replacement, not a distinct cohort.
No source records, identifiers, network, storage, or public data promotion.
"""
import json
import unittest
from pathlib import Path

LEDGER = Path(__file__).resolve().parents[1] / "research/coverage_status.json"

def bounds(n, a, b):
    """Sharp bounds for two presence marginals, never observed co-occurrence."""
    if any(type(x) is not int for x in (n, a, b)) or not (0 <= a <= n and 0 <= b <= n):
        raise ValueError("invalid marginal counts")
    return {"both": (max(0, a+b-n), min(a,b)),
            "either": (max(a,b), min(n,a+b))}

def evaluate(a):
    n = a["distinct_valid_organization_npis"]
    states = a["organization_field_states"]
    if a["duplicate_valid_organization_rows"] != 0 or a["entity_classes"]["organization"] != n:
        raise ValueError("ambiguous organization cohort")
    for field in ("deactivation", "reactivation"):
        m = states[field]
        if set(m) - {"blank", "reported"} or sum(m.values()) != n:
            raise ValueError("unreconciled date presence")
    d, e = (states[f].get("reported",0) for f in ("deactivation","reactivation"))
    ref = a["reference_files"]["practice_location"]
    if sum(ref["key_counts"].values()) != ref["input_rows"]:
        raise ValueError("unreconciled reference membership")
    matches = ref["key_counts"]["type2_key_match"]
    keys = ref["distinct_matched_type2_npis"]
    if not (0 <= keys <= min(n,matches)):
        raise ValueError("invalid reference membership")
    return {"typed_observations": n, "deactivation_date_present": d,
            "reactivation_date_present": e, "date_presence_bounds": bounds(n,d,e),
            "untyped_deactivation_rows_excluded": a["entity_classes"]["untyped_with_deactivation"],
            "secondary_location_reference_rows": matches,
            "distinct_typed_npis_with_secondary_reference": keys,
            "current_status_qualified": False, "site_identity_qualified": False,
            "former_identity_reconstruction_allowed": False}

class NppesStatusMarginalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
        cls.baselines = cls.ledger["nppes_v2_qualified_baselines"]

    def test_actual_monthly_marginals(self):
        r = evaluate(self.baselines["monthly"]["audit"])
        self.assertEqual(r["typed_observations"], 1990237)
        self.assertEqual((r["deactivation_date_present"],r["reactivation_date_present"]), (2453,2453))
        self.assertEqual(r["date_presence_bounds"], {"both": (0,2453), "either": (2453,4906)})
        self.assertEqual(r["untyped_deactivation_rows_excluded"],360013)
        self.assertEqual((r["secondary_location_reference_rows"],r["distinct_typed_npis_with_secondary_reference"]),(137312,69772))
        self.assertFalse(r["current_status_qualified"])
        self.assertFalse(r["site_identity_qualified"])
        self.assertFalse(r["former_identity_reconstruction_allowed"])

    def test_weekly_observations_not_unique_union(self):
        rows = [evaluate(self.baselines[k]["audit"]) for k in ("week_1102","week_1109","weekly")]
        self.assertEqual(sum(r["typed_observations"] for r in rows),19308)
        self.assertEqual(sum(r["deactivation_date_present"] for r in rows),24)
        self.assertEqual(sum(r["reactivation_date_present"] for r in rows),24)
        self.assertEqual(sum(r["untyped_deactivation_rows_excluded"] for r in rows),2167)
        self.assertEqual(sum(r["secondary_location_reference_rows"] for r in rows),6034)
        self.assertTrue(all(not r["current_status_qualified"] for r in rows))

    def test_monthly_label_is_not_data_cutoff(self):
        pub = self.baselines["monthly"]["audit"]["publisher"]
        self.assertIn("03 Nov 2026",pub["last_modified"])
        self.assertIn("November 09, 2026",self.baselines["monthly"]["audit"]["publisher_label"])
        self.assertFalse(self.ledger["nppes_deactivation_blocker"]["qualified"])
        self.assertEqual(self.ledger["nppes_deactivation_blocker"]["source_rows_qualified"],0)
        # Last-Modified and label are not source-row effective dates. No ordered
        # merge or overlap claim follows from them.

    def test_bounds_fail_closed(self):
        self.assertEqual(bounds(10,8,7),{"both":(5,7),"either":(8,10)})
        for args in ((10,11,0),(10,-1,0),(10,True,0),(10,2.5,0)):
            with self.subTest(args=args),self.assertRaises(ValueError):
                bounds(*args)
