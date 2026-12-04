"""Append four exact native QCOR candidates to the independently verified private release.

No publisher fetch, public admission, serving change or mutable pointer.
"""
import argparse
import json
import os
import tempfile
from pathlib import Path
from scripts import regulatory_blob_delivery as d
from scripts import build_qcor_four_remaining_native_candidate as candidate

PRIOR = "6df054e066b63887323e16cc70a823c0831163419a7506f03b4409f4cba38e3c"
PRIOR_RECEIPT = "705dfdedc9285012c998126e124a007124571ec3280f5008313a666748bb8595"
PRIOR_PIN = d.ROOT / "research/qcor_transplant_rhc_private_delivery_receipt_20261204.json"
NATIVE_PIN = d.ROOT / "research/qcor_four_remaining_native_pack_receipt_20261204.json"
SOURCE_COMMIT = "1bf1c73a21c9d8287625b473fc65ba42f96716b1"
RUN = 47399100914
ROWS = 5003097
SHARDS = 4037
NEW_ROWS = 6204
NEW_SHARDS = 138
CANDIDATES = {
    "cms-qcor-fqhc-factual": ("fqhc", 145272553221, 15877118427, 1295, "f91c6942cd283be5fbbb103efc6069de133845be4217e1c4352dcd94a50b27d2",
        "f85400f049079eb4d8d0be591c8e7ba06525d0317b749ac33649435ce5ed08fe", 270005, "a50de6d23001227e622ee6ef7ca504278d208360a5b6c13d9267ce5ae15b9f4c", 879, 1, 486, 485),
    "cms-qcor-xray-factual": ("xray", 145272553191, 15876362375, 1341, "bfc58c4384c17db2ffc9fee4d2b710b79f5a1ef172f4caf06b4e9fbf60983bf9",
        "63c659080f88f93ad4cc931f21b8394188d27f5f3876f476a3754e2c3c54b29b", 245831, "e6280b80e1a46b0273185ea6a7faef9e8e1bbbb7173229611e5d2db7da920a2e", 743, 10, 347, 339),
    "cms-qcor-prtf-factual": ("prtf", 145272553142, 15873724361, 1304, "396a76f32e5b116c48fa8efedf3e6a358045f60db3f5c864921f40ea7eeeafa4",
        "dd2d6ead3e58b52ffece865c327386d5bd6086d3f6f2ac148f77c8682d90ef11", 1088683, "1d4b40277e226d89102e875dbe8a4aaab5fae482620647da557b0d3cfa513407", 3467, 0, 335, 335),
    "cms-qcor-corf-factual": ("corf", 145272553121, 15873504695, 1240, "bfee768e8cd60a7ee96ca6fccabe379cf5721d7e16187dd06d37690543f7b87f",
        "70cef67aca27306b13842c104a5e0964b7ea114019aae7d7338b978ef31b89f0", 354074, "3a4c7ec71222c4508d7495063864e634f2fd7f3205d53933858ad8b93894d747", 1104, 0, 118, 118),
}

def proof(name):
    family, job, aid, size, digest, json_digest, shard_bytes, row_digest, matched, unmatched, keys, ordinals = CANDIDATES[name]
    p = d.decode(NATIVE_PIN.read_bytes())
    item = p["families"][family]
    q = item["result"]
    archive, expected = candidate.proof(family)
    manifest, rows, _, _, shards = d.thirtythree_private_specs()[name]
    d.require(p["format_version"] == 1 and p["status"] == "INDEPENDENT_NATIVE_CANDIDATE_RECEIPTS_RECONCILED_PRIVATE_ONLY"
              and p["source_commit"] == SOURCE_COMMIT and p["workflow_run"] == RUN and p["qualify_job"] == 145272384718
              and p["all_five_jobs_pass"] is p["all_four_artifact_byte_hashes_verified"] is p["log_json_byte_parity"]
                  is p["independent_original_source_field_parity"] is True
              and set(p["families"]) == set(candidate.TYPES) and p["public_promotion"] is False
              and p["source_observations"] == NEW_ROWS and p["shards"] == NEW_SHARDS
              and item["job_id"] == job
              and item["artifact"] == {"id": aid, "bytes": size, "sha256": digest, "json_sha256": json_digest,
                                        "independently_rehashed": True, "log_json_byte_parity": True}
              and d.digest(d.a.encode(q)) == json_digest
              and q["status"] == family.upper() + "_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED"
              and q["manifest_sha256"] == manifest and q["source_observations"] == q["summary"]["source_observations"] == rows
              and q["source_sha256"] == archive["source_sha256"] == expected["source"]["sha256"]
              and q["summary"]["original_projection_sha256"] == expected["projected_rows_sha256"]
              and q["summary"]["projected_rows_sha256"] == row_digest
              and q["shards"] == shards and q["shard_bytes"] == shard_bytes
              and q["projected_fields"] == list(candidate.FIELDS) and q["scope"] == candidate.SCOPE
              and q["publisher_downloads"] == q["azure_writes"] == q["retained_public_rows"] == 0
              and q["public_promotion"] is False and q["row_artifacts_uploaded"] is False,
              "exact independent native candidate receipt")
    s = q["summary"]
    d.require(set(s["field_presence"]) == set(candidate.FIELDS)
              and all(sum(v.values()) == rows for v in s["field_presence"].values())
              and sum(s["state_observations"].values()) == rows
              and s["state_observations"] == expected["reported_state_counts"]
              and s["enriched_row_kinds"] == expected["enriched_row_kinds"]
              and s["survey_type_status"] == expected["field_status"]["survey_type"]
              and all(s["field_presence"][k] == expected["field_presence"][k] for k in candidate.q.FIELDS),
              "full original source and field populations")
    association = {"iqies_registry_candidate": matched}
    if unmatched:
        association["no_iqies_candidate"] = unmatched
    d.require(s["registry_association_states"] == association
              and s["distinct_registry_candidate_ordinals"] == ordinals
              and s["distinct_source_identifiers"] == keys
              and matched + unmatched == rows, "exact historical registry candidate and unresolved populations")
    return q

def qualify_pack(root, name):
    family = CANDIDATES[name][0]
    q = proof(name)
    d.members_on_disk(root, name)
    m = d.decode((root / "manifest.json").read_bytes())
    meta = m["source"]
    d.require(meta["publication_status"] == "CANDIDATE_NOT_APPROVED"
              and meta["source_sha256"] == q["source_sha256"] and meta["fields"] == list(candidate.FIELDS)
              and meta["scope"] == candidate.SCOPE and m["summary"] == q["summary"], "exact private metadata")
    rows = []
    for key, pin in sorted(m["shards"].items()):
        part = d.decode((root / "shards" / (key + ".json")).read_bytes())
        d.require(part["key"] == key and part["state"] == pin["state"]
                  and len(part["rows"]) == pin["rows"], "bounded state chunk")
        rows.extend(part["rows"])
    rows.sort(key=lambda r: r[0])
    d.require(candidate.verify_pack(family, root, meta, rows) == q, "full trusted receipt equality")
    detail = {**q["summary"], "source_sha256": q["source_sha256"],
              "projected_fields": q["projected_fields"], "shard_bytes": q["shard_bytes"],
              "publication_status": "CANDIDATE_NOT_APPROVED", "candidate_manifest_sha256": q["manifest_sha256"],
              "candidate_build_commit": SOURCE_COMMIT, "grain": candidate.SCOPE}
    return {"manifest_sha256": q["manifest_sha256"], "source_observations": q["source_observations"],
            "shards": q["shards"], "summary": detail}

def prior_index(store):
    p = d.decode(PRIOR_PIN.read_bytes())
    d.require(p["status"] == "BLOB_DELIVERY_VERIFIED_PRIVATE_ONLY" and p["all_jobs_pass"] is True
              and p["release"] == PRIOR and p["receipt_sha256"] == PRIOR_RECEIPT and p["packs"] == 29
              and p["source_observations"] == 4996893 and p["shards"] == 3899
              and all(p[k] is True for k in ("independent_artifact_byte_rehash", "independent_prior_zip_map_equality",
                   "independent_nested_receipt_hash", "independent_receipt_shared_field_parity",
                   "independent_payload_inventory_reconciliation", "prior_twentyseven_zip_hashes_unchanged"))
              and p["public_promotion"] is False and p["publication_status"] == "CANDIDATE_NOT_APPROVED",
              "exact independently verified prior 29-pack release")
    prefix = d.PREFIX + "/" + PRIOR
    rec, h, _ = d.read_small(store, prefix + "/complete.json", PRIOR_RECEIPT)
    idx, checksum, head = d.read_small(store, prefix + "/files/index.json", PRIOR)
    d.validate_index(idx)
    files = d.records(idx, {"path": "index.json", "bytes": head["bytes"], "sha256": checksum})
    d.validate_receipt(rec, PRIOR, files)
    d.require(h == PRIOR_RECEIPT and set(idx["packs"]) == set(d.twentynine_private_specs())
              and idx["source_observations"] == 4996893 and idx["shards"] == 3899
              and len(files) == p["payload_files"] == 30 and sum(x["bytes"] for x in files) == p["payload_bytes"]
              and set(p["new_packs"]) == {d.TRANSPLANT_2567_NAME, d.RHC_2567_NAME}
              and all(idx["packs"][name]["archive"] == v for name, v in p["new_packs"].items())
              and all(idx["packs"][name]["qualification"]["manifest_sha256"] == v
                      for name, v in p["new_manifest_sha256"].items()), "prior release identity")
    return idx

def compare(old, new):
    d.validate_index(old)
    d.validate_index(new)
    d.require(set(old["packs"]) == set(d.twentynine_private_specs())
              and set(new["packs"]) == set(d.thirtythree_private_specs())
              and all(new["packs"][k] == v for k, v in old["packs"].items())
              and new["source_observations"] == old["source_observations"] + NEW_ROWS == ROWS
              and new["shards"] == old["shards"] + NEW_SHARDS == SHARDS, "exact prior 29 pack equality")

def extend(store, old, roots, stage):
    d.require(set(roots) == set(CANDIDATES), "all four qualified packs required")
    stage.mkdir(mode=0o700)
    packs = dict(old["packs"])
    for name in sorted(roots):
        p = roots[name]
        q = d.qualification(p, name)
        f = d.pack(p, name, stage / (name + ".zip"))
        packs[name] = {"archive": f, "qualification": q}
    for name, item in sorted(old["packs"].items()):
        f = item["archive"]
        d.fetch_verified(store, d.PREFIX + "/" + PRIOR + "/files/" + f["path"], f, stage / f["path"])
    idx = {**old, "packs": packs, "source_observations": ROWS, "shards": SHARDS}
    compare(old, idx)
    raw = d.a.encode(idx)
    d.require(len(raw) <= d.MAX_MANIFEST, "index size bound")
    (stage / "index.json").write_bytes(raw)
    return idx, d.digest(raw)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--publish", action="store_true")
    group.add_argument("--restore")
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    stage = "preflight"
    try:
        expected = {name: proof(name) for name in CANDIDATES}
        d.require(not args.output.exists() and not args.receipt.exists()
                  and not args.output.resolve().is_relative_to(d.ROOT)
                  and not args.receipt.resolve().is_relative_to(d.ROOT), "isolated output")
        run, commit = d.a.run_key(os.environ)
        os.umask(0o077)
        store = d.RegulatoryAzure(os.environ)
        try:
            store.private()
            old = prior_index(store)
            if args.publish:
                with tempfile.TemporaryDirectory(prefix="four-remaining-private-delivery-") as td:
                    root = Path(td)
                    roots = {}
                    for name, (family, *_) in sorted(CANDIDATES.items()):
                        stage = "exact_source_replay_" + name
                        work = root / name
                        work.mkdir(mode=0o700)
                        pack, actual = candidate.build(family, work)
                        d.require(actual == expected[name], "exact trusted candidate replay")
                        roots[name] = pack
                    stage = "prepare_immutable_append"
                    staged = root / "stage"
                    idx, release = extend(store, old, roots, staged)
                    stage = "private_archive_and_restore"
                    result = d.publish(store, staged, idx, release, args.output, run, commit)
            else:
                stage = "independent_restore"
                result = d.restore(store, args.restore, args.output)
            idx = d.decode((args.output / "regulatory-release-index.json").read_bytes())
            compare(old, idx)
            d.require(d.digest(d.a.encode(idx)) == result["release"], "restored release identity")
            result.update(prior_release=PRIOR, prior_twentynine_zip_hashes_unchanged=True,
                          new_packs={name: idx["packs"][name]["archive"] for name in sorted(CANDIDATES)},
                          new_manifest_sha256={name: q["manifest_sha256"] for name, q in expected.items()},
                          new_source_observations=NEW_ROWS, new_shards=NEW_SHARDS,
                          publication_status="CANDIDATE_NOT_APPROVED", publisher_downloads=0)
            with args.receipt.open("xb") as f:
                f.write(d.a.encode(result))
            print("QCOR_FOUR_REMAINING_PRIVATE_DELIVERY", json.dumps({k: v for k, v in result.items() if k != "receipt"}, sort_keys=True), flush=True)
        finally:
            store.close()
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-8:]]
        p.exit(1, "Four remaining private delivery stopped; " + json.dumps({"stage": stage, "type": type(exc).__name__,
               "locations": locations}) + "; no public approval or source rows emitted.\n")


if __name__ == "__main__":
    main()
