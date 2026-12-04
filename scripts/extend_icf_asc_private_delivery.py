"""Append both exact QCOR ICF-IID and ASC 2567 candidates privately.
No publisher download, serving change, public approval, or mutable pointer.
"""
import argparse
import json
import os
import tempfile
from pathlib import Path

from scripts import regulatory_blob_delivery as d
from scripts import build_qcor_icf_native_candidate as icf
from scripts import build_qcor_asc_native_candidate as asc

PRIOR = "9a6439a7fbe4286082c9e91a79c74a182f782d7277659b9434da48b218200e2c"
PRIOR_RECEIPT = "9fbde702fbd4a42f311eaccc30b02e82b8e652cba50f7e45ed81f43c2ed4ad73"
PRIOR_PIN = d.ROOT / "research/qcor_hha_private_delivery_receipt_20261204.json"
ROWS = 4973778
SHARDS = 3808
# Exact independently recorded aggregate receipt identities; the full result
# is replayed from the private source and independently verified after restore.
CANDIDATES = {
    d.ICF_2567_NAME: (icf, "qcor_icf_native_pack_receipt_20261204.json",
        "68d921c77c82de14c5cf4a2ba64ba58f44767c04", 47338683707, 145060668946,
        15843011356, 1507, "baea25116475772b112d092dd0d6633969291a053e8ae629a51b9332c519f181",
        "dcb09c6bf23fba6ae0cac3defd6da6fcb234c5eda37ee6eaffc0aa846c676cc8",
        "ICF_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED", 122971330,
        "d3f3e73b6003f439ed0526b4b5fdea91172183ba79a1d71907b3077fd724bd14"),
    d.ASC_2567_NAME: (asc, "qcor_asc_native_pack_receipt_20261204.json",
        "3d82d315d238d3c924dcda1a78ddec71de2a3e7c", 47339145933, 145062336971,
        15842512139, 1521, "614aba94c70f344ce19843961d2cade13069176308e523f16204b2db1c9a50f7",
        "d947806dd71c1ee904da0a10daba6d359fd720fbeea9a9ca32adc40d9a91608e",
        "ASC_NATIVE_FACTUAL_PACK_CANDIDATE_QUALIFIED", 19986516,
        "030bd23f229728d23948944e1eee873244d902cc8a196da1279bd5c3d6198155"),
}


def proof(name):
    candidate, file, commit, run, job, aid, size, digest, json_digest, status, shard_bytes, row_digest = CANDIDATES[name]
    p = d.decode((d.ROOT / "research" / file).read_bytes())
    q = p["result"]
    manifest, rows, _, _, shards = d.twentyseven_private_specs()[name]
    d.require(p["format_version"] == 1 and p["source_commit"] == commit
              and p["workflow_run"] == run and p["job_id"] == job
              and p["artifact"] == {"id": aid, "bytes": size, "sha256": digest,
                                    "json_sha256": json_digest, "independently_rehashed": True}
              and q["status"] == status and q["manifest_sha256"] == manifest
              and q["source_observations"] == q["summary"]["source_observations"] == rows
              and q["source_sha256"] == candidate.archive.DIGEST
              and q["summary"]["original_projection_sha256"] == candidate.archive.PROJECTED
              and q["summary"]["projected_rows_sha256"] == row_digest
              and q["shards"] == shards and q["shard_bytes"] == shard_bytes
              and q["projected_fields"] == list(candidate.FIELDS) and q["scope"] == candidate.SCOPE
              and q["publisher_downloads"] == q["azure_writes"] == q["retained_public_rows"] == 0
              and q["public_promotion"] is False and q["row_artifacts_uploaded"] is False,
              "exact independent native candidate receipt")
    d.require(set(q["summary"]["field_presence"]) == set(candidate.FIELDS)
              and all(sum(v.values()) == rows for v in q["summary"]["field_presence"].values())
              and sum(q["summary"]["state_observations"].values()) == rows,
              "full field and state populations")
    return q


def qualify_pack(root, name):
    candidate = CANDIDATES[name][0]
    q = proof(name)
    d.members_on_disk(root, name)
    m = d.decode((root / "manifest.json").read_bytes())
    meta = m["source"]
    d.require(meta["publication_status"] == "CANDIDATE_NOT_APPROVED"
              and meta["source_sha256"] == q["source_sha256"] and meta["fields"] == list(candidate.FIELDS)
              and meta["scope"] == candidate.SCOPE and m["summary"] == q["summary"],
              "exact private metadata")
    rows = []
    for key, pin in sorted(m["shards"].items()):
        part = d.decode((root / "shards" / (key + ".json")).read_bytes())
        d.require(part["key"] == key and part["state"] == pin["state"]
                  and len(part["rows"]) == pin["rows"], "bounded state chunk")
        rows.extend(part["rows"])
    rows.sort(key=lambda r: r[0])
    d.require(candidate.verify_pack(root, meta, rows) == q, "full trusted receipt equality")
    detail = {**q["summary"], "source_sha256": q["source_sha256"],
              "projected_fields": q["projected_fields"], "shard_bytes": q["shard_bytes"],
              "publication_status": "CANDIDATE_NOT_APPROVED",
              "candidate_manifest_sha256": q["manifest_sha256"],
              "candidate_build_commit": CANDIDATES[name][2], "grain": candidate.SCOPE}
    return {"manifest_sha256": q["manifest_sha256"], "source_observations": q["source_observations"],
            "shards": q["shards"], "summary": detail}


def prior_index(store):
    p = d.decode(PRIOR_PIN.read_bytes())
    d.require(p["status"] == "BLOB_DELIVERY_VERIFIED_PRIVATE_ONLY"
              and p["release"] == PRIOR and p["receipt_sha256"] == PRIOR_RECEIPT and p["packs"] == 25
              and p["source_observations"] == 4526547 and p["shards"] == 3697
              and all(p[k] is True for k in ("independent_artifact_byte_rehash",
                   "independent_prior_zip_map_equality", "independent_nested_receipt_hash",
                   "independent_receipt_shared_field_parity", "independent_payload_inventory_reconciliation"))
              and p["public_promotion"] is False, "exact independently verified prior release")
    prefix = d.PREFIX + "/" + PRIOR
    rec, h, _ = d.read_small(store, prefix + "/complete.json", PRIOR_RECEIPT)
    idx, checksum, head = d.read_small(store, prefix + "/files/index.json", PRIOR)
    d.validate_index(idx)
    d.validate_receipt(rec, PRIOR, d.records(idx, {"path": "index.json", "bytes": head["bytes"], "sha256": checksum}))
    d.require(h == PRIOR_RECEIPT and set(idx["packs"]) == set(d.twentyfive_private_specs())
              and idx["source_observations"] == 4526547 and idx["shards"] == 3697
              and idx["packs"][d.HHA_FACTUAL_NAME]["archive"] == p["hha_archive"], "prior release identity")
    return idx


def compare(old, new):
    d.validate_index(old)
    d.validate_index(new)
    d.require(set(old["packs"]) == set(d.twentyfive_private_specs())
              and set(new["packs"]) == set(d.twentyseven_private_specs())
              and all(new["packs"][k] == v for k, v in old["packs"].items())
              and new["source_observations"] == old["source_observations"] + 447231 == ROWS
              and new["shards"] == old["shards"] + 111 == SHARDS, "exact prior 25 pack equality")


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
                with tempfile.TemporaryDirectory(prefix="icf-asc-private-delivery-") as td:
                    root = Path(td)
                    roots = {}
                    for name, (candidate, *_) in sorted(CANDIDATES.items()):
                        stage = "exact_source_replay_" + name
                        work = root / name
                        work.mkdir(mode=0o700)
                        pack, actual = candidate.build(work)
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
            result.update(prior_release=PRIOR, prior_twentyfive_zip_hashes_unchanged=True,
                          new_packs={name: idx["packs"][name]["archive"] for name in sorted(CANDIDATES)},
                          new_manifest_sha256={name: q["manifest_sha256"] for name, q in expected.items()},
                          new_source_observations=447231, new_shards=111,
                          publication_status="CANDIDATE_NOT_APPROVED", publisher_downloads=0)
            with args.receipt.open("xb") as f:
                f.write(d.a.encode(result))
            print("QCOR_ICF_ASC_PRIVATE_DELIVERY", json.dumps({k: v for k, v in result.items() if k != "receipt"}, sort_keys=True), flush=True)
        finally:
            store.close()
    except Exception as exc:
        import traceback
        locations = [{"function": f.name, "line": f.lineno, "file": Path(f.filename).name}
                     for f in traceback.extract_tb(exc.__traceback__)[-8:]]
        p.exit(1, "ICF/ASC private delivery stopped; " + json.dumps({"stage": stage, "type": type(exc).__name__,
               "locations": locations}) + "; no public approval or source rows emitted.\n")


if __name__ == "__main__":
    main()
