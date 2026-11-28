"""Offline aggregate-only enrollment evidence reconciliation. No Azure or source reads."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RECEIPT = ROOT / "research/pecos_ppef_corroboration_qualification_20261126.json"
INVENTORY = ROOT / "research/azure_archive_inventory_20261126.json"
FAMILIES = {
    "hospital-enrollment": "same_state_ccn",
    "snf-enrollment": "same_state_ccn",
    "hha-enrollment-organizations": "same_practice_state_ccn",
    "hospice-enrollment-organizations": "same_practice_state_ccn",
}
DISPOSITIONS = ("exact_all_keys", "exact_enrollment_id_conflict",
                "no_exact_enrollment_id", "key_shape_review")

def require(condition, message):
    if not condition:
        raise ValueError(message)

def bounds(n, *counts):
    """Sharp marginal intersection bounds, not measured joint membership."""
    require(len(counts) >= 2 and type(n) is int and n >= 0
            and all(type(x) is int and 0 <= x <= n for x in counts),
            "invalid marginal")
    return [max(0, sum(counts) - (len(counts)-1)*n), min(counts)]

def evaluate(receipt, inventory):
    require(receipt["status"] == "COMPLETE" and receipt["sha256_readback"] is True
            and receipt["public_promotion"] is False, "receipt scope")
    pins = [p for p in inventory["receipts"] if p["key"] == receipt["key"]]
    require(len(pins) == 1, "inventory receipt identity")
    pin = pins[0]
    require(pin["source_sha256"] == receipt["source_sha256"]
            and pin["base_receipt_sha256"] == receipt["base_receipt_sha256"]
            and pin["files"] == receipt["files"]
            and pin["inputs"] == receipt["publisher"]["inputs"], "receipt pin mismatch")
    for key, expected in pin["inputs"]["archives"].items():
        candidates = [p for p in inventory["receipts"] if p["key"] == key
                      and p["source_sha256"] == expected["source_sha256"]]
        require(len(candidates) == 1, "input receipt missing or ambiguous")
        p = candidates[0]
        require(p["observations"] == expected["observations"]
                and p["base_receipt_sha256"] == pin["base_receipt_sha256"]
                and any(f["path"] == "projection.sqlite3" and
                        f["sha256"] == expected["database_sha256"] for f in p["files"]),
                "input archive pin mismatch")
    s = receipt["summary"]
    require(s["canonical_merges"] == s["raw_identifiers_in_projection"] == 0,
            "unexpected identity scope")
    require(set(s["by_family"]) == set(FAMILIES), "family coverage")
    totals = {k: 0 for k in DISPOSITIONS}
    result = {}
    for family, care_state in FAMILIES.items():
        c = s["by_family"][family]
        require(all(type(v) is int and v >= 0 for v in c.values()), "invalid count")
        n = c["exact_all_keys"]
        require(sum(c.get(k, 0) for k in DISPOSITIONS) == c["rows"], "dispositions")
        for k in DISPOSITIONS:
            totals[k] += c.get(k, 0)
        for prefix in ("all_keys_care_", "all_keys_region_", "all_keys_owner_"):
            require(sum(v for k,v in c.items() if k.startswith(prefix)) == n,
                    "unreconciled marginal")
        a, b, d = (c.get("all_keys_care_"+care_state, 0),
                   c.get("all_keys_region_same", 0),
                   c.get("all_keys_owner_exact_enrollment_pac", 0))
        result[family] = {"four_key_agreement": n,
                          "care_and_registry_region_bounds": bounds(n,a,b),
                          "care_region_and_owner_role_bounds": bounds(n,a,b,d)}
    require({k:v for k,v in totals.items() if v} == s["dispositions"]
            and sum(totals.values()) == pin["observations"] == s["stored_enrollment_evidence_rows"]
            and totals["exact_all_keys"] == s["distinct_ppef_ordinals_with_all_key_agreement"],
            "overall disposition reconciliation")
    return {"source_sha256": pin["source_sha256"], "by_family": result,
            "dispositions": totals,
            **{k: [sum(v[k][i] for v in result.values()) for i in (0,1)]
               for k in ("care_and_registry_region_bounds", "care_region_and_owner_role_bounds")},
            "joint_counts_measured": False, "canonical_merges": 0,
            "scope": "Enrollment observations only; no site, property owner, current status, or purchase inference."}

def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    receipt = json.loads(RECEIPT.read_text(encoding="utf-8"))["receipt"]
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    print(json.dumps(evaluate(receipt, inventory), indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
