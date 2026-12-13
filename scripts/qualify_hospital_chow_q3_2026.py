"""Offline CMS Hospital CHOW Q3-2026 coverage and exact CCN/state association audit.

Read the admitted directory inputs and one pinned publisher CSV. Emit only
aggregate research evidence; no browser publishing, provider record output,
network access, Azure writes, or owner/extra-NPI side files.
"""
import argparse
import collections
import csv
import datetime as dt
import hashlib
import io
import json
import re
from pathlib import Path

SIDE_FIELDS = ("ENROLLMENT ID", "ENROLLMENT STATE", "PROVIDER TYPE CODE",
               "PROVIDER TYPE TEXT", "NPI", "MULTIPLE NPI FLAG", "CCN",
               "ASSOCIATE ID", "ORGANIZATION NAME", "DOING BUSINESS AS NAME")
SIDES = ("BUYER", "SELLER")
TYPE_FIELDS = ("CHOW TYPE CODE", "CHOW TYPE TEXT", "EFFECTIVE DATE")
HEADER = tuple(k + " - BUYER" for k in SIDE_FIELDS) + TYPE_FIELDS + tuple(
    k + " - SELLER" for k in SIDE_FIELDS)
TYPES = {"CH": "CHANGE OF OWNERSHIP", "AM": "ACQUISITION/MERGER",
         "CO": "CONSOLIDATION"}  # Upper-case literals in the CSV, not dictionary labels.
HOSPITAL_TYPES = {"00-09", "00-24", "00-85"}  # CMS July 2026 dictionary, p. 5.
PIN = "a8cb5111dee64780f2c5bd9b10fdd304140848eeeee2e4b2c5012c7421533648"
ZIP_SHA = "42bfb506cb22fc279e2eb0ba77242e1cf3e63ac1142bc7a20e022301de876781"
DIRS = {
    "hospital": ("2026-11-12", 5435, "222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"),
    "rehabilitation": ("2026-09-23", 1222, "65bbd35e32ff5a1379c30c53c316ebcdee5d1712ee3192df01f9b210aef4f28d"),
    "long-term-hospital": ("2026-09-23", 311, "e062c2a3c57be0e47f473c48be2c0c8aa1f77d456091c5a041fe1bf2569894d9"),
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def need(condition, message):
    if not condition:
        raise ValueError(message)

def parse_csv(payload, expected_sha256):
    need(sha(payload) == expected_sha256, "unreviewed hospital CHOW bytes")
    # This exact publisher edition is not UTF-8. The one high byte (BF)
    # represents the same character in ISO-8859-1 and CP1252; use an explicit
    # lossless single-byte reader for this edition, never automatic replacement.
    text = payload.decode("latin-1")
    need(text.encode("latin-1") == payload, "source character round-trip failed")
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    need(tuple(next(reader, [])) == HEADER, "23-field header/order mismatch")
    for position, v in enumerate(reader, 1):
        need(len(v) == len(HEADER), f"source record {position}: column count mismatch")
        yield position, tuple(v)

def lookup_payloads(directory_payloads):
    need(set(directory_payloads) == set(DIRS), "three exact typed directories required")
    index = collections.defaultdict(list)
    ccn_states = collections.defaultdict(set)
    pins = {}
    for typ, payload in directory_payloads.items():
        release, count, digest = DIRS[typ]
        need(sha(payload) == digest, f"{typ} directory hash mismatch")
        obj = json.loads(payload)
        need((obj["source"], obj["release"], obj["row_count"], len(obj["records"]))
             == (typ, release, count, count), f"{typ} directory identity mismatch")
        pins[typ] = {"release": release, "rows": count, "sha256": digest}
        for record in obj["records"]:
            state, ccn = record["state"], record["ccn"]
            need(re.fullmatch("[A-Z]{2}", state) and re.fullmatch("[A-Z0-9]{6}", ccn),
                 "invalid retained directory identity")
            index[(state, ccn)].append((typ, state, ccn))
            ccn_states[ccn].add(state)
    return index, ccn_states, pins

def associate(side, index, ccn_states):
    state, ccn = side["ENROLLMENT STATE"], side["CCN"]
    if not state or not ccn:
        return "not_reported_identity", ()
    if not re.fullmatch("[A-Z]{2}", state) or not re.fullmatch("[A-Z0-9]{6}", ccn):
        return "unsupported_directory_key_format", ()
    if side["PROVIDER TYPE CODE"] not in HOSPITAL_TYPES:
        return "outside_hospital_type", ()
    matches = tuple(sorted(index.get((state, ccn), ())))
    if len(matches) == 1:
        return "unique_exact_candidate", matches
    if len(matches) > 1:
        return "ambiguous_exact_directory_candidates", matches
    if ccn in ccn_states:
        return "ccn_found_only_in_other_states", ()
    return "not_in_pinned_directory", ()

def effective_date(s):
    if not re.fullmatch(r"\d{2}/\d{2}/\d{4}", s):
        return None
    try:
        date = dt.datetime.strptime(s, "%m/%d/%Y").date()
    except ValueError:
        return None
    return date if dt.date(2016, 1, 1) <= date <= dt.date(2026, 9, 29) else None

def audit(raw, directory_payloads):
    index, ccn_states, pins = lookup_payloads(directory_payloads)
    seen_rows, seen_keys = collections.Counter(), collections.Counter()
    side_status = {side: collections.Counter() for side in SIDES}
    side_types = {side: collections.Counter() for side in SIDES}
    type_status, quarters, missing = (collections.Counter() for _ in range(3))
    paired = collections.Counter()
    unique_targets = set()
    dates = []
    for n, row in parse_csv(raw, PIN):
        seen_rows[row] += 1
        for k, v in zip(HEADER, row):
            if not v:
                missing[k] += 1
        v = dict(zip(HEADER, row))
        date = effective_date(v["EFFECTIVE DATE"])
        need(date, f"source record {n}: unsupported effective date")
        dates.append(date)
        quarters[f"{date.year}-Q{(date.month-1)//3+1}"] += 1
        code = v["CHOW TYPE CODE"]
        need(TYPES.get(code) == v["CHOW TYPE TEXT"], f"source record {n}: unsupported event type")
        type_status[code] += 1
        sides = {s: {f: v[f+" - "+s] for f in SIDE_FIELDS} for s in SIDES}
        ids = tuple(sides[s]["ENROLLMENT ID"] for s in SIDES)
        need(all(re.fullmatch("[A-Z0-9]{15}", x) for x in ids),
             f"source record {n}: invalid enrollment identifier")
        seen_keys[(*ids, date.isoformat(), code)] += 1
        matches = {}
        for s in SIDES:
            side_types[s][sides[s]["PROVIDER TYPE CODE"]] += 1
            status, hits = associate(sides[s], index, ccn_states)
            side_status[s][status] += 1
            matches[s] = hits[0] if status == "unique_exact_candidate" else None
            if matches[s]:
                unique_targets.add(matches[s])
        b, s = (matches[k] for k in SIDES)
        paired["both_same_typed_key" if b and b == s else
               "both_different_typed_keys" if b and s else
               "buyer_only" if b else "seller_only" if s else "neither"] += 1
    need(len(dates) == 779 and all(sum(c.values()) == len(dates) for c in side_status.values())
         and sum(paired.values()) == len(dates), "full population balance mismatch")
    return {
        "status": "publisher_validated_no_admission",
        "publisher": "CMS PECOS", "edition": "2026-Q3",
        "catalog_dataset_type": "c04031db-54ce-461c-85d1-d2613d71f167",
        "download_zip_sha256": ZIP_SHA,
        "publisher_member": "Hospital_CHOW_2026.09.29.csv",
        "sha256": sha(raw), "bytes": len(raw), "columns": list(HEADER),
        "rows": len(dates), "earliest_effective": min(dates).isoformat(),
        "latest_effective": max(dates).isoformat(),
        "effective_quarter_counts": dict(sorted(quarters.items())),
        "reported_event_types": dict(sorted(type_status.items())),
        "missing_cells_by_field": {x: missing[x] for x in HEADER},
        "exact_duplicate_repeats": sum(x-1 for x in seen_rows.values()),
        "repeated_analytical_keys": sum(x-1 for x in seen_keys.values()),
        "side_provider_types": {k: dict(sorted(v.items())) for k, v in side_types.items()},
        "side_match_dispositions": {k: dict(sorted(v.items())) for k, v in side_status.items()},
        "pair_match_dispositions": dict(sorted(paired.items())),
        "exact_candidate_typed_keys": len(unique_targets), "directory_pins": pins,
        "azure_write": False, "public_admitted": False, "native_deployed": False,
    }

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path); p.add_argument("directories", type=Path)
    c = p.parse_args()
    raw = c.csv.read_bytes()
    directory_data = {t: (c.directories / (t+".json")).read_bytes() for t in DIRS}
    print(json.dumps(audit(raw, directory_data), ensure_ascii=True, sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
