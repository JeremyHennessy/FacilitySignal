"""Exact selected CMS PUF contract-labor projection rehearsal.
No Azure access, private archive redistribution, row output or publication.
Supply retained exact PUF bytes; only a deterministic aggregate receipt is written.
"""
import argparse
import hashlib
import json
from collections import Counter
from datetime import date
from pathlib import Path
from build_combined import require
from scripts import qualify_hcris_measure_crosswalk as cross
from scripts.qualify_hcris_provider_period import parse_puf_identity
from scripts.qualify_hcris_three_way import documented_date

ROOT = Path(__file__).resolve().parents[1]
FIELD = "Contract Labor"
SCOPE = "Historical CMS-2540-10 adjusted specified contract personnel expense, USD; not maintenance spending or current purchasing intent"
KEYS = ("report_key", "ccn", "state", "period_begin", "period_end")

def project(pack, identity, numeric, expected):
    require(pack["form"] == "snf", "SNF cohort only")
    rows = []
    seen = set()
    counts = Counter()
    for row in pack["records"]:
        key = row["report_key"]
        require(key not in seen and key in identity and key in numeric, "exact unique report key")
        seen.add(key)
        ccn, state, start, end = identity[key]
        a, _ = documented_date(start)
        b, _ = documented_date(end)
        require(a is not None and b is not None and a <= b < date(2025, 9, 30), "report form period")
        require((ccn, state, a.isoformat(), b.isoformat()) == tuple(row[k] for k in KEYS[1:]), "exact report identity")
        value, source_state = numeric[key][FIELD]
        if value is None:
            require(source_state == "blank", "unqualified missing value")
            counts["puf_missing_archive_absent"] += 1
            amount = None
        else:
            require(source_state == "positive" and 0 < value <= 9007199254740991 and value == value.to_integral_value(), "unqualified monetary domain")
            counts["equal_positive_integer"] += 1
            amount = int(value)
        rows.append({**{k: row[k] for k in KEYS}, "contract_labor_usd": amount})
    require(len(rows) == expected["capacity_reports"], "cohort size")
    require(dict(counts) == {k: v for k, v in expected["counts"].items() if v}, "private parity receipt counts")
    rows.sort(key=lambda row: row["report_key"])
    return (json.dumps({"version": 1, "form": "snf", "scope": SCOPE, "records": rows}, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")

def _rehearse_projection(root, puf):
    scope = json.loads((root / "research/snf_contract_labor_scope_20261129.json").read_text())
    actual = scope["actual_checkpoint_20261210"]
    admission = scope["field_use_decision_20261210"]
    require(admission["projection_rehearsal_allowed"] and not admission["public_serving_allowed"], "narrow rehearsal scope")
    require(actual["status"] == "PRIVATE_JOINT_PARITY_VERIFIED_PUBLIC_ADMISSION_OPEN" and actual["exact_puf_provider_period_capacity_join"], "exact prior private parity")
    audit = json.loads((root / "research/coverage_status.json").read_text())["snf_cost_qualified_baseline"]["audit"]
    require(audit["source_sha256"] == actual["puf_sha256"] and audit["publisher"]["version"] == admission["publisher_version"] and audit["publisher"]["license"] == "https://www.usa.gov/government-works", "publisher edition and license pin")
    require(hashlib.sha256(puf).hexdigest() == actual["puf_sha256"], "PUF bytes")
    capacity = (root / "web/hcris-capacity/snf.json").read_bytes()
    require(hashlib.sha256(capacity).hexdigest() == actual["capacity_sha256"] == cross.SNF_CAPACITY_SHA, "capacity pin")
    records = cross.parse_puf(puf, audit, cross.MAPS["snf"])
    identity = parse_puf_identity(puf, audit, "snf")
    expected = {"capacity_reports": actual["counts"]["capacity_reports"], "counts": {k: v for k, v in actual["counts"].items() if k != "capacity_reports"}}
    raw = project(json.loads(capacity), identity, records, expected)
    return raw, {"status": "EXACT_PUF_PROJECTION_REHEARSAL", "source_sha256": actual["puf_sha256"], "capacity_sha256": actual["capacity_sha256"], "private_receipt_run": actual["run"], "counts": expected["counts"], "reports": expected["capacity_reports"], "projection_bytes": len(raw), "projection_sha256": hashlib.sha256(raw).hexdigest(), "individual_values_retained": False, "azure_writes": 0, "public_serving": False}

def rehearse(root, puf):
    # Historical receipt-only API/CLI remains unchanged.
    return _rehearse_projection(root, puf)[1]


def validate_delivery_bytes(raw, capacity, pin):
    """Independent byte/identity/field check for the delivery candidate or readback."""
    require(len(raw) == pin["projection_bytes"] and
            hashlib.sha256(raw).hexdigest() == pin["projection_sha256"], "exact rehearsed projection bytes")
    pack = json.loads(raw)
    require(set(pack) == {"version", "form", "scope", "records"} and
            type(pack["version"]) is int and pack["version"] == 1 and
            pack["form"] == "snf" and pack["scope"] == SCOPE, "delivery envelope")
    require(raw == (json.dumps(pack, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8"),
            "canonical projection bytes")
    require(capacity["form"] == "snf", "capacity form")
    identities = {r["report_key"]: tuple(r[k] for k in KEYS) for r in capacity["records"]}
    require(len(identities) == len(capacity["records"]) == pin["reports"], "exact capacity cohort")
    fields = set(KEYS) | {"contract_labor_usd"}
    keys = []
    counts = Counter()
    for row in pack["records"]:
        require(set(row) == fields, "delivery field allowlist")
        key = row["report_key"]
        require(type(key) is str and key in identities and tuple(row[k] for k in KEYS) == identities[key],
                "delivery report identity")
        keys.append(key)
        amount = row["contract_labor_usd"]
        require(amount is None or (type(amount) is int and 0 < amount <= 9007199254740991),
                "delivery monetary domain")
        counts["puf_missing_archive_absent" if amount is None else "equal_positive_integer"] += 1
    require(keys == sorted(identities), "delivery exact cohort/order")
    require(dict(counts) == pin["counts"], "delivery value-state counts")
    return {"reports": len(keys), "counts": dict(counts), "projection_sha256": pin["projection_sha256"],
            "projection_bytes": len(raw)}


def delivery_candidate(root, puf):
    """Return exact allowlisted bytes in memory, not a publication or storage action."""
    scope = json.loads((root / "research/snf_contract_labor_scope_20261129.json").read_text())
    policy = scope["delivery_scope_decision_20261210"]
    prior = scope["field_use_decision_20261210"]["actual_rehearsal_receipt_20261210"]
    require(policy["status"] == "SOURCE_USE_ADMITTED_NARROW_PUF_PROJECTION_DELIVERY_CANDIDATE_ONLY"
            and policy["delivery_candidate_allowed"] is True and policy["public_serving_allowed"] is False
            and policy["azure_delivery_verified"] is False and policy["native_accepted"] is False,
            "separate narrow delivery decision")
    require(policy["publisher_version"] == scope["field_use_decision_20261210"]["publisher_version"]
            and set(policy["allowlist"]) == set(KEYS) | {"contract_labor_usd"}
            and len(policy["allowlist"]) == 6 and policy["unit"] == "USD",
            "delivery scope and publisher edition")
    require(prior["artifact_independently_rehashed"] is True and prior["receipt_parsed_and_log_matched"] is True
            and all(policy[k] == prior[k] for k in ("source_sha256", "capacity_sha256", "reports",
                                                    "projection_sha256", "projection_bytes"))
            and policy["counts"] == {k: v for k, v in prior["counts"].items() if v},
            "independent rehearsal pin")
    raw, receipt = _rehearse_projection(root, puf)
    require(all(receipt[k] == policy[k] for k in ("source_sha256", "capacity_sha256", "reports",
                                                  "projection_sha256", "projection_bytes"))
            and {k: v for k, v in receipt["counts"].items() if v} == policy["counts"],
            "delivery reproduction differs from receipt")
    capacity = (root / "web/hcris-capacity/snf.json").read_bytes()
    require(hashlib.sha256(capacity).hexdigest() == policy["capacity_sha256"], "delivery capacity pin")
    validate_delivery_bytes(raw, json.loads(capacity), policy)
    return raw

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--puf", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    a = p.parse_args()
    require(not a.receipt.exists(), "receipt already exists")
    result = rehearse(ROOT, a.puf.read_bytes())
    with a.receipt.open("x", encoding="utf-8") as f:
        json.dump(result, f, sort_keys=True)
        f.write("\n")
    print("SNF_CONTRACT_LABOR_PROJECTION_REHEARSAL", json.dumps(result, sort_keys=True))

if __name__ == "__main__":
    main()
