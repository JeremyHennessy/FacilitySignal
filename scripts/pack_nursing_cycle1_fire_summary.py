"""Produce only the approved cycle-1 institutional token from exact source bytes.

Pure offline transformation. No network, CLI, file writer, or release switch.
Calling code owns a separately reviewed public-source display-candidate run.
"""
import csv
import io
import json

from scripts import qualify_nursing_cycle1_fire_summary as q

C1_STATES = {"blank": 3, "reported_zero": 2506, "reported_positive": 12177}


def build_addendum(raw, directory_bytes, admission, *, pins=q.EXACT, states=C1_STATES):
    audit = q.qualify(raw, directory_bytes, admission, pins)
    q.require(audit["cycle_1_count_states"] == states, "Exact cycle-1 count-state totals drifted")
    prior = q.directory_ids(directory_bytes, pins)
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    records = {}
    for row in reader:
        if row["Inspection Cycle"] != "1":
            continue
        ccn = row["CMS Certification Number (CCN)"]
        token = row[q.FIELD].strip()
        q.require(ccn in prior and row["State"] == prior[ccn] and ccn not in records,
                  "Exact cycle-1 release keys drifted")
        records[ccn] = None if token == "" else int(token.split(".", 1)[0])
    q.require(set(records) == set(prior) and len(records) == pins.directory_rows, "Release cohort drifted")
    public = {"format_version": 1, "dataset": q.DATASET, "release": q.RELEASE,
              "processing_date": q.PROCESSING, "cycle": 1,
              "field": q.FIELD, "source_sha256": pins.source_sha256,
              "public_nursing_sha256": pins.directory_sha256, "records": records}
    return (json.dumps(public, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")
