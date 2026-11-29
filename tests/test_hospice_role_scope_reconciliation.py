"""Offline same-release hospice ownership scope reconciliation; aggregate only."""
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def evaluate(post, bridge, cross, inventory):
    a = post["families"]["hospice"]["owner"]
    b = bridge["result"]["owner_rows"]
    s = a["summary"]
    pins = [p for p in inventory["receipts"] if p["key"] == a["key"]]
    require(len(pins) == 1, "archive receipt uniqueness")
    pin = pins[0]
    require(a["key"] == "hospice-organizational-ownership"
            and a["status"] == "COMPLETE" and a["sha256_readback"] is True
            and a["public_promotion"] is False and bridge["public_promotion"] is False
            and a["publisher_period"] == bridge["publisher_period"]
            and a["source_sha256"] == bridge["inputs"]["all_owners"]["sha256"]
            and all(a[k] == pin[k] for k in ("source_sha256", "base_receipt_sha256", "files")),
            "source provenance or scope")
    require(s["individual_rows_retained"] == 0
            and bridge["published_provider_or_role_rows"] == 0,
            "privacy scope")
    total = s["organization_role_rows"]
    require(s["input_rows"] == bridge["inputs"]["all_owners"]["rows"]
            == total + s["excluded_individual_rows"] + s["rejected_rows"]
            and b["types"]["organization"] == pin["observations"] == total
            and b["types"]["individual_excluded"] == s["excluded_individual_rows"]
            and b["types"]["other_type_excluded"] == 0
            and s["rejected_rows"] == 0, "row reconciliation")
    archived, eligible = s["role_code_counts"], b["exact_candidate_org_role_codes"]
    require(set(eligible) <= set(archived) <= set(cross["role_code_crosswalk"]),
            "role domain mismatch")
    require(all(type(v) is int and v >= 0 for v in
                list(archived.values()) + list(eligible.values())), "invalid count")
    residual = {k: v - eligible.get(k, 0) for k, v in archived.items()}
    d = b["organization_disposition"]
    require(sum(archived.values()) == total and sum(eligible.values()) == d["exact_candidate"]
            and sum(d.values()) == total
            and all(v >= 0 for v in residual.values())
            and sum(residual.values()) == d["no_exact_directory_candidate"]
            and all(v == 0 for k, v in d.items()
                    if k not in ("exact_candidate", "no_exact_directory_candidate")),
            "scope reconciliation")
    cats = {}
    for k, v in residual.items():
        cat = cross["role_code_crosswalk"][k]
        cats[cat] = cats.get(cat, 0) + v
    return {"archive_role_rows": total, "directory_eligible_role_rows": sum(eligible.values()),
            "outside_directory_candidate_role_rows": sum(residual.values()),
            "aggregate_residual_by_code": residual, "aggregate_residual_by_category": cats,
            "canonical_merges": 0, "public_promotion": False,
            "scope": "Same source checksum; aggregate count differences, not a row-level set comparison, unique owners or current property title."}


def inputs():
    return [json.loads((ROOT / name).read_text(encoding="utf-8")) for name in (
        "postacute_archive_owner_bridge_inputs_20261129.json",
        "hospice_pecos_q4_2026_bridge_aggregate.json",
        "pecos_cross_family_role_reconciliation_20261129.json",
        "azure_archive_inventory_20261126.json")]


class HospiceRoleScopeTests(unittest.TestCase):
    def test_retained_aggregate(self):
        r = evaluate(*inputs())
        self.assertEqual((r["archive_role_rows"], r["directory_eligible_role_rows"],
                          r["outside_directory_candidate_role_rows"]), (18763, 18411, 352))
        self.assertEqual(r["aggregate_residual_by_code"],
                         {"34":63,"35":259,"36":0,"37":3,"38":2,"39":2,"43":18,"44":5})
        self.assertEqual(r["canonical_merges"], 0)

    def test_source_drift(self):
        args = inputs()
        args[1]["inputs"]["all_owners"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            evaluate(*args)

    def test_non_subset(self):
        args = inputs()
        counts = args[1]["result"]["owner_rows"]["exact_candidate_org_role_codes"]
        counts["36"] += 1
        counts["35"] -= 1
        with self.assertRaises(ValueError):
            evaluate(*args)


if __name__ == "__main__":
    print(json.dumps(evaluate(*inputs()), indent=2, sort_keys=True))
