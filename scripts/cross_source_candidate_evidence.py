"""Read-only, exact-edition cross-source evidence for authorized private research.

Provider keys are source directory records, never physical properties. Candidate
pairs retain source and edition boundaries. No publisher fetch, Azure writes,
public release or inferred identity. Default output is an aggregate receipt.
"""
import argparse
import itertools
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

# Explicit immutable archive identities; never silently substitute a newer edition.
LANES = {
    "epa-frs": ("epa-frs-institutional-corroboration", "4032a0df5e24104f17c753cea1deaadd3088c6de93b92de669712551544e780e", ("registry_id",)),
    "epa-rcra": ("epa-rcra-institutional-history", "437bd6abb6f1a3893671bbd10ad62b40a4335642f1e65a720a97443dcd33bcc6", ("program_key", "activity_location")),
    "epa-npdes": ("epa-npdes-institutional-history", "164fb8cc0d3b771cfe6e10bc716141381079614525eb1c9840b816fe2fdc3335", ("program_key", "activity_location")),
    "hrsa-awarded": ("hrsa-grants-program-cohorts", "09ed9e10d88597a5ed9de8b5dd5958df6dc1f14e9658536d5fa90912326c068c", ("source_ordinal",)),
    "hrsa-active": ("hrsa-grants-program-cohorts", "896c9252f626cd900d8abfc440cfa2da185e4b9c1520ffca96e18b5984c994b5", ("source_ordinal",)),
    "mn-boiler": ("mn-boiler-institutional-candidates", "09e9c4929103c3d7ef886afc7e418b3f1d87e0d38b76dd67a5ef328def39f6e9", ("source_ordinal",)),
    "mn-elevator": ("mn-elevator-institutional-candidates", "a2370372edea7b31d7aa53913330da130d3e3e4ebd54b737cf2a1911668b09ab", ("source_ordinal",)),
}
PROVIDER_COLUMNS = ("dataset", "provider_state", "ccn")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def native_key(lane, values):
    # NPDES uses an explicit empty activity-location sentinel in its pinned schema.
    if lane == "epa-npdes":
        require(len(values) == 2 and values[1] == "", "NPDES activity-location sentinel drift")
        checked = values[:1]
    else:
        checked = values
    require(all((type(x) is int and x > 0) or
                (isinstance(x, str) and 0 < len(x) <= 300 and not any(ord(c) < 32 for c in x))
                for x in checked), "invalid source-native candidate key")
    return json.dumps(values, ensure_ascii=True, separators=(",", ":"))


def read_pairs(db, lane, eligible, expected):
    columns = LANES[lane][2]
    actual = tuple(r[1] for r in db.execute("PRAGMA table_info(provider_candidates)"))
    require(actual == columns + PROVIDER_COLUMNS, "candidate schema drift")
    query = "SELECT " + ",".join(columns + PROVIDER_COLUMNS) + " FROM provider_candidates"
    rows = set()
    for row in db.execute(query):
        key = tuple(row[-3:])
        require(key in eligible, "candidate outside exact pinned eligible directory")
        item = (lane, native_key(lane, row[:-3]), *key)
        require(item not in rows, "duplicate candidate pair")
        rows.add(item)
        require(len(rows) <= expected, "candidate count exceeds receipt")
    require(len(rows) == expected, "candidate count mismatch")
    return rows


def summarize(pairs):
    require(len(pairs) == len(set(pairs)), "duplicate cross-source pair")
    by_lane = {k: set() for k in LANES}
    native = {k: Counter() for k in LANES}
    providers = defaultdict(set)
    for lane, key, dataset, state, ccn in pairs:
        require(lane in LANES, "unknown source lane")
        provider = (dataset, state, ccn)
        by_lane[lane].add(provider)
        native[lane][key] += 1
        providers[provider].add(lane)
    hist = Counter(len(v) for v in providers.values())
    overlaps = {"|".join((a,b)): len(by_lane[a] & by_lane[b])
                for a,b in itertools.combinations(LANES, 2)}
    result = {
        "source_editions": len(LANES), "candidate_pairs": len(pairs),
        "distinct_directory_provider_keys": len(providers),
        "provider_key_edition_count_histogram": dict(sorted(hist.items())),
        "cross_edition_provider_keys": sum(n for k,n in hist.items() if k > 1),
        "pairwise_edition_overlap": overlaps,
        "by_edition": {k: {"candidate_pairs": sum(native[k].values()),
                          "source_native_keys_with_candidates": len(native[k]),
                          "ambiguous_source_native_keys": sum(v > 1 for v in native[k].values()),
                          "distinct_directory_provider_keys": len(by_lane[k])} for k in LANES},
        "confirmed_property_links": 0, "confirmed_equipment_links": 0,
        "confirmed_grant_recipients": 0, "canonical_merges": 0,
        "additional_publisher_observations": 0, "publisher_downloads": 0,
        "azure_writes": 0, "public_promotion": False,
        "scope": "Exact shared directory-record candidates only. Edition overlap is not independent corroboration, a unique facility count, current compliance, or ownership. HRSA cohorts may overlap."
    }
    require(sum(x["candidate_pairs"] for x in result["by_edition"].values()) == len(pairs),
            "pair totals mismatch")
    require(sum(hist.values()) == len(providers) and
            sum(k*n for k,n in hist.items()) == sum(len(v) for v in by_lane.values()),
            "directory overlap mismatch")
    return result


def exact_profile(pairs, provider):
    require(len(provider) == 3 and re.fullmatch(r"[A-Za-z0-9]{6}", provider[2]) is not None,
            "exact directory dataset/state/CCN required")
    return [{"edition": row[0], "source_native_key": json.loads(row[1]),
             "source_sha256": LANES[row[0]][1], "relationship": "unconfirmed_candidate"}
            for row in sorted(pairs) if row[2:] == tuple(provider)]


def restore(store, root, ledger):
    import azure_national_archive as archive
    from build_combined import readonly, sha
    from scripts import audit_azure_archive_inventory as inv, azure_verified_extension as ext
    from scripts import azure_source_archive as storage
    from scripts import archive_epa_frs_institutional as frs
    from scripts import archive_epa_institutional_programs as programs
    from scripts import archive_hrsa_grant_cohorts as hrsa
    from scripts import archive_mn_institutional_equipment as mn

    inv.totals(ledger)
    index, directory_pins, _ = frs.load_directory()
    eligible = {tuple(key) for keys in index.values() for key in keys}
    national = ext.national_manifest(store)
    result = set()
    receipts = {}
    for lane, (key, digest, _) in LANES.items():
        pins = [p for p in ledger["receipts"] if p["key"] == key and p["source_sha256"] == digest]
        require(len(pins) == 1, "exact archive edition missing")
        pin = pins[0]
        prefix = storage.prefix_for(key, digest)
        rec, receipt_sha, head = ext.read_small(store, prefix + "/complete.json")
        inv.source_matches(rec, pin, national)
        identity = rec["publisher"]["identity"]
        require(identity["directory_pins"] == directory_pins, "directory edition drift")
        if lane.startswith("hrsa-"):
            require(identity["cohort"] == lane[5:], "HRSA cohort identity drift")
        if lane.startswith("mn-"):
            require(identity["source"] == lane, "MN source identity drift")
        if lane in ("epa-rcra", "epa-npdes"):
            require(identity["program"] == lane[4:], "EPA program identity drift")
        directory = root / lane
        directory.mkdir(mode=0o700)
        require({f["path"] for f in pin["files"]} == {"projection.sqlite3", "audit.json"},
                "unexpected archive payload scope")
        for f in pin["files"]:
            ext.fetch_verified(store, rec["payload_prefix"] + "/" + f["path"], f, directory / f["path"])
        dbpath = directory / "projection.sqlite3"
        audit = json.loads((directory / "audit.json").read_text())
        require(audit["publisher"] == rec["publisher"] and audit["summary"] == rec["summary"] and
                audit["projection_sha256"] == sha(dbpath), "restored archive audit mismatch")
        summary = rec["summary"]
        if lane == "epa-frs":
            frs.recover(dbpath, summary)
        elif lane.startswith("epa-"):
            programs.recover(lane[4:], dbpath, summary)
        elif lane.startswith("hrsa-"):
            hrsa.recover(dbpath, summary)
        else:
            mn.recover(lane, dbpath, summary)
        with closing(readonly(dbpath)) as db:
            rows = read_pairs(db, lane, eligible, summary["candidate_pair_rows"])
        result.update(rows)
        receipts[lane] = {"archive_key": key, "source_sha256": digest,
                          "completion_receipt_sha256": receipt_sha,
                          "candidate_pairs": len(rows), "checksum_files": 2}
        require(ext.read_small(store, prefix + "/complete.json", receipt_sha)[2] == head,
                "archive receipt changed")
    ext.unchanged(store, national)
    return result, receipts, eligible


def main():
    import azure_national_archive as archive
    from scripts import audit_azure_archive_inventory as inv
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--provider", nargs=3, metavar=("DATASET", "STATE", "CCN"))
    args = parser.parse_args()
    require(not args.receipt.exists() and not args.receipt.is_symlink(), "receipt exists")
    # No provider-specific artifact in CI; only an explicitly authorized local query.
    require(not args.provider or os.environ.get("GITHUB_ACTIONS") != "true", "CI provider query forbidden")
    if args.provider:
        repository = Path(__file__).resolve().parents[1]
        require(not args.receipt.resolve().is_relative_to(repository), "private provider output must be outside repository")
    os.umask(0o077)
    archive.run_key(os.environ)
    store = inv.ReadOnlyAzure(os.environ)
    try:
        with tempfile.TemporaryDirectory(prefix="facilitysignal-cross-source-") as tmp:
            pairs, receipts, eligible = restore(store, Path(tmp), json.loads(inv.LEDGER.read_text()))
        result = {"status": "PASS", **summarize(pairs), "source_receipts": receipts,
                  "checksum_files": sum(x["checksum_files"] for x in receipts.values())}
        if args.provider:
            require(tuple(args.provider) in eligible, "provider outside exact pinned eligible directory")
            result = {"status": "PASS", "provider_key": args.provider,
                      "candidate_evidence": exact_profile(pairs, args.provider),
                      "source_receipts": receipts, "public_promotion": False}
        with args.receipt.open("xb") as f:
            f.write(archive.encode(result))
        print("FACILITYSIGNAL_CROSS_SOURCE_PRIVATE_PROFILE_WRITTEN" if args.provider
              else "FACILITYSIGNAL_CROSS_SOURCE_AGGREGATE_VERIFIED " + json.dumps(result, sort_keys=True))
    finally:
        store.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FACILITYSIGNAL_CROSS_SOURCE_FAILED", type(exc).__name__, flush=True)
        raise SystemExit(1) from None
