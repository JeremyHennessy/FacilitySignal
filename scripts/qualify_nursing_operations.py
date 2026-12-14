"""Reconcile retained October operations with the exact restored nursing pack.

Produce aggregate evidence only. New operating characteristics stay separate
from previously admitted dated citations and the CMS cycle 1 summary.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, datetime
from decimal import Decimal
import hashlib
import io
import json
from pathlib import Path
import re
from zipfile import ZipFile

from build_combined import require, sha
from scripts.reconcile_nursing_reported_roles import ARCHIVE, DIRECTORY, PROCESSED, read

PACK = "509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
CYCLE = "7013f208cc98eee164bb67e52b53289012a8a9b004407fda88c5ced255dca5d8"
SOURCE = {
    "4pq5-n9py": ("ab70309ae6f0ee86b19fe9acb61a6d2953f970d3b09e80bb9b090e4b19ce35a2", 14686, 102),
    "tbry-pc2d": ("2aefb25a631161fc060af82bd3fa10923356e08b93d8521f4061051e8271f687", 43931, 42),
    "qmdc-9999": ("d54c8297fd0f042fa80a97ec72b5643014c7b6565bf9e82718f30df396ac7bc1", 47, 6),
    "tagd-9999": ("063ad15eeb92aad2d65d44995be5cb6220dab715cc01437e43b694e9c218f6c8", 643, 5),
}
# Narrow literal tag sets. No equipment installed, vendor or open-work claim.
TOPICS = {
    "sprinkler": ("K0351","K0352","K0353","K0354"),
    "fire_alarm": ("K0341","K0342","K0343","K0345","K0346"),
    "heating_and_ventilation": ("K0521","F0923"),
    "backup_water_supply": ("F0922",),
    "essential_equipment": ("F0908",),
    "electrical": ("K0911","K0919"),
    "emergency_power": ("E0041","K0918"),
    "medical_gas": ("K0907","K0922","K0923"),
}
TAGS = {k:t for t,keys in TOPICS.items() for k in keys}
INTERVALS = {"STAFFING_LEVELS": ["2026-04-01","2026-06-30"],
             "STAFFING_TURNOVER": ["2025-04-01","2026-03-31"]}
# One-based publisher column to its own reason code, not the overall rating.
PAIR = {13:14,44:45,**{k:46 for k in range(48,55)},55:47,56:57,58:59,60:61}


def member(z, code):
    rows = [r for r in json.loads(z.read("manifest.json")) if r["dataset_id"] == code]
    require(len(rows) == 1 and rows[0]["modified_date"] == PROCESSED and rows[0]["private"] is False
            and rows[0]["access_level"] == "public", "edition")
    resource, = rows[0]["resources"]
    pin, count, width = SOURCE[code]
    key = resource["filename"]
    require(z.namelist().count(key) == 1 and key.startswith(code + "_") and
            z.getinfo(key).file_size == resource["filesize"], "member identity")
    raw = z.read(key)
    require(hashlib.sha256(raw).hexdigest() == pin, "member bytes")
    rr = csv.reader(io.TextIOWrapper(io.BytesIO(raw),encoding="utf-8-sig",newline=""),strict=True)
    h = next(rr)
    data = list(rr)
    require(len(h) == len(set(h)) == width and len(data) == count and all(len(a)==width for a in data),
            "shape")
    return h, data


def periods(rows):
    found = {}
    for code, name, start, end, free, processed in rows:
        if code in INTERVALS:
            require(code not in found and processed == "20261001" and not free, "staffing interval")
            found[code] = [datetime.strptime(s,"%m/%d/%Y").date().isoformat() for s in (start,end)]
    require(found == INTERVALS, "wrong windows")
    return found


def value_state(field, raw, note):
    if not raw:
        require(bool(note), "missing reason")
        return "not_reported"
    require(re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",raw) is not None, "non-numeric operational evidence")
    x = Decimal(raw)
    if field == 44:
        require(raw in ("1","2","3","4","5"), "staffing rating")
    else:
        require(not note, "unexpected annotated value")
    if field in (56,58):
        require(x <= 100, "turnover percent")
    if field == 60:
        require(raw.isdigit(), "administrator count")
    return "reported_positive" if x else "reported_zero"


def staff(source, directory):
    h, rows = source
    counts, notes = defaultdict(Counter), defaultdict(Counter)
    coverage, suppression, matched, completeness = Counter(), {}, set(), Counter()
    for a in rows:
        k = a[4], a[0]
        require(k in directory and k not in matched and a[-1] == PROCESSED and
                a[11] == directory[k]["capacity"], "directory scope")
        matched.add(k)
        require(a[32] in ("Yes","Partial","No","Data Not Available"), "sprinkler status")
        suppression[k] = a[32]
        coverage[a[32]] += 1
        for col, foot in PAIR.items():
            note = a[foot-1]
            require(not note or re.fullmatch(r"[0-9]{1,2}", note), "footnote domain")
            state = value_state(col,a[col-1],note)
            counts[h[col-1]][state] += 1
            if note:
                notes[h[col-1]][state + "_code_" + note] += 1
        completeness["staff_hours_and_turnover" if a[51] and a[55] else
                     "hours_only" if a[51] else "turnover_only" if a[55] else "neither"] += 1
    require(matched == directory.keys(), "incomplete provider coverage")
    return dict(states=dict(counts),notes=dict(notes),sprinklers=coverage,
                total_nursing_hours_and_turnover=completeness), suppression


def fire_counts(row):
    if not row[11]:
        require(not row[9] and not any(row[22:40]), "missing cycle with components")
        return None
    require(date.fromisoformat(row[9]).isoformat() <= PROCESSED and row[11].isdigit() and
            all(t.isdigit() for t in row[22:40]), "fire source fields")
    require(sum(map(int,row[22:40])) == int(row[11]), "category totals")
    return int(row[11])


def survey(source, directory):
    h, rows = source
    public = read("web/nursing-cycle1-fire-summary.json", CYCLE)
    require(public["source_sha256"] == SOURCE["tbry-pc2d"][0] and
            public["public_nursing_sha256"] == DIRECTORY, "summary provenance")
    tracked, c1 = set(), {}
    buckets, category = defaultdict(Counter), Counter()
    for a in rows:
        key = a[4],a[0]
        cycle = a[6]
        require(key in directory and cycle in ("1","2","3") and (key,cycle) not in tracked
                and a[-1]==PROCESSED, "cycle identity")
        tracked.add((key,cycle))
        x = fire_counts(a)
        if cycle == "1":
            c1[key[1]] = x
        buckets[cycle]["missing" if x is None else "positive" if x else "zero"] += 1
        if x is not None:
            for idx in range(22,40):
                category[h[idx]] += int(a[idx])
    require(c1 == public["records"] and len(c1) == len(directory), "public fire summary parity")
    return dict(cycle_states=dict(buckets),category_fields=category,cycle1_exact_matches=len(c1))


def match(family,row,lookup):
    code = row[2]
    require(code in TAGS and code in lookup and
            family == ("health_citations" if code.startswith("F") else "fire_citations")
            and row[3] == lookup[code][4] and row[4] == lookup[code][3], "tag family or meaning mismatch")
    require(date.fromisoformat(row[0]).isoformat() <= PROCESSED, "future survey")


def tags(root, source, directory, suppression):
    lookup = {a[0]+a[1]:a for a in source[1]}
    require(len(lookup) == 643 and TAGS.keys() <= lookup.keys(), "unique descriptions")
    require(sha(root/"manifest.json") == PACK, "regulatory pack")
    manifest = json.loads((root/"manifest.json").read_bytes())
    require(len(manifest["shards"]) == 415 and manifest["directory_sha256"] == DIRECTORY, "pack identity")
    matched, counters, providers = set(), Counter(), defaultdict(set)
    dates, total, paired = defaultdict(list), Counter(), Counter()
    for bucket,pin in sorted(manifest["shards"].items()):
        raw = (root/"shards"/(bucket+".json")).read_bytes()
        require(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"], "shard bytes")
        shard = json.loads(raw)
        require(shard["bucket"] == bucket, "bucket")
        for ccn,rec in shard["records"].items():
            key = bucket.split("-")[0],ccn
            require(key in directory and key not in matched and
                    bucket == key[0]+"-"+str(sum(map(ord,ccn))%8), "provider identity")
            matched.add(key)
            for family in ("fire_citations","health_citations"):
                total[family] += len(rec[family])
                for row in rec[family]:
                    code = row[2]
                    if code not in TAGS:
                        continue
                    match(family,row,lookup)
                    for group in (code,TAGS[code],"any_selected_tag"):
                        providers[group].add(key)
                        counters[group] += 1
                        dates[group].append(row[0])
    require(matched == directory.keys() and total == {"fire_citations":200387,"health_citations":418682}
            and TAGS.keys() <= providers.keys(), "complete retained scope")
    for k in providers["sprinkler"]:
        paired[suppression[k]] += 1
    return dict(scope=total,selected={k:dict(rows=counters[k],providers=len(v),first=min(dates[k]),
                     last=max(dates[k])) for k,v in sorted(providers.items())},
                sprinkler_tag_provider_edition_status=paired,
                groups={t:list(v) for t,v in TOPICS.items()})


def audit(archive, pack):
    require(sha(archive)==ARCHIVE, "exact October archive")
    d = read("web/public-directory/nursing.json",DIRECTORY)
    directory = {(x["state"],x["ccn"]):x for x in d["records"]}
    require(len(directory) == len(d["records"]) == 14686, "unique directory")
    with ZipFile(archive) as z:
        windows = periods(member(z,"qmdc-9999")[1])
        staff_report, suppression = staff(member(z,"4pq5-n9py"),directory)
        counts = survey(member(z,"tbry-pc2d"),directory)
        matched = tags(pack,member(z,"tagd-9999"),directory,suppression)
    return dict(edition="2026-10-28",processing=PROCESSED,source_zip=ARCHIVE,source_members=SOURCE,
                directory_sha256=DIRECTORY,pack_sha256=PACK,summary_sha256=CYCLE,
                staffing_intervals=windows,provider_measures=staff_report,fire_summary=counts,
                public_tag_review=matched,public_admission=False,azure_writes=0,raw_rows_saved=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("pack",type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.archive,args.pack),sort_keys=True))
