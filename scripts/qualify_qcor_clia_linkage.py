"""Read-only CLIA survey-to-CLIA registry candidate qualification.

No CCN equivalence, identity merges, publisher downloads, public rows or writes.
Keep all unmatched and multi-state observations; no current status inference.
"""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import tempfile

import azure_national_archive as a
from build_combined import require
from scripts import archive_qcor_clia as archive
from scripts import regulatory_blob_delivery as delivery
from scripts import qualify_qcor_opo_linkage as prior_delivery
from scripts.qualify_cms_public_notice_linkage import RegistryLookup, CERT_PIN
from scripts import build_cms_certification_regulatory as cert

ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "research/qcor_clia_archive_receipt_20261203.json"
SCOPE = ("Exact CLIA identifier and reported-state match to Q3 2026 CLIA registry only. "
         "The registry edition need not be contemporaneous with the historical survey. "
         "All conflicting workbook-state, missing-state and unmatched records remain separate. "
         "No CCN, facility, physical-property, current certification or compliance assertion.")


def pinned():
    p = json.loads(PIN.read_text())
    x, y = p["archive"], p["independent_readback"]
    r = x["receipt"]
    require(p["workflow_run"] == 47171562577 and p["archive_job"] == 144486195888
            and p["readback_job"] == 144486980704
            and p["independent_artifact_byte_rehash"] is True
            and p["independent_receipt_parity"] is True
            and x["status"] == y["status"] == "PASS" and r == y["receipt"]
            and x["publisher_downloads"] == 1 and y["publisher_downloads"] == 0
            and y["independent_sqlite_reconciliation"] is True
            and r["key"] == archive.KEY and r["source_sha256"] == archive.DIGEST
            and r["publisher"]["projected_rows_sha256"] == "d249fbebc041bb2f10d4c0fbd1cc841fb0725c4873fa45c52d2a0823172cae3f"
            and r["summary"]["stored_rows"] == 187643 and r["sha256_readback"] is True
            and r["public_promotion"] is False, "exact private CLIA receipt")
    return r


def classify(row, contexts, lookup):
    _, ident, _, _, _, _, state, status = row
    require(archive.source.IDENTIFIER.fullmatch(ident) is not None, "CLIA namespace")
    if len(contexts[ident]) != 1:
        return "conflicting_workbook_state", None
    if status != "qualified_postal_code" or state is None:
        return "unqualified_reported_state", None
    item = lookup.get("clia", ident)
    if item is None:
        return "no_clia_registry_candidate", None
    require(not item["directory_candidates"], "CLIA cannot carry CCN directory candidates")
    record = item["record"]
    if record[1] is None:
        return "registry_state_unavailable", None
    if record[1] != state:
        return "registry_state_mismatch", None
    require(type(record[0]) is int and record[0] > 0, "registry ordinal")
    return "clia_registry_candidate", ("clia", record[0])


def analyze(rows, lookup, expected):
    contexts = defaultdict(set)
    for row in rows:
        contexts[row[1]].add((row[6], row[7]))
    counts = Counter()
    provider = defaultdict(set)
    events = defaultdict(set)
    pairs = []
    candidates = set()
    # Each distinct identifier's disposition is constant for a single-state
    # context. Multi-context identifiers are held as a whole.
    classifications = {}
    for row in rows:
        require(row[0] == len(pairs) + 2, "source ordinal")
        if row[1] not in classifications:
            classifications[row[1]] = classify(row, contexts, lookup)
        status, candidate = classifications[row[1]]
        counts[status] += 1
        provider[status].add(row[1])
        events[status].add((row[1], row[2], row[3]))
        pairs.append((row[0], status, candidate))
        if candidate is not None:
            candidates.add(candidate)
    require(len(pairs) == expected == sum(counts.values()), "row parity")
    require(sum(map(len, provider.values())) == len(contexts), "provider partition")
    require(sum(map(len, events.values())) == len({(r[1],r[2],r[3]) for r in rows}), "event partition")
    return pairs, {
        "source_observations": expected, "association_states": dict(sorted(counts.items())),
        "provider_keys_by_state": {k:len(v) for k,v in sorted(provider.items())},
        "survey_event_keys_by_state": {k:len(v) for k,v in sorted(events.items())},
        "distinct_registry_candidate_ordinals": len(candidates),
        "multi_context_provider_keys": sum(len(v)>1 for v in contexts.values()),
        "confirmed_facility_associations": 0, "confirmed_property_links": 0,
        "retained_public_rows": 0, "publisher_downloads": 0, "azure_writes": 0,
        "public_promotion": False, "scope": SCOPE}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    stage = "preflight"
    try:
        require(not args.receipt.exists(), "fresh output")
        pin = pinned()
        proof = archive.proof()
        d = prior_delivery.pinned_delivery()
        a.run_key(os.environ)
        os.umask(0o077)
        store = archive.storage.SourceAzure(os.environ)
        try:
            national = archive.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="qcor-clia-linkage-") as td:
                root = Path(td)
                stage = "private_source_restore"
                require(archive.independent(store,national,root,proof)==pin, "exact CLIA source archive")
                rows, summary = archive.read(root/"restored.sqlite3",proof)
                require(summary==pin["summary"] and archive.digest(rows)==pin["publisher"]["projected_rows_sha256"],
                        "private source parity")
                stage = "verified_registry_delivery_restore"
                ds = delivery.RegulatoryAzure(os.environ)
                try:
                    restored = root/"delivery"
                    require(delivery.restore(ds,d["release"],restored)==d["independent_restore"],
                            "exact existing registry-containing release")
                finally:
                    ds.close()
                stage = "registry_namespace_validation"
                lookup = RegistryLookup(pack=restored/"web/cms-certification")
                require(lookup.manifest["sources"]["clia"]["source_sha256"]==cert.SOURCES["clia"][0]
                        and lookup.manifest["sources"]["clia"]["source_rows"]==686058,
                        "CLIA source pin")
                stage = "linkage"
                pairs, result = analyze(rows,lookup,187643)
                result.update(status="LINKAGE_CANDIDATE_QUALIFIED",source_sha256=archive.DIGEST,
                    source_projection_sha256=pin["publisher"]["projected_rows_sha256"],
                    certification_manifest_sha256=CERT_PIN,certification_period=cert.PERIOD,
                    clia_registry_source_sha256=cert.SOURCES["clia"][0],delivery_release=d["release"],
                    delivery_receipt_sha256=d["receipt_sha256"],candidate_rows_sha256=archive.digest(pairs))
                archive.ext.unchanged(store,national)
        finally:
            store.close()
        with args.receipt.open("xb") as f:
            f.write(a.encode(result))
        print("FACILITYSIGNAL_QCOR_CLIA_LINKAGE",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        p.exit(1,"CLIA linkage stopped at "+stage+"; no private values emitted.\n")


if __name__=="__main__":
    main()
