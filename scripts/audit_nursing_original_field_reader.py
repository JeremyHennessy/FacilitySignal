"""Read-only full-population audit of the private October field reader.

Run with existing authorized restored inputs:
python -m scripts.audit_nursing_original_field_reader ARCHIVE COMPANION SIDECAR
No network, raw row output, Azure writes or admission.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from scripts import nursing_original_field_projection as reader
from scripts.verify_nursing_original_indicator_candidate import (
    ARCHIVE_PIN, MEMBERS, FIELDS, demand, raw_rows, verify_row,
)


def field_order(family):
    demand(family in MEMBERS, "unknown citation family")
    return ("Provider Address", "City/Town", "ZIP Code",
            "Survey Footnote" if family == "health_citations" else "Tag Version",
            "Inspection Cycle", "Standard Deficiency", "Complaint Deficiency",
            "Infection Control Inspection Deficiency", "Citation under IDR",
            "Citation under IIDR", "Location", "Processing Date")


def check_record(item, source, reported, position, family, ccn, state):
    demand(item["canonical_position"] == position, "reader position mismatch")
    fields = item["fields"]
    order = field_order(family)
    demand(tuple(fields) == order, "reader field order mismatch")
    demand(source["CMS Certification Number (CCN)"] == ccn and
           source["State"] == state, "reader provider association mismatch")
    demand(all(type(fields[k]) is str and fields[k] == source[k] for k in order),
           "reader original field mismatch")
    verify_row([item["source_ordinal"], *(fields[k] for k in FIELDS)],
               source, reported, ccn, state)


def audit(archive, companion, sidecar):
    with archive.open("rb") as f:
        demand(hashlib.file_digest(f, "sha256").hexdigest() == ARCHIVE_PIN,
               "original archive changed")
    projection = reader.OriginalFieldProjection(companion, sidecar)
    demand(set(projection.base["shards"]) == set(projection.manifest["shards"]),
           "reader inventory mismatch")
    results = {}
    with ZipFile(archive) as z:
        for family, (member, pin, count) in MEMBERS.items():
            original = raw_rows(z, member, pin, count)
            seen = bytearray(count + 1)
            providers = set()
            tally = {key: {"populated": 0, "blank": 0} for key in field_order(family)}
            stream = hashlib.sha256()
            for bucket, meta in sorted(projection.base["shards"].items()):
                base = reader.pinned_json(reader.BASE / "shards" / (bucket + ".json"), meta)
                for ccn, records in sorted(base["records"].items()):
                    demand(ccn not in providers, "duplicate reader provider")
                    providers.add(ccn)
                    rows = projection.rows(bucket, ccn, family)
                    demand(len(rows) == len(records[family]), "reader row coverage mismatch")
                    for pos, (item, reported) in enumerate(zip(rows, records[family]), 1):
                        ordinal = item["source_ordinal"]
                        demand(type(ordinal) is int and 1 <= ordinal <= count and not seen[ordinal],
                               "reader duplicate or invalid source ordinal")
                        check_record(item, original[ordinal], reported, pos, family, ccn,
                                     projection.providers[ccn]["state"])
                        seen[ordinal] = 1
                        for key, value in item["fields"].items():
                            tally[key]["blank" if value == "" else "populated"] += 1
                        stream.update(json.dumps([bucket, ccn, pos, ordinal, *item["fields"].values()],
                                                 ensure_ascii=False, separators=(",", ":")).encode() + b"\n")
            demand(providers == set(projection.providers) and sum(seen) == count,
                   "reader incomplete source coverage")
            demand(all(sum(t.values()) == count for t in tally.values()), "reader field total mismatch")
            results[family] = {"rows": count, "providers": len(providers),
                               "field_counts": tally, "verified_cells": count * len(tally),
                               "canonical_reader_stream_sha256": stream.hexdigest()}
            del original
    return {"status": "ACTUAL_PRIVATE_READER_REPLAY_PASSED_NOT_ADMITTED",
            "edition": "2026-10-28", "archive_sha256": ARCHIVE_PIN,
            "families": results, "shards": len(projection.base["shards"]),
            "publication_authorized": False, "azure_writes": 0, "raw_rows_emitted": 0}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    p.add_argument("companion", type=Path)
    p.add_argument("sidecar", type=Path)
    args = p.parse_args()
    print(json.dumps(audit(args.archive, args.companion, args.sidecar), indent=2, sort_keys=True))
