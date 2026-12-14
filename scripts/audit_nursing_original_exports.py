"""Verify in-memory October indicator CSVs against pinned original rows.

Run privately with ARCHIVE COMPANION SIDECAR. Only aggregate checks leave memory.
One export per provider per family plus a bounded set of intersecting queries.
"""
import argparse
from collections import Counter
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from scripts import nursing_original_field_projection as reader
from scripts.verify_nursing_original_indicator_candidate import (
    ARCHIVE_PIN, BASE_PIN, CANDIDATE_PIN, FIELDS, MEMBERS, demand, raw_rows, verify_row,
)


def check_export(export, scope, expected):
    demand(export["scope"] == scope and export["publication_authorized"] is False,
           "export scope changed")
    demand(export["row_count"] == len(expected), "export count")
    rows = csv.reader(io.StringIO(export["csv_bytes"].decode("utf-8"), newline=""), strict=True)
    demand(next(rows, None) == [*scope, "canonical_position", "source_ordinal", *FIELDS],
           "indicator column contract")
    prefix = [json.dumps(v, separators=(",", ":")) if k == "criteria" else v
              for k, v in scope.items()]
    for row in expected:
        demand(next(rows, None) == prefix + row, "indicator export mismatch")
    demand(next(rows, None) is None, "additional export rows")


def verify_family(z, projection, family):
    member, pin, size = MEMBERS[family]
    original = raw_rows(z, member, pin, size)
    seen = bytearray(size + 1)
    providers = set()
    digest = hashlib.sha256()
    cycles, flags, queries = Counter(), Counter(), Counter()
    overlaps = blank_scopes = 0
    for bucket, meta in sorted(projection.base["shards"].items()):
        base = reader.pinned_json(reader.BASE / "shards" / (bucket + ".json"), meta)
        for ccn, group in sorted(base["records"].items()):
            demand(ccn not in providers, "multiple provider partitions")
            providers.add(ccn)
            scope = dict(dataset=member.split("_")[0], source_sha256=pin, edition="2026-10-28",
                         base_pack_sha256=BASE_PIN, companion_manifest_sha256=CANDIDATE_PIN,
                         bucket=bucket, ccn=ccn, family=family, criteria={})
            result = projection.export_indicators_csv(bucket, ccn, family, {})
            # The ordinal locates an original row. Independently verify membership,
            # all six declared literals, exact rendered record and canonical position.
            expected = []
            for pos, record in enumerate(csv.reader(io.StringIO(result["csv_bytes"].decode()),
                                                    strict=True)):
                if pos == 0:
                    continue
                ordinal = int(record[len(scope) + 1])
                demand(1 <= ordinal <= size and not seen[ordinal] and pos <= len(group[family]),
                       "invalid, extra or duplicate row")
                seen[ordinal] = 1
                source = original[ordinal]
                values = [source[k] for k in FIELDS]
                verify_row([ordinal, *values], source, group[family][pos-1], ccn,
                           projection.providers[ccn]["state"])
                expected.append([str(pos), str(ordinal), *values])
                cycles[values[0]] += 1
                flags.update(k for k, v in zip(FIELDS[1:], values[1:]) if v == "Y")
                overlaps += values[1:3] == ["Y", "Y"]
            demand(len(expected) == len(group[family]), "missing displayed rows")
            check_export(result, scope, expected)
            digest.update(hashlib.sha256(result["csv_bytes"]).digest())
            blank_scopes += not expected
            # Exercise all six criteria, an intersection and a zero-match case.
            # Only two populated and two empty selections per criterion are needed.
            criteria = [{k: ("1" if i == 0 else "Y")} for i, k in enumerate(FIELDS)]
            criteria.append({FIELDS[1]: "Y", FIELDS[2]: "Y"})
            for where in criteria:
                label = " + ".join(where)
                if queries[label + " populated"] == queries[label + " empty"] == 2:
                    continue
                matches = [r for r in expected if all(r[2+FIELDS.index(k)] == v
                                                       for k, v in where.items())]
                key = label + (" populated" if matches else " empty")
                if queries[key] < 2:
                    filtered = projection.export_indicators_csv(bucket, ccn, family, where.copy())
                    check_export(filtered, dict(scope, criteria=where), matches)
                    queries[key] += 1
    demand(sum(seen) == size and providers == set(projection.providers), "family coverage")
    return dict(source_sha256=pin, rows=size, scoped_exports=len(providers),
                header_only=blank_scopes, selected_checks=dict(queries),
                inspection_cycle=dict(cycles), flags_yes={k: flags[k] for k in FIELDS[1:]},
                standard_and_complaint_yes=overlaps, ordered_csv_hashes_sha256=digest.hexdigest())


def audit(archive, companion, sidecar):
    with archive.open("rb") as f:
        demand(hashlib.file_digest(f, "sha256").hexdigest() == ARCHIVE_PIN, "archive pin")
    projection = reader.OriginalFieldProjection(companion, sidecar)
    with ZipFile(archive) as z:
        families = {family: verify_family(z, projection, family) for family in MEMBERS}
    return dict(status="PRIVATE_INDICATOR_EXPORT_REPLAY_PASSED_NOT_ADMITTED",
                families=families, archive_sha256=ARCHIVE_PIN, public_admission=False,
                csv_files_written=0, azure_writes=0, raw_rows_emitted=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive", "companion", "sidecar"):
        parser.add_argument(name, type=Path)
    print(json.dumps(audit(**vars(parser.parse_args())), sort_keys=True))
