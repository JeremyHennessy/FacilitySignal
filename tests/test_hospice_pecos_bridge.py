import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from scripts import qualify_hospice_pecos_bridge as q


def e(n, ccn, state="AZ", enrolled="AZ", pac="0000000001", specialty="00-08", multi="N"):
    return (f"O{n:014d}", pac, ccn, state, enrolled, specialty, multi)


def o(n, role="34", typ="O", pac="0000000001", owner="0000000002"):
    return (typ, f"O{n:014d}", pac, owner, role)


class BridgeTests(unittest.TestCase):
    def test_literal_ccn_practice_not_enrollment_state(self):
        d = [("001500", "AZ"), ("12A456", "NY"), ("009000", "TX")]
        r = q.aggregate([e(1, "001500", enrolled="CA", multi="Y"), e(2, "12A456", "NY"),
                         e(3, "009000A", "TX"), e(4, "009000", "WA"), e(5, "", ""),
                         e(6, "000000", ""), e(7, "1500", "AZ"), e(8, "001500 ", "AZ")],
                        [o(1), o(1, "35"), o(1, "43"), o(1, "36", "I"), o(2, "37"), o(3), o(4)], d)
        self.assertEqual(r["directory"]["exact_candidates"], 2)
        self.assertEqual(r["enrollments"]["exact_candidate_ccn_shape"], {"numeric6": 1, "lettered6": 1})
        self.assertEqual(r["enrollments"]["exact_candidate_enrollment_vs_practice_state"]["enrollment_state_disagrees"], 2)
        self.assertEqual(r["enrollments"]["ccn_shape"]["lettered_suffix7"], 1)
        dispositions = r["enrollments"]["bridge_disposition"]
        self.assertEqual({k: dispositions[k] for k in ("blank_ccn", "blank_practice_state", "no_literal_directory_ccn",
                                                           "same_ccn_other_state", "invalid_ccn")}, {
            "blank_ccn": 1, "blank_practice_state": 1, "no_literal_directory_ccn": 1,
            "same_ccn_other_state": 1, "invalid_ccn": 2})
        self.assertEqual(r["owner_rows"]["exact_candidate_org_role_codes"], {"34": 1, "35": 1, "43": 1, "37": 1})
        self.assertEqual(r["owner_rows"]["types"]["individual_excluded"], 1)
        serialized = json.dumps(r)
        self.assertNotIn("001500", serialized)
        self.assertNotIn("0000000002", serialized)

    def test_conflicting_rows_and_roles_hold_entire_candidate_keys(self):
        d = [("001500", "AZ"), ("001501", "AZ"), ("001501", "AZ"), ("001502", "AZ"),
             ("001503", "AZ"), ("001504", "AZ"), ("001505", "AZ")]
        r = q.aggregate([e(1, "001500"), e(1, "001504", pac=""),
                         e(2, "001501"), e(3, "001502"), e(4, "001502"), e(5, "001503"),
                         e(6, "001504"), e(7, "001505", pac="")],
                        [o(1), o(3), o(5), o(5), o(5, "43"), o(5, "36", pac="0000009999"),
                         o(5, "99"), o(9), o(7)], d)
        self.assertEqual(r["directory"]["exact_candidates"], 1)
        self.assertEqual(r["enrollments"]["counts"]["conflicting_duplicate_eid_groups"], 1)
        self.assertEqual(r["enrollments"]["bridge_disposition"]["ambiguous_enrollment_pair"], 3)
        self.assertEqual(r["enrollments"]["bridge_disposition"]["ambiguous_directory_pair"], 1)
        self.assertEqual(r["owner_rows"]["organization_disposition"], {
            "invalid_role_or_identifier": 1, "no_enrollment_id": 1, "ambiguous_enrollment_id": 1,
            "conflicting_provider_pac": 2, "duplicate_role_key": 2,
            "no_exact_directory_candidate": 1, "exact_candidate": 1,
        })
        self.assertEqual(r["owner_rows"]["exact_candidate_org_role_codes"], {"43": 1})

    def test_byte_shape_schema_guards(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bytes"
            p.write_bytes(b"123")
            self.assertEqual(q.read_exact(p, {"bytes": 3, "sha256": hashlib.sha256(b"123").hexdigest()}), b"123")
            with self.assertRaises(ValueError):
                q.read_exact(p, {"bytes": 3, "sha256": "0" * 64})
        with self.assertRaises(ValueError):
            list(q.projected_csv(b"x,x\ny,z\n", ("x",), {"columns": 2, "rows": 1}))
        with self.assertRaises(ValueError):
            list(q.projected_csv(b"x,y\nshort\n", ("x",), {"columns": 2, "rows": 1}))
        with self.assertRaises(ValueError):
            q.aggregate([e(1, "001500", specialty="00-06")], [], [])
        owner_with_individual_ids = ",".join(q.O_FIELDS).encode() + b"\nI,sensitive,unpublished,personal,34\n"
        self.assertEqual(list(q.projected_csv(owner_with_individual_ids, q.O_FIELDS, {"columns": 5, "rows": 1})),
                         [("I", "", "", "", "")])


    def test_retained_public_aggregate_conserves_full_denominators_and_holds_release(self):
        p = q.ROOT / "research/hospice_pecos_q4_2026_bridge_aggregate.json"
        r = json.loads(p.read_text())
        self.assertEqual(r["inputs"], {"enrollments": q.ENROLLMENT, "all_owners": q.OWNERS, "public_directory": q.DIRECTORY})
        inventory = json.loads((q.ROOT / "research/azure_archive_inventory_20261126.json").read_text())
        self.assertIn(q.ENROLLMENT["sha256"], json.dumps(inventory))
        self.assertIn(q.OWNERS["sha256"], json.dumps(inventory))
        x = r["result"]
        self.assertEqual(x["directory"], {"rows": 6470, "unique_literal_ccn_state_pairs": 6470,
                                         "exact_candidates": 5561, "no_exact_candidate": 909, "with_eligible_org_role": 3019})
        self.assertEqual(sum(x["enrollments"]["bridge_disposition"].values()), 5690)
        self.assertEqual(x["enrollments"]["exact_candidate_ccn_shape"], {"lettered6": 919, "numeric6": 4642})
        self.assertEqual(x["enrollments"]["ccn_shape"]["lettered_suffix7"], 30)
        self.assertEqual(x["enrollments"]["exact_candidate_enrollment_vs_practice_state"],
                         {"enrollment_state_agrees": 5538, "enrollment_state_disagrees": 23})
        owners = x["owner_rows"]
        self.assertEqual(owners["types"], {"individual_excluded": 51954, "organization": 18763, "other_type_excluded": 0})
        self.assertEqual(sum(owners["organization_disposition"].values()), 18763)
        self.assertEqual(owners["organization_disposition"]["exact_candidate"], 18411)
        self.assertEqual(owners["organization_disposition"]["no_exact_directory_candidate"], 352)
        self.assertEqual(owners["exact_role_enrollment_vs_practice_state"], {"agree": 18274, "not_agree": 137})
        self.assertEqual(sum(owners["exact_candidate_org_role_codes"].values()), 18411)
        self.assertEqual(owners["exact_candidates_without_eligible_org_role"], 2542)
        self.assertEqual(r["reuse_review"], "pending")
        self.assertFalse(r["public_promotion"])
        self.assertFalse(r["raw_inputs_retained_by_tool"])
        self.assertEqual((r["azure_reads_or_writes"], r["published_provider_or_role_rows"]), (0, 0))
        self.assertEqual(len(q.read_exact(q.ROOT / "web/public-directory/hospice.json", q.DIRECTORY)), q.DIRECTORY["bytes"])


if __name__ == "__main__":
    unittest.main()
