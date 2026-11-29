"""Reconcile retained postacute ownership/enrollment receipts offline.

Only aggregate evidence; no network, raw identifiers, canonical links or
property-title claims. Enrollment rows have unique source enrollment IDs.
"""
import json
from scripts import reconcile_enrollment_evidence as parent

INPUT = parent.ROOT / "research/postacute_archive_owner_bridge_inputs_20261129.json"

def evaluate(inputs, corroboration, inventory):
    parent.evaluate(corroboration, inventory)
    req = parent.require
    req(set(inputs["families"]) == {"hha", "hospice"}, "family coverage")
    result = {}
    for family, pair in inputs["families"].items():
        e, o = pair["enrollment"], pair["owner"]
        es, os = e["summary"], o["summary"]
        key = family + "-enrollment-organizations"
        owner_key = family + "-organizational-ownership"
        for rec, expected_key, expected_count in (
            (e, key, es["stored_rows"]),
            (o, owner_key, os["organization_role_rows"]),
        ):
            pins = [p for p in inventory["receipts"] if p["key"] == expected_key]
            req(len(pins) == 1, "archive identity")
            pin = pins[0]
            req(rec["key"] == expected_key and rec["status"] == "COMPLETE"
                and rec["sha256_readback"] is True and rec["public_promotion"] is False
                and rec["publisher_period"] == "2026-10-01/2026-12-31"
                and pin["observations"] == expected_count
                and all(rec[k] == pin[k] for k in ("source_sha256", "base_receipt_sha256", "files"))
                and rec["base_receipt_sha256"] == corroboration["base_receipt_sha256"],
                "receipt provenance mismatch")
        req(es["reference_db_sha256"]["owner"] ==
            next(f["sha256"] for f in o["files"] if f["path"] == "projection.sqlite3"),
            "wrong owner reference")
        req(es["individual_or_unmatched_identifiers_retained"] ==
            es["names_addresses_contacts_retained"] == os["individual_rows_retained"] == 0,
            "privacy scope")
        req(os["input_rows"] == os["organization_role_rows"] +
            os["excluded_individual_rows"] + os["rejected_rows"], "owner row reconciliation")
        req(sum(os["role_code_counts"].values()) == os["organization_role_rows"],
            "owner role reconciliation")
        req(es["input_rows"] == es["stored_rows"] + es.get("missing_or_invalid_npi", 0)
            + es.get("not_in_type2_reference", 0), "enrollment row reconciliation")
        c = corroboration["summary"]["by_family"][key]
        req(c["rows"] == es["stored_rows"], "PPEF input count")
        n = c["exact_all_keys"]
        lost = c["rows"] - n
        # Same archived enrollment rows; later summary counts only exact
        # four-key agreements. Reconcile every state against its earlier marginal.
        residuals = {}
        for prefix in ("care_compare_", "nppes_region_", "owner_"):
            later = {"care_compare_":"care_", "nppes_region_":"region_", "owner_":"owner_"}[prefix]
            earlier = {k[len(prefix):]: v for k,v in es.items() if k.startswith(prefix)}
            after = {k[len("all_keys_"+later):]:v for k,v in c.items()
                     if k.startswith("all_keys_"+later)}
            req(set(after) <= set(earlier), "candidate state drift")
            delta = {k:v-after.get(k,0) for k,v in earlier.items()}
            req(sum(earlier.values()) == c["rows"] and all(type(v) is int and v >= 0 for v in delta.values())
                and sum(delta.values()) == lost, "subset reconciliation")
            residuals[prefix.rstrip("_")] = delta
        matched = es["owner_exact_enrollment_pac"]
        exact = c["all_keys_owner_exact_enrollment_pac"]
        owner_ids = os["distinct_enrollment_ids"]
        req(0 <= exact <= matched <= min(owner_ids, es["stored_rows"]) <= os["organization_role_rows"],
            "owner identity cardinality")
        result[family] = {
            "source_enrollments": es["input_rows"],
            "institutional_enrollments": es["stored_rows"],
            "exact_four_key_enrollments": n,
            "owner_distinct_enrollment_ids": owner_ids,
            "enrollment_ids_with_exact_owner_pair": matched,
            "enrollment_ids_with_exact_owner_pair_and_four_key_agreement": exact,
            "owner_ids_without_exact_pair_in_institutional_projection": owner_ids-matched,
            "owner_ids_without_both_exact_pair_and_four_key_agreement": owner_ids-exact,
            "non_four_key_marginals": residuals,
        }
    return {"families":result, "canonical_merges":0, "new_azure_reads":0,
            "scope":"Distinct source enrollment IDs within each family, not unique owners or sites. Role-row intersection unmeasured; no current control or title inference."}

def main():
    inputs = json.loads(INPUT.read_text(encoding="utf-8"))
    receipt = json.loads(parent.RECEIPT.read_text(encoding="utf-8"))["receipt"]
    inventory = json.loads(parent.INVENTORY.read_text(encoding="utf-8"))
    print(json.dumps(evaluate(inputs, receipt, inventory), indent=2, sort_keys=True))

if __name__ == "__main__":
    main()
