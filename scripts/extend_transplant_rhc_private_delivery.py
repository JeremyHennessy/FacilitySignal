"""Append exact transplant/RHC native candidates to the verified private release.

No publisher fetch, public admission, serving change or mutable pointer.
"""
import argparse
import json
import os
import tempfile
from pathlib import Path

from scripts import regulatory_blob_delivery as d
from scripts import build_qcor_transplant_rhc_native_candidate as candidate

PRIOR = "6ce02585f36301f67c734c3649e5516acb7e54a147097fe02476b72f2e591b24"
PRIOR_RECEIPT = "479eac0bd832106805c6bdac6a82a05ce6bea891504d4427753f3833aa62da29"
PRIOR_PIN = d.ROOT / "research/qcor_icf_asc_private_delivery_receipt_20261204.json"
SOURCE_COMMIT = "31523d7acb99eec1fc1fb553143c687aa9b19797"
RUN = 47354873802
ROWS = 4996893
SHARDS = 3899
NEW_ROWS = 23115
NEW_SHARDS = 91
CANDIDATES = {
    d.TRANSPLANT_2567_NAME: ("transplant", 145116738529, 15851566386, 1422,
        "a1295b169c78b15f934fb6f686808899949713a8e7a60c4c7495ac37a952af5a",
        "c2d764207c75fc502c3910256b09d04efcb872cc65ee8c6f43feeb665db64f72",
        2154970, "c21ad46904007c25392670941a04f0ed1ff493c855deb2d162e8a47d3b683ccd"),
    d.RHC_2567_NAME: ("rhc", 145116738608, 15853280297, 1387,
        "2e655309e19902f4a06dc29f4ba192753b9674c612c0df81492b18f626f88df0",
        "c2a3947e90cc36413e5e26b8dc9ac32fd68dac2eac6ee8436199a5347af90e39",
        5124192, "b83b36600901b6015ed866f7e29faa993bef75fc1d5c02c59cb0b29965d6b0fa"),
}


def proof(name):
    family, job, aid, size, digest, json_digest, shard_bytes, row_digest = CANDIDATES[name]
    p = d.decode((d.ROOT / "research" / ("qcor_" + family + "_native_pack_receipt_20261204.json")).read_bytes())
    q = p["result"]
    archive, expected = candidate.proof(family)
    manifest, rows, _, _, shards = d.twentynine_private_specs()[name]
    d.require(p["format_version"] == 1 and p["source_commit"] == SOURCE_COMMIT
              and p["workflow_run"] == RUN and p["job_id"] == job
              and p["artifact"] == {"id": aid, "bytes": size, "sha256": digest,
                                    "json_sha256": json_digest, "independently_rehashed": True}
              and d.digest(d.a.encode(q)) == json_digest
              and q["status"] == family.upper() + "_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED"
              and q["manifest_sha256"] == manifest
              and q["source_observations"] == q["summary"]["source_observations"] == rows
              and q["source_sha256"] == archive["source_sha256"] == expected["source"]["sha256"]
              and q["summary"]["original_projection_sha256"] == expected["projected_rows_sha256"]
              and q["summary"]["projected_rows_sha256"] == row_digest
              and q["shards"] == shards and q["shard_bytes"] == shard_bytes
              and q["projected_fields"] == list(candidate.FIELDS) and q["scope"] == candidate.SCOPES[family]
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
    states = ({"transplant_program_crosswalk_required": 6634} if family == "transplant"
              else {"iqies_rhc_registry_candidate": 16109, "no_iqies_candidate": 372})
    d.require(s["registry_association_states"] == states
              and s["distinct_registry_candidate_ordinals"] == (0 if family == "transplant" else 3222)
              and s["distinct_source_identifiers"] == (263 if family == "transplant" else 3284),
              "exact registry candidate and unresolved populations")
    return q


def qualify_pack(root, name):
    family = CANDIDATES[name][0]
    q = proof(name)
    d.members_on_disk(root, name)
    m = d.decode((root / "manifest.json").read_bytes())
    meta = m["source"]
    d.require(meta["publication_status"] == "CANDIDATE_NOT_APPROVED"
              and meta["source_sha256"] == q["source_sha256"] and meta["fields"] == list(candidate.FIELDS)
              and meta["scope"] == candidate.SCOPES[family] and m["summary"] == q["summary"],
              "exact private metadata")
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
              "publication_status": "CANDIDATE_NOT_APPROVED",
              "candidate_manifest_sha256": q["manifest_sha256"],
              "candidate_build_commit": SOURCE_COMMIT, "grain": candidate.SCOPES[family]}
    return {"manifest_sha256": q["manifest_sha256"], "source_observations": q["source_observations"],
            "shards": q["shards"], "summary": detail}


def prior_index(store):
    p = d.decode(PRIOR_PIN.read_bytes())
    d.require(p["status"] == "BLOB_DELIVERY_VERIFIED_PRIVATE_ONLY" and p["all_jobs_pass"] is True
              and p["release"] == PRIOR and p["receipt_sha256"] == PRIOR_RECEIPT and p["packs"] == 27
              and p["source_observations"] == 4973778 and p["shards"] == 3808
              and all(p[k] is True for k in ("independent_artifact_byte_rehash", "independent_prior_zip_map_equality",
                   "independent_nested_receipt_hash", "independent_receipt_shared_field_parity",
                   "independent_payload_inventory_reconciliation", "prior_twentyfive_zip_hashes_unchanged"))
              and p["public_promotion"] is False and p["publication_status"] == "CANDIDATE_NOT_APPROVED",
              "exact independently verified prior 27-pack release")
    prefix = d.PREFIX + "/" + PRIOR
    rec, h, _ = d.read_small(store, prefix + "/complete.json", PRIOR_RECEIPT)
    idx, checksum, head = d.read_small(store, prefix + "/files/index.json", PRIOR)
    d.validate_index(idx)
    files = d.records(idx, {"path": "index.json", "bytes": head["bytes"], "sha256": checksum})
    d.validate_receipt(rec, PRIOR, files)
    d.require(h == PRIOR_RECEIPT and set(idx["packs"]) == set(d.twentyseven_private_specs())
              and idx["source_observations"] == 4973778 and idx["shards"] == 3808
              and len(files) == p["payload_files"] == 28 and sum(x["bytes"] for x in files) == p["payload_bytes"]
              and set(p["new_packs"]) == {d.ICF_2567_NAME, d.ASC_2567_NAME}
              and all(idx["packs"][name]["archive"] == v for name, v in p["new_packs"].items())
              and all(idx["packs"][name]["qualification"]["manifest_sha256"] == v
                      for name, v in p["new_manifest_sha256"].items()), "prior release identity")
    return idx


def compare(old, new):
    d.validate_index(old)
    d.validate_index(new)
    d.require(set(old["packs"]) == set(d.twentyseven_private_specs())
              and set(new["packs"]) == set(d.twentynine_private_specs())
              and all(new["packs"][k] == v for k, v in old["packs"].items())
              and new["source_observations"] == old["source_observations"] + NEW_ROWS == ROWS
              and new["shards"] == old["shards"] + NEW_SHARDS == SHARDS, "exact prior 27 pack equality")


def extend(store, old, roots, stage):
    d.require(set(roots) == set(CANDIDATES), "both qualified packs required")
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
                with tempfile.TemporaryDirectory(prefix="transplant-rhc-private-delivery-") as td:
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
            result.update(prior_release=PRIOR, prior_twentyseven_zip_hashes_unchanged=True,
                          new_packs={name: idx["packs"][name]["archive"] for name in sorted(CANDIDATES)},
                          new_manifest_sha256={name: q["manifest_sha256"] for name, q in expected.items()},
                          new_source_observations=NEW_ROWS, new_shards=NEW_SHARDS,
                          publication_status="CANDIDATE_NOT_APPROVED", publisher_downloads=0)
            with args.receipt.open("xb") as f:
                f.write(d.a.encode(result))
            print("QCOR_TRANSPLANT_RHC_PRIVATE_DELIVERY", json.dumps({k: v for k, v in result.items() if k != "receipt"}, sort_keys=True), flush=True)
        finally:
            store.close()
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-8:]]
        p.exit(1, "Transplant/RHC private delivery stopped; " + json.dumps({"stage": stage, "type": type(exc).__name__,
               "locations": locations}) + "; no public approval or source rows emitted.\n")


if __name__ == "__main__":
    main()
