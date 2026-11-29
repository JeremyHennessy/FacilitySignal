#!/usr/bin/env python3
"""Reconcile the pinned October CMS chain cohorts using only local inputs."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import re

PACK_SHA = "93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322"
CSV_SHA = "7778a0e4630f5329fa42299a9e92d6278b60b592efaecd422694b26cced97b11"
VERSION = "13691a7a-271c-44b9-95cb-716f175c9bda"


def read_pinned(path, expected):
    payload = path.read_bytes()
    if hashlib.sha256(payload).hexdigest() != expected:
        raise ValueError("input hash does not match the pinned release")
    return payload


def reconcile(pack_path, csv_path):
    pack = json.loads(read_pinned(pack_path, PACK_SHA))
    official = read_pinned(csv_path, CSV_SHA).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(official, newline=""))
    required = {"Chain ID", "Chain", "Number of facilities",
                "Number of states and territories with operations"}
    if len(reader.fieldnames or []) != 51 or not required <= set(reader.fieldnames or []):
        raise ValueError("unexpected CMS header")
    rows = list(reader)
    if len(rows) != 613 or any(None in row or any(x is None for x in row.values()) for row in rows):
        raise ValueError("unexpected CMS row count or width")
    national = [row for row in rows if row["Chain ID"] == ""]
    if len(national) != 1 or national[0]["Chain"] != "National":
        raise ValueError("expected a single national reference row")
    individual = {}
    for row in rows:
        key = row["Chain ID"]
        if not key:
            continue
        if not re.fullmatch(r"[0-9]{1,8}", key) or key in individual:
            raise ValueError("invalid or repeated literal CMS chain ID")
        individual[key] = row
    groups = {key: (name, count) for key, name, count in pack["groups"]}
    if len(groups) != len(pack["groups"]) or pack["release"] != "2026-10-28":
        raise ValueError("unexpected membership release")
    states = defaultdict(set)
    member_counts = Counter()
    provider_keys = set()
    for ccn, state, key in pack["members"]:
        if (ccn, state) in provider_keys:
            raise ValueError("duplicate retained membership key")
        provider_keys.add((ccn, state))
        if key is not None:
            if key not in groups:
                raise ValueError("undeclared membership chain")
            member_counts[key] += 1
            states[key].add(state)
    if any(member_counts[k] != count for k, (_, count) in groups.items()):
        raise ValueError("membership group totals do not reconcile")
    common = sorted(groups.keys() & individual.keys())
    count = "Number of facilities"
    geography = "Number of states and territories with operations"
    return {
        "membership_release": pack["release"],
        "membership_rows": len(pack["members"]),
        "membership_assigned": sum(member_counts.values()),
        "membership_chains": len(groups),
        "performance_version": VERSION,
        "performance_rows": len(rows),
        "performance_chains": len(individual),
        "performance_national_facilities": int(national[0][count]),
        "performance_assigned_sum": sum(int(r[count]) for r in individual.values()),
        "matched_chain_ids": len(common),
        "membership_only_ids": sorted(groups.keys() - individual.keys()),
        "performance_only_ids": sorted(individual.keys() - groups.keys()),
        "name_mismatch_ids": [k for k in common if groups[k][0] != individual[k]["Chain"]],
        "state_count_mismatch_ids": [k for k in common if len(states[k]) != int(individual[k][geography])],
        "count_mismatches": [
            [k, groups[k][1], int(individual[k][count])]
            for k in common if groups[k][1] != int(individual[k][count])
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("performance_csv", type=Path)
    args = parser.parse_args()
    print(json.dumps(reconcile(args.pack, args.performance_csv), indent=2, sort_keys=True))

