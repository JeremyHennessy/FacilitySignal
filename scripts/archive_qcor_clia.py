"""Private exact-edition QCOR CLIA 2567 factual projection.
Preserves workbook ordinals and scoped survey keys; never archives names,
addresses, descriptions, narratives, or the source workbook. Not a property,
current compliance, or public publication assertion.
"""
import argparse
from collections import Counter
from contextlib import closing
from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile

import openpyxl
import azure_national_archive as a
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage
from scripts import azure_verified_extension as ext
from scripts import qualify_qcor_clia_workbook as source
from scripts.qualify_cms_public_notices import STATES

ROOT = Path(__file__).resolve().parents[1]
KEY = "cms-qcor-clia-2567"
DIGEST = "38231292777ec333da8db8055a6b92dc7881cc4083d661564dc5b2f8ebd26d0f"
PROOF = ROOT / "research/qcor_clia_qualification_receipt_20261203.json"
LIMIT = ("Historical CLIA workbook source observations. Scoped CLIA identifiers and survey keys "
         "are not confirmed sites; memo is not a citation. No CCN equivalence. Date is survey date, "
         "not correction or current compliance. Unqualified state values omitted. Raw survey/tag type literals and descriptive fields held; row_kind is a derived classification. "
         "No facility names, addresses, descriptions, narratives, or public redistribution.")
COLS = ("source_ordinal", "reported_clia_id", "survey_event", "survey_date",
        "deficiency_tag", "row_kind", "reported_state", "state_status")


def digest(rows):
    return hashlib.sha256(a.encode(rows)).hexdigest()


def proof():
    p = json.loads(PROOF.read_text())
    q = p["qualification"]
    require(p["qualification_run"] == 47163680195 and p["qualification_job"] == 144457782392
            and p["candidate_sha"] == "51eb10d9fc0012597f26f197885928c3c2e314bf"
            and p["artifact_independent_rehash"] is True
            and p["artifact_sha256_independent"] == p["artifact_sha256_reported"]
                == "d852d35fd4ed7a94ef7e526b29ee494da5ba9e845cb5e7446a36fe08440068bf"
            and q["source"]["sha256"] == DIGEST and q["source"]["bytes"] == 65376623
            and q["status"] == "STRUCTURED_CONTRACT_QUALIFIED"
            and q["input_rows"] == q["qualified_in_memory_rows"] == 187643
            and q["mapping_complete"] and q["rejected_rows"] == q["blank_rows"] == 0
            and q["identifier_namespace"] == "CLIA"
            and q["azure_writes"] == q["retained_row_level_records"] == q["retained_narratives"] == 0
            and q["public_promotion"] is False, "exact workbook qualification pin")
    return q


def safe_state(value):
    if value is None or value == "":
        return None, "missing"
    if isinstance(value, str) and value.strip() in STATES:
        return value.strip(), "qualified_postal_code"
    return None, "unqualified_literal"


def validate(rows, q):
    kinds, states, statuses = Counter(), Counter(), Counter()
    providers, events, tagged = set(), set(), set()
    exact = Counter()
    # The exact qualified edition contains no blank or rejected rows.
    require(q["blank_rows"] == 0 and q["rejected_rows"] == 0
            and q["input_rows"] == q["qualified_in_memory_rows"] == len(rows),
            "observation population")
    for expected, row in enumerate(rows, 2):
        ordinal, clia_id, event, day, tag, kind, state, status = row
        require(ordinal == expected and isinstance(clia_id, str)
                and source.IDENTIFIER.fullmatch(clia_id) is not None, "ordinal/CLIA ID domain")
        require(isinstance(event, str) and len(event) <= 32
                and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*", event),
                "event key domain")
        require(date.fromisoformat(day).isoformat() == day, "survey date")
        require(tag is None or re.fullmatch(r"[A-Z][0-9]{4}", tag), "tag domain")
        require(kind in {"memo", "nonmemo_tag", "no_tag_reported"}, "row kind")
        if kind == "nonmemo_tag":
            require(tag is not None and not re.fullmatch(r"[A-Z]0000", tag),
                    "nonmemo tag")
        if kind == "no_tag_reported":
            require(tag is None, "missing tag")
        require(status in {"missing", "unqualified_literal", "qualified_postal_code"}
                and ((state in STATES) if status == "qualified_postal_code"
                     else state is None), "state scope")
        key = (clia_id, event, day)
        providers.add(clia_id); events.add(key); kinds[kind] += 1
        if kind == "nonmemo_tag":
            tagged.add(key)
        if state is not None:
            states[state] += 1
        statuses[status] += 1
        exact[row[1:]] += 1
    require(dict(kinds) == q["row_kinds"] and len(providers) == q["distinct_clia_identifiers"]
            and len(events) == q["source_scoped_event_keys"]
            and len(tagged) == q["event_keys_with_nonmemo_tags"]
            and len(events - tagged) == q["event_keys_without_nonmemo_tags"],
            "source aggregate reconciliation")
    return {"source_observations": len(rows), "stored_rows": len(rows),
            "distinct_clia_identifiers": len(providers), "source_scoped_event_keys": len(events),
            "event_keys_with_nonmemo_tags": len(tagged), "event_keys_without_nonmemo_tags": len(events-tagged),
            "row_kinds": dict(sorted(kinds.items())), "reported_state_counts": dict(sorted(states.items())),
            "state_status_counts": dict(sorted(statuses.items())),
            "survey_date_min": min(r[3] for r in rows), "survey_date_max": max(r[3] for r in rows),
            "identical_projected_tuple_excess": sum(n-1 for n in exact.values()),
            "source_rows_removed_as_duplicates": 0, "confirmed_property_links": 0, "confirmed_facility_associations": 0,
            "names_addresses_narratives_retained": 0, "source_fields": q["header"],
            "field_presence_nonblank": q["field_presence_nonblank"], "retained_structured_fields": list(COLS),
            "held_source_fields": ["Facility Name","Street Address","City","ZIP","Survey Type",
                "Deficiency Description","Deficiency Tag Type","Statement of Deficiency Text (Part 1)",
                "Statement of Deficiency Text (Part 2)","Statement of Deficiency Text (Part 3)"], "public_promotion": False,
            "limits": LIMIT}


def project(path, q):
    # Compare independently produced aggregate fields before any retention.
    actual = source.inspect(path)
    require(actual == {k: q[k] for k in actual}, "workbook aggregate parity")
    book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        require(len(book.worksheets) == 1, "one source sheet")
        sheet = book.worksheets[0]; sheet.reset_dimensions()
        values = iter(sheet.iter_rows(values_only=True))
        header = tuple(next(values, ()))
        require(list(header) == q["header"], "exact workbook header")
        mapping = source.header_mapping(header)
        rows = []
        for ordinal, row in enumerate(values, 2):
            require(ordinal <= q["input_rows"] + 1 and len(row) <= len(header),
                    "exact row bound")
            clia_id, event, day, kind = source.classify(row, mapping)
            value = row[mapping["tag"]]
            tag = str(value).strip().upper() if value is not None else ""
            state, status = safe_state(row[header.index("State/Territory")])
            rows.append((ordinal, clia_id, event, day, tag or None, kind, state, status))
        validate(rows, q)
        return rows
    finally:
        book.close()


def write(rows, path):
    require(not path.exists(), "fresh projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,
          reported_clia_id TEXT NOT NULL, survey_event TEXT NOT NULL, survey_date TEXT NOT NULL,
          deficiency_tag TEXT, row_kind TEXT NOT NULL, reported_state TEXT, state_status TEXT NOT NULL)""")
        with db:
            db.executemany("INSERT INTO observations VALUES(?,?,?,?,?,?,?,?)", rows)


def read(path, q):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                == {"observations"}, "table scope")
        require(tuple(x[1] for x in db.execute("PRAGMA table_info(observations)")) == COLS,
                "column scope")
        rows = db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()
    return rows, validate(rows, q)


def independent(store, national, root, q):
    rec = storage.existing(store, KEY, DIGEST)
    require(rec is not None and rec["base_receipt_sha256"] == national["receipt_sha256"],
            "archive lineage")
    pins = {f["path"]: f for f in rec["files"]}; prefix = rec["payload_prefix"]
    db = root / "restored.sqlite3"; audit_path = root / "restored-audit.json"
    ext.fetch_verified(store, prefix+"/projection.sqlite3", pins["projection.sqlite3"], db)
    ext.fetch_verified(store, prefix+"/audit.json", pins["audit.json"], audit_path)
    audit = json.loads(audit_path.read_bytes())
    rows, summary = read(db, q)
    require(audit["publisher"] == rec["publisher"] and audit["projection_sha256"] == sha(db)
            and audit["projection_bytes"] == db.stat().st_size
            and summary == audit["summary"] == rec["summary"]
            and rec["publisher"]["sha256"] == DIGEST
            and rec["publisher"]["projected_rows_sha256"] == digest(rows),
            "restored projection parity")
    ext.unchanged(store, national)
    return rec


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--restore-sha256")
    args = p.parse_args(); stage = "preflight"
    try:
        require(not args.receipt.exists(), "fresh receipt")
        q = proof()
        a.run_key(os.environ); os.umask(0o077)
        store = storage.SourceAzure(os.environ)
        try:
            stage = "national_manifest"; national = storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="qcor-clia-") as td:
                root = Path(td); downloads = 0
                if args.restore_sha256:
                    require(args.restore_sha256 == DIGEST, "exact restore pin")
                elif storage.existing(store, KEY, DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),
                            "incomplete prior archive")
                    stage = "publisher_fetch_and_pin"
                    path = root / "source.xlsx"
                    meta = source.acquire(path); downloads = 1
                    require(all(meta[k] == q["source"][k] for k in ("url","bytes","sha256")),
                            "publisher edition changed")
                    stage = "field_projection"
                    rows = project(path, q); db = root / "projection.sqlite3"
                    write(rows, db); restored, summary = read(db, q)
                    require(restored == rows, "projected row parity")
                    meta.update({"kind":"qcor_clia_2567_workbook", "report_url":q["source"]["report_url"],
                                 "structural_qualification_run":47163680195,
                                 "projected_rows_sha256":digest(rows), "projection_schema":1,
                                 "source_workbook_retained":False,
                                 "source_use_scope":"Official public factual structured fields; private minimal projection; public reuse pending."})
                    audit = {"publisher":meta, "summary":summary, "projection_sha256":sha(db),
                             "projection_bytes":db.stat().st_size, "reuse_review":"pending", "limits":LIMIT}
                    stage = "immutable_archive_publish"
                    storage.publish(store, KEY, meta, db, audit, root, national)
                stage = "independent_archive_readback"
                rec = independent(store, national, root, q)
            out = {"status":"PASS", "source_sha256":DIGEST, "publisher_downloads":downloads,
                   "receipt":rec, "independent_sqlite_reconciliation":True,
                   "public_promotion":False}
            with args.receipt.open("xb") as f: f.write(a.encode(out))
            print("FACILITYSIGNAL_QCOR_CLIA_ARCHIVE", json.dumps(out,sort_keys=True),flush=True)
        finally:
            store.close()
    except Exception:
        p.exit(1, f"QCOR CLIA archive stopped at {stage}; no source values emitted or public acceptance.\n")


if __name__ == "__main__":
    main()
