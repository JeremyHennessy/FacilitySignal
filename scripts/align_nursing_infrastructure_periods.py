"""Private, offline audit of all 20 infrastructure tags against dated source evidence.

Use only the exact authorized October source archive, private companion and
sidecar. Do not export rows or assign a historical citation to a reported
organization. A stated association start supplies no end date.
"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile

from build_combined import require, sha
from scripts import nursing_original_field_projection as orig
from scripts import qualify_nursing_operations as ops
from scripts import reconcile_nursing_reported_roles as roles
from scripts import verify_nursing_original_indicator_candidate as pins


MANAGEMENT = "operational/managerial control"
START_PIN = "5577bdba3656cc85827c712cdc11b057ba8d5328e9dfe04479a5b6682b45f3d5"


def classify_start(survey, starts):
    """One result per citation. Do not multiply citations by role rows."""
    if not starts:
        return "no_reported_organization_management_row"
    if None in starts:
        return "at_least_one_missing_start"
    if min(starts) > survey:
        return "all_reported_starts_after_survey"
    if max(starts) > survey:
        return "reported_starts_on_both_sides"
    return "all_reported_starts_on_or_before_survey"


def period_state(survey, windows):
    if not windows:
        return "no_matched_report"
    require(all(a <= b for a,b in windows), "period order")
    ordered = sorted(windows)
    require(all(end < start for (_,end),(start,_) in zip(ordered,ordered[1:])), "overlapping periods")
    if survey < ordered[0][0]:
        return "before_earliest_period"
    if survey > ordered[-1][1]:
        return "after_latest_period"
    return "within_one_period" if any(a <= survey <= b for a,b in ordered) else "between_periods"


def management_starts(z, directory):
    require(z.namelist().count(roles.MEMBER) == 1, "ownership member count")
    raw = z.read(roles.MEMBER)
    require(hashlib.sha256(raw).hexdigest() == roles.old.PIN, "ownership member identity")
    rr = csv.DictReader(io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig",newline=""),strict=True)
    require(rr.fieldnames == roles.old.q.HEADER, "role columns")
    starts = defaultdict(list)
    h = hashlib.sha256()
    total = 0
    for ordinal,row in enumerate(rr,1):
        if row["Owner Type"].strip().casefold() != "organization":
            continue
        key = row["State"],row[roles.old.q.HEADER[0]]
        require(key in directory and row["Processing Date"] == roles.PROCESSED, "organization key")
        role = row[roles.old.q.HEADER[6]].casefold()
        dt = roles.association(row["Association Date"])
        value, state = roles.percentage(role,row["Ownership Percentage"])
        h.update((json.dumps([ordinal,dt,value,state],separators=(",",":"))+"\n").encode())
        total += 1
        if role == MANAGEMENT:
            starts[key].append(dt)
    require(ordinal == roles.old.ROWS and total == roles.old.STORED and len(starts) == 7858
            and h.hexdigest() == START_PIN, "organization and source date coverage")
    return starts


def flags(literal):
    require(len(literal)==7 and literal[1] in ("1","2","3") and set(literal[2:]) <= {"Y","N"},
            "indicator domain")
    return {"inspection_cycle":literal[1],
            "standard_complaint_infection":"".join(literal[2:5]),
            "idr_iidr":"".join(literal[5:])}


def audit(archive,companion,sidecar):
    require(sha(archive) == roles.ARCHIVE == pins.ARCHIVE_PIN, "archive identity")
    require(sha(sidecar) == "6a5eab110c19398951e70edb18a1d5f61181726ef84b44d7639c81664de1e020",
            "sidecar identity")
    require(sha(companion/"manifest.json") == pins.CANDIDATE_PIN, "companion identity")
    reader = orig.OriginalFieldProjection(companion,sidecar)
    keys,chains,periods = roles.references()
    with ZipFile(archive) as z:
        starts = management_starts(z,keys)
        lookup = {a[0]+a[1]:a for a in ops.member(z,"tagd-9999")[1]}
    require(len(lookup)==643 and len(ops.TAGS)==20 and len(ops.TOPICS)==8, "source tag scope")
    reviewed = json.loads((roles.ROOT/"research/product_data_utilization_20261201.json").read_bytes())
    prior = reviewed["nursing_infrastructure_and_operating_periods_20261214"]["evidence"]["public_tag_review"]
    require({k:list(v) for k,v in ops.TOPICS.items()}==prior["groups"],"exact released tag groups")
    seen = set()
    positions = {family:set() for family in pins.MEMBERS}
    counts = defaultdict(lambda:defaultdict(Counter))
    providers = defaultdict(set)
    for bucket,meta in reader.base["shards"].items():
        public = orig.pinned_json(pins.BASE/"shards"/(bucket+".json"),meta)
        private = orig.pinned_json(companion/"shards"/(bucket+".json"),reader.manifest["shards"][bucket])
        require(public["bucket"] == private["bucket"] == bucket and
                public["records"].keys()==private["records"].keys(),"unmatched shard")
        for ccn,rec in public["records"].items():
            key = bucket.split("-")[0],ccn
            require(key not in seen and key in keys and reader.providers[ccn]["state"]==key[0]
                    and bucket==key[0]+"-"+str(sum(map(ord,ccn))%8),"cross-provider mismatch")
            seen.add(key)
            for family,(_,_,bound) in pins.MEMBERS.items():
                for row,raw in zip(rec[family],private["records"][ccn][family],strict=True):
                    require(type(raw[0]) is int and 1<=raw[0]<=bound and raw[0] not in positions[family],
                            "wrong source position")
                    positions[family].add(raw[0])
                    if row[2] not in ops.TAGS:
                        continue
                    ops.match(family,row,lookup)
                    survey = date.fromisoformat(row[0]).isoformat()
                    fields = flags(raw)
                    fields.update(management_start=classify_start(survey,starts.get(key,[])),
                                  fiscal_period=period_state(survey,periods.get(key,[])),
                                  reported_chain="reported" if key in chains else "not_reported",
                                  correction_date_state=row[9])
                    for topic in ("any_selected_tag",ops.TAGS[row[2]]):
                        providers[topic].add(key)
                        for field,value in fields.items():
                            counts[topic][field][value] += 1
    require(seen==keys and all(len(positions[k])==pins.MEMBERS[k][2] for k in positions),"complete source coverage")
    require(set(counts)==set(ops.TOPICS)|{"any_selected_tag"},"topic coverage")
    for topic,table in counts.items():
        summary = prior["selected"][topic]
        require(len(providers[topic])==summary["providers"] and len(table)==7 and
                all(sum(t.values())==summary["rows"] for t in table.values()),"topic parity")
    for field,distribution in counts["any_selected_tag"].items():
        require(sum((counts[t][field] for t in ops.TOPICS),Counter())==distribution,"topic partition mismatch")
    return dict(edition="2026-10-28",archive_sha256=roles.ARCHIVE,companion_sha256=pins.CANDIDATE_PIN,
                pack_sha256=pins.BASE_PIN,role_sha256=roles.old.PIN,capacity_sha256=roles.PERIODS,
                start_fields_sha256=START_PIN,counts=counts,rows=62315,provider_records=12839,
                grain="One dated source citation per group. Topic totals partition the same overall rows.",
                public_admission=False,organization_attribution=False,remediation_verified=False,
                azure_writes=0,source_rows_emitted=0)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","companion","sidecar"):
        parser.add_argument(name,type=Path)
    args=parser.parse_args()
    try:
        result=audit(args.archive,args.companion,args.sidecar)
    except Exception:
        raise SystemExit("Temporal audit failed closed. No source rows emitted.") from None
    print(json.dumps(result,sort_keys=True,indent=2))
