"""Compare historical inventory pins to verified Pages bytes without network access.

A source hash occurrence is lineage evidence only. It cannot demonstrate field
use, an authorized association, public clearance, or even a reachable UI route.
A transformed projection can omit every original digest. Separate the register
and public runtime references so the inventory cannot count itself as utilization.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import tarfile

from scripts.audit_hospital_hcris_restored_numeric import ROOT, digest, pinned_json, require

SEAL = "5ab00ae66d9b2e857d1524f3745a82c7769bf8ebe49b905ca933fe02e0b5da0c"
REGISTER = "web/product-source-register-20261201.json"
PIN = "80013fecb65173073613ee6480d42dc07b685e3df1a25e7f395ce14eef0d685e"
HASH = re.compile(rb'(?<![0-9a-fA-F])[0-9a-fA-F]{64}(?![0-9a-fA-F])')


def historical():
    ledger = pinned_json(ROOT / "research/azure_archive_inventory_20261126.json",
                         "1b788ddeb02810d829e781aead0951f52b5e6c2e")
    fields = pinned_json(ROOT / "research/field_utilization_20261126.json",
                         "387330e830bcff313e5078301967c368ad8b0829")
    total = ledger["totals"]
    files = [f for p in ledger["receipts"] for f in p["files"]]
    require(len(files) + sum(v["files"] for v in ledger["layers"]) == total["payload_files"]
            and sum(v["bytes"] for v in files) + sum(v["payload_bytes"] for v in ledger["layers"])
            == total["payload_bytes"], "historical receipt sizes")
    require(sum(x["source_releases"] for x in ledger["layers"]) +
            sum(r["kind"] == "publisher" for r in ledger["receipts"]) == total["publisher_releases"],
            "release population")
    for s in fields["sources"]:
        require([f["ordinal"] for f in s["fields"]] == list(range(1, s["columns"] + 1)),
                "field sequence")
    require(Counter(f["disposition"] for r in fields["sources"] for f in r["fields"]) == fields["counts"],
            "historical dispositions")
    return ledger, fields


def scan(seal):
    require(digest(seal) == SEAL, "expected #650 Pages artifact.tar")
    digests, files = defaultdict(set), {}
    register = None
    with tarfile.open(seal, "r:") as tf:
        for member in tf:
            if member.isdir():
                continue
            path = member.name.removeprefix("./")
            require(member.isfile() and path not in files, "runtime member")
            data = tf.extractfile(member).read()
            files[path] = hashlib.sha256(data).hexdigest()
            if path == REGISTER:
                require(files[path] == PIN, "runtime source register")
                register = json.loads(data)
            elif path.startswith("web/") and path.endswith(".json"):
                for v in HASH.findall(data):
                    digests[v.decode().lower()].add(path.split("/")[1])
    require(len(files) == 3762 and register is not None and len(register["sources"]) == 181,
            "runtime population")
    return register, digests, set(files.values())


def audit(seal):
    ledger, fields = historical()
    register, refs, payloads = scan(seal)
    entries, table = defaultdict(set), defaultdict(list)
    for s in register["sources"]:
        for e in s["evidence"]:
            if e["source_sha256"]:
                entries[e["source_sha256"]].add(s["id"])
    for r in ledger["receipts"]:
        table[r["source_sha256"]].append(r)
    split = Counter()
    per_source = []
    for sha, receipts in sorted(table.items()):
        require(HASH.fullmatch(sha.encode()), "source hash shape")
        key = "web_data_reference" if sha in refs else "register_only" if sha in entries else "neither"
        split[key] += 1
        per_source.append(dict(sha256=sha, receipt_keys=sorted(r["key"] for r in receipts),
                               register_ids=sorted(entries.get(sha, ())), web_data=sorted(refs.get(sha, ()))))
    return dict(status="HISTORICAL_RECEIPTS_TO_EXACT_PUBLIC_BYTES_ONLY", artifact_tar_sha256=SEAL,
                dated_inventory="2026-11-26", dated_public_register=register["as_of"],
                layers=len(ledger["layers"]), receipts=len(ledger["receipts"]),
                historical_payload_files=ledger["totals"]["payload_files"],
                historical_payload_bytes=ledger["totals"]["payload_bytes"],
                historical_field_dispositions=fields["counts"],
                field_ledger_editions=[dict(source=s["source"], columns=s["columns"],
                    release=s["release"], register_ids=sorted(entries.get(s["sha256"], ())),
                    web_data=sorted(refs.get(s["sha256"], ()))) for s in fields["sources"]],
                distinct_receipt_hashes=len(table), partition=dict(split), lineage=per_source,
                archive_database_byte_matches=sum(f["sha256"] in payloads for r in ledger["receipts"]
                    for f in r["files"] if f["path"].endswith(".sqlite3")),
                register_sources=len(register["sources"]), public_admission=False, azure_reads=0,
                limits="Historical snapshot only. No inference of field use, absence, publication right, "
                       "UI access or current Azure coverage from digest presence or absence. "
                       "Data references exclude the public source register and research documents.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("seal", type=Path)
    print(json.dumps(audit(cli.parse_args().seal), sort_keys=True))
