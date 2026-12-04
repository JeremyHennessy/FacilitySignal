"""Read-only native factual candidates for four independently archived QCOR families.
Historical exact same-state iQIES candidates only; no identifier conversion,
physical property inference, publisher downloads, public row artifacts or writes.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require, sha
from scripts import archive_qcor_four_remaining_fields as archive
from scripts import build_cms_certification_regulatory as cert
from scripts import regulatory_blob_delivery as delivery
from scripts import qualify_qcor_opo_linkage as registry_proof
from scripts.qualify_cms_public_notice_linkage import RegistryLookup, CERT_PIN
from scripts import enrich_qcor_hospice as prefix_reference

ROOT = archive.ROOT
q = archive.q
FIELDS = q.FIELDS + ("registry_association_state", "registry_candidate_ordinal")
RECEIPT = ROOT / "research/qcor_four_remaining_private_archive_receipt_20261204.json"
TYPES = {
    "fqhc": ("Federally Qualified Health Center", "15"),
    "xray": ("Portable X-Ray Supplier", "5"),
    "prtf": ("Psychiatric Residential Treatment Facility", "4"),
    "corf": ("Comprehensive Outpatient Rehabilitation Facility", "10"),
}
PINS = {
    "fqhc": ("9046ca9a162e590bf4d69533f3f716c080cb7c9213be85cd42bac0af9a8049c8", 145183017542, 145187327671, 15861555132, 15862091507),
    "xray": ("25bc904748a19a525208a585a707b8d3e738201c94cd54310110393e98428432", 145183017413, 145187327631, 15860109916, 15860703097),
    "prtf": ("b375ce8978247ca96b83fa728cb3fece913910ba2931f49958d58f12d01b4d0e", 145183017533, 145187327556, 15861681641, 15860862723),
    "corf": ("ef54103d990fd53633789ff5c5b0acda96e21b10173591f795e37d7ceaf31feb", 145183017625, 145187327699, 15861056247, 15859344812),
}
STATES = {"unqualified_reported_state", "conflicting_source_states", "unqualified_source_prefix",
          "source_prefix_state_conflict", "qies_namespace_collision", "no_iqies_candidate",
          "registry_state_mismatch", "registry_type_mismatch", "registry_directory_context_conflict",
          "iqies_registry_candidate"}
MAX_ROWS = 20000
MAX_SHARD = 16 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
SCOPE = ("Historical source observations and exact same-state, documented type and identifier "
         "iQIES registry candidates only. Keep original source identifiers and unmatched occurrences. "
         "No physical property, operational status, survey authority, current compliance or correction inference. "
         "Public reuse separately qualified.")

def proof(family):
    p = json.loads(RECEIPT.read_bytes())
    require(p["format_version"] == 1 and p["status"] == "INDEPENDENT_ARTIFACT_RECONCILED_PRIVATE_ONLY"
            and p["source_commit"] == "45f1ffe20798cb722097f0a51c02159c35405d0b"
            and p["workflow_run"] == 47373632352 and p["qualify_job"] == 145182851499
            and p["all_nine_jobs_pass"] is p["all_eight_artifact_byte_hashes_verified"] is
                p["independent_nested_receipt_parity"] is True
            and p["public_promotion"] is False and set(p["families"]) == set(TYPES),
            "exact independent source archive receipt")
    f = p["families"][family]
    digest, aj, rj, aid, rid = PINS[family]
    expected = archive.proof(family)
    require(f["receipt_sha256"] == digest and f["archive_job"] == aj and f["readback_job"] == rj
            and f["archive_artifact"]["id"] == aid and f["readback_artifact"]["id"] == rid
            and f["source_sha256"] == expected["source"]["sha256"]
            and f["projected_rows_sha256"] == expected["projected_rows_sha256"]
            and f["reduced_rows_sha256"] == expected["reduced_rows_sha256"]
            and f["source_observations"] == expected["source_observations"]
            and f["prior_reduced_observations"] == expected["historical_archive"]["source_observations"]
            and f["exact_reduced_tuple_multiset_overlap"] == f["prior_reduced_observations"]
            and f["new_only_tuple_occurrences"] == f["source_observations"] - f["prior_reduced_observations"]
            and f["prior_only_tuple_occurrences"] == 0
            and f["archive_publisher_downloads"] == 1 and f["readback_publisher_downloads"] == 0
            and f["independent_sqlite_reconciliation"] is True, "family pin parity")
    return f, expected

def type_code(family):
    label, code = TYPES[family]
    d = registry_proof.read_pinned_json(registry_proof.DICTIONARY, registry_proof.DICT_BLOB)
    c = registry_proof.read_pinned_json(registry_proof.CROSSWALK, registry_proof.CROSSWALK_BLOB)
    fields = [x for x in c["fields"] if x["field"] == "prvdr_type_id"]
    matches = [x for x in d["mapping_sheets"]["M1"]["entries"] if x["label"] == label]
    require(d["source"]["sha256"] == "bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
            and c["source_dictionary_blob"] == registry_proof.DICT_BLOB and c["source_release"] == "2026 Q3"
            and len(fields) == len(matches) == 1 and fields[0]["mapping_reference"] == "M1"
            and matches[0]["code"] == code, "documented historical registry type")
    return code

def classify(family, ident, st, status, contexts, lookup, prefixes):
    require(archive.identifier_ok(family, ident), "exact source identifier namespace")
    if status != "qualified_postal_code" or q.state(st) != (st, status):
        return "unqualified_reported_state", None
    if len(contexts[ident]) != 1:
        return "conflicting_source_states", None
    if ident[:2] not in prefixes:
        return "unqualified_source_prefix", None
    if prefixes[ident[:2]] != st:
        return "source_prefix_state_conflict", None
    if lookup.get("qies", ident) is not None:
        return "qies_namespace_collision", None
    item = lookup.get("iqies", ident)
    if item is None:
        return "no_iqies_candidate", None
    row = item["record"]
    if row[1] != st:
        return "registry_state_mismatch", None
    if not isinstance(row[2], str) or not row[2].isdigit() or str(int(row[2])) != TYPES[family][1]:
        return "registry_type_mismatch", None
    if item["directory_candidates"]:
        return "registry_directory_context_conflict", None
    require(type(row[0]) is int and 0 < row[0] <= cert.SOURCES["iqies"][1] + 1,
            "exact historical registry ordinal")
    return "iqies_registry_candidate", row[0]

def project(family, source, lookup, prefixes):
    contexts = defaultdict(set)
    for ordinal, r in enumerate(source, 2):
        require(len(r) == len(q.FIELDS) and r[0] == ordinal and archive.identifier_ok(family, r[1]),
                "source ordinal and exact identifier")
        # These pinned four editions all have qualified reported jurisdictions.
        # A later edition with unresolved jurisdiction needs explicit shard policy.
        require(r[5] == "qualified_postal_code" and q.state(r[4]) == (r[4], r[5]),
                "qualified jurisdiction in pinned edition")
        contexts[r[1]].add(r[4])
    cache, rows = {}, []
    for r in source:
        k = (r[1], r[4], r[5])
        if k not in cache:
            cache[k] = classify(family, *k, contexts, lookup, prefixes)
        rows.append(list(r) + list(cache[k]))
    return rows

def summarize(family, rows, expected):
    require(len(rows) == expected, "full source population")
    states, kinds, surveys, associations = Counter(), Counter(), Counter(), Counter()
    presence = {k: Counter() for k in FIELDS}
    keys, matched = set(), set()
    digest = hashlib.sha256()
    for ordinal, r in enumerate(rows, 2):
        require(len(r) == len(FIELDS) and r[0] == ordinal and archive.identifier_ok(family, r[1])
                and r[5] == "qualified_postal_code" and q.state(r[4]) == (r[4], r[5]), "source identity")
        state, candidate = r[13:]
        require(state in STATES and (candidate is not None) == (state == "iqies_registry_candidate")
                and (candidate is None or type(candidate) is int and 0 < candidate <= cert.SOURCES["iqies"][1] + 1),
                "association state and ordinal")
        states[r[4]] += 1
        kinds[r[12]] += 1
        surveys[r[7]] += 1
        associations[state] += 1
        keys.add(r[1])
        if candidate is not None:
            matched.add(candidate)
        for k, v in zip(FIELDS, r):
            presence[k]["null" if v is None else "retained"] += 1
        digest.update(q.encoded(r) + b"\n")
    require(all(sum(v.values()) == expected for v in [states, kinds, surveys, associations, *presence.values()]),
            "all field populations")
    return {"source_observations": expected, "state_observations": dict(sorted(states.items())),
            "enriched_row_kinds": dict(sorted(kinds.items())), "survey_type_status": dict(sorted(surveys.items())),
            "registry_association_states": dict(sorted(associations.items())),
            "distinct_source_identifiers": len(keys), "distinct_registry_candidate_ordinals": len(matched),
            "field_presence": {k: dict(sorted(v.items())) for k, v in presence.items()},
            "projected_rows_sha256": digest.hexdigest(),
            "original_projection_sha256": archive.row_digest([r[:len(q.FIELDS)] for r in rows])}

def chunks(rows):
    states = defaultdict(list)
    for row in rows:
        states[row[4]].append(row)
    for st, rs in sorted(states.items()):
        for i in range(0, len(rs), MAX_ROWS):
            yield f"{st}-{i // MAX_ROWS:03d}", st, rs[i:i + MAX_ROWS]

def write_pack(family, root, meta, rows):
    require(not root.exists() and not root.is_symlink(), "fresh private pack")
    root.mkdir(mode=0o700)
    (root / "shards").mkdir(mode=0o700)
    m = {"format_version": 1, "source": meta, "summary": summarize(family, rows, len(rows)), "shards": {}}
    total = 0
    for key, st, part in chunks(rows):
        raw = a.encode({"format_version": 1, "source_sha256": meta["source_sha256"],
                        "key": key, "state": st, "rows": part})
        require(0 < len(raw) <= MAX_SHARD, "shard bound")
        total += len(raw)
        (root / "shards" / (key + ".json")).write_bytes(raw)
        m["shards"][key] = {"state": st, "rows": len(part), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}
    require(total <= MAX_TOTAL, "pack bound")
    (root / "manifest.json").write_bytes(a.encode(m))

def verify_pack(family, root, meta, rows):
    require(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()} == {"manifest.json", "shards"},
            "exact pack inventory")
    mp, sd = root / "manifest.json", root / "shards"
    require(mp.is_file() and not mp.is_symlink() and 0 < mp.stat().st_size <= 1024 * 1024
            and sd.is_dir() and not sd.is_symlink(), "manifest and shard paths")
    m = delivery.decode(mp.read_bytes())
    expected = {key: (st, part) for key, st, part in chunks(rows)}
    summary = summarize(family, rows, len(rows))
    require(set(m) == {"format_version", "source", "summary", "shards"} and m["format_version"] == 1
            and m["source"] == meta and m["summary"] == summary
            and set(m["shards"]) == set(expected) and {p.name for p in sd.iterdir()} == {k + ".json" for k in expected},
            "exact shard membership and summary")
    restored, total = [], 0
    for key, (st, part) in sorted(expected.items()):
        path = sd / (key + ".json")
        pin = m["shards"][key]
        require(path.is_file() and not path.is_symlink() and set(pin) == {"state", "rows", "bytes", "sha256"}
                and pin["state"] == st and pin["rows"] == len(part) and 0 < path.stat().st_size == pin["bytes"] <= MAX_SHARD
                and sha(path) == pin["sha256"], "exact shard identity")
        doc = delivery.decode(path.read_bytes())
        require(doc == {"format_version": 1, "source_sha256": meta["source_sha256"], "key": key, "state": st, "rows": part},
                "every source field and association")
        restored.extend(doc["rows"])
        total += pin["bytes"]
    restored.sort(key=lambda r: r[0])
    require(total <= MAX_TOTAL and restored == rows and summarize(family, restored, len(rows)) == summary,
            "full ordinal roundtrip")
    return {"status": family.upper() + "_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED", "source_sha256": meta["source_sha256"],
            "manifest_sha256": sha(mp), "source_observations": len(rows), "shards": len(expected), "shard_bytes": total,
            "summary": summary, "projected_fields": list(FIELDS), "publisher_downloads": 0, "azure_writes": 0,
            "retained_public_rows": 0, "row_artifacts_uploaded": False, "public_promotion": False, "scope": SCOPE}

def build(family, root):
    pin, expected = proof(family)
    code = type_code(family)
    a.run_key(os.environ)
    os.umask(0o077)
    store = archive.storage.SourceAzure(os.environ)
    try:
        national = archive.storage.national_manifest(store)
        prior = archive.old_rows(family, root)
        rec = archive.independent(store, national, root, family, expected, prior)
        require(hashlib.sha256(a.encode(rec)).hexdigest() == pin["receipt_sha256"]
                and rec["total_bytes"] == pin["private_payload_bytes"]
                and rec["summary"]["historical_reduced_comparison"]["exact_reduced_tuple_multiset_overlap"] ==
                    pin["exact_reduced_tuple_multiset_overlap"]
                and rec["summary"]["historical_reduced_comparison"]["new_only_tuple_occurrences"] ==
                    pin["new_only_tuple_occurrences"], "exact independently pinned source archive")
        source = archive.read(root / "restored.sqlite3")
        lookup = RegistryLookup(pack=root / "prior-delivery/web/cms-certification")
        m = lookup.manifest["sources"]["iqies"]
        require(m["source_sha256"] == cert.SOURCES["iqies"][0] and m["period"] == cert.PERIOD
                and m["field_mapping"]["provider_type"] == "prvdr_type_id", "exact historical registry")
        rows = project(family, source, lookup, prefix_reference.codes())
        n = expected["source_observations"]
        s = summarize(family, rows, n)
        require(s["original_projection_sha256"] == expected["projected_rows_sha256"]
                and s["distinct_source_identifiers"] == expected["distinct_provider_keys"]
                and s["state_observations"] == expected["reported_state_counts"]
                and s["enriched_row_kinds"] == expected["enriched_row_kinds"]
                and s["survey_type_status"] == expected["field_status"]["survey_type"]
                and all(s["field_presence"][k] == expected["field_presence"][k] for k in q.FIELDS),
                "source and field parity")
        meta = {"source_id": expected["source_id"], "source_sha256": expected["source"]["sha256"],
                "report_url": expected["source"]["report_url"], "fields": list(FIELDS), "source_observations": n,
                "source_date_min": expected["survey_date_min"], "source_date_max": expected["survey_date_max"],
                "private_archive_receipt_sha256": pin["receipt_sha256"],
                "source_projection_sha256": expected["projected_rows_sha256"],
                "certification_period": cert.PERIOD, "certification_manifest_sha256": CERT_PIN,
                "registry_type": code, "publication_status": "CANDIDATE_NOT_APPROVED", "scope": SCOPE}
        pack = root / "native-candidate"
        write_pack(family, pack, meta, rows)
        result = verify_pack(family, pack, meta, rows)
        archive.ext.unchanged(store, national)
        return pack, result
    finally:
        store.close()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--family", choices=sorted(TYPES), required=True)
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT), "fresh isolated receipt")
        with tempfile.TemporaryDirectory(prefix="qcor-four-native-") as td:
            _, result = build(args.family, Path(td))
        with args.receipt.open("xb") as f:
            f.write(a.encode(result))
        print("FACILITYSIGNAL_FOUR_QCOR_NATIVE_CANDIDATE", json.dumps(result, sort_keys=True), flush=True)
    except Exception as exc:
        import traceback
        loc = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
               for f in traceback.extract_tb(exc.__traceback__)[-6:]]
        p.exit(1, "Native factual candidate stopped; " + json.dumps({"type": type(exc).__name__, "locations": loc})
               + "; no source rows emitted.\n")

if __name__ == "__main__":
    main()
