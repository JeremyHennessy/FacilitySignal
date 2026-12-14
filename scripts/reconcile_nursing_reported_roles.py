"""Offline FS-039 role and period reconciliation. No names or row outputs.

Read the authorized October ZIP or the retained organizational projection.
Keep the publisher's eight distinct forms of financial interest separate.
No entity resolution, property title or spend attribution is attempted.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
from datetime import date, datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sqlite3
from zipfile import ZipFile

from build_combined import require, sha
from scripts import archive_nursing_ownership as old

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "b456ceebba420790142cd833988bbf93e17b7610791a2ba3af6217b6d2b6df28"
MEMBER = "y2hd-n93e_2026-10-01_NH_Ownership_Oct2026.csv"
RECEIPT = "53a41d21ffb2082afe89735d07ab958236a5874da3b9e4c027e6ea608ceb13eb"
DIRECTORY = "36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce"
CHAIN = "93c9c581f78511e79a22255524c14f2b34a62545598a8633eea6bb6efab22322"
PERIODS = "fb710c1ad8d8bdc94f0d42717c91b2a5ad7285bcb1cb6e2de9055faf5de3035f"
PROCESSED = "2026-10-01"


def read(path, pin):
    raw = (ROOT / path).read_bytes()
    require(sha256(raw).hexdigest() == pin, "unpinned source")
    return json.loads(raw)


def receipt():
    return read("research/fs039_nursing_ownership_archive_receipt_20261126.json", RECEIPT)["receipt"]


def association(value):
    if value == "NO DATE PROVIDED":
        return None
    require(re.fullmatch(r"since [0-9]{2}/[0-9]{2}/[0-9]{4}", value) is not None, "association shape")
    dt = datetime.strptime(value, "since %m/%d/%Y").date().isoformat()
    require(dt <= PROCESSED, "date after processing")
    return dt


def percentage(role, text):
    require(role in old.q.ROLES, "unexpected role")
    if role not in old.PERCENT_ROLES:
        require(text == "NOT APPLICABLE", "percentage outside documented role")
        return None, "not_applicable"
    if text == "NO PERCENTAGE PROVIDED":
        return None, "not_provided"
    require(re.fullmatch(r"(?:[5-9]|[1-9][0-9]|100)%", text) is not None, "percentage bounds")
    return int(text[:-1]), "reported_percent"


def chain_keys(chain, keys):
    groups = {group:n for group, label, n in chain["groups"]}
    rows = chain["members"]
    require(None not in groups and len(groups) == len(chain["groups"]) and len(keys) == len(rows)
            and {(st,ccn) for ccn,st,group in rows} == keys
            and Counter(group for _,_,group in rows if group is not None) == groups, "chain membership")
    return {(st,ccn) for ccn,st,group in rows if group is not None}


def references():
    directory = read("web/public-directory/nursing.json", DIRECTORY)
    chain = read("web/nursing-chain-evidence.json", CHAIN)
    financial = read("web/hcris-capacity/snf.json", PERIODS)
    keys = {(x["state"], x["ccn"]) for x in directory["records"]}
    members = chain_keys(chain, keys)
    require(directory["release"] == old.RELEASE and len(keys) == 14686
            and chain["directory_sha256"] == DIRECTORY and chain["release"] == old.RELEASE, "directory or chain")
    periods = defaultdict(list)
    for r in financial["records"]:
        start, end = r["period_begin"], r["period_end"]
        require(date.fromisoformat(start) <= date.fromisoformat(end), "period order")
        periods[r["state"], r["ccn"]].append((start, end))
    require(financial["form"] == "snf" and len(financial["records"]) == 13408, "capacity scope")
    return keys, members, periods


def bridge(db, summary):
    directory, members, periods = references()
    roles, covered, ids, by_provider = Counter(), defaultdict(set), set(), defaultdict(set)
    literal_states, partition, hashes = Counter(), Counter(), sha256()
    previous = 0
    # Preserve ordinal and multiplicity. Hash all originally stored columns,
    # including exact organizational spelling, never the excluded source rows.
    for item in db.execute("""SELECT o.*, l.association_text,l.association_format,
                              l.percentage_text,l.percentage_format FROM organization_role o
                              JOIN source_field_literals l USING(source_ordinal) ORDER BY o.source_ordinal"""):
        (ordinal, ccn, st, name, role, pct, ps, dt, ds, proc, literal, fmt, value, shape) = item
        require(previous < ordinal <= old.ROWS and role in old.q.ROLES and name and
                (pct, ps, dt, ds, proc, literal, fmt) ==
                (None, "value_review", None, "date_review", PROCESSED, None, "other_text_review"),
                "unexpected retained record")
        previous = ordinal
        hashes.update((json.dumps(item, separators=(",",":"), ensure_ascii=False) + "\n").encode())
        key = st, ccn
        roles[role] += 1
        ids.add(key)
        by_provider[key].add(role)
        covered[role].add(key)
        literal_states[shape] += 1
        if value is not None:
            require(shape == "percent_marked_shape" and percentage(role, value)[1] == "reported_percent",
                    "stored share shape")
        else:
            require(shape == ("other_text_review" if role in old.PERCENT_ROLES else "outside_dictionary_role_missing"),
                    "non-value shape")
        partition[("directory" if key in directory else "unmatched") +
                  ("_chain" if key in members else "_no_chain") +
                  ("_period" if key in periods else "_no_period")] += 1
    require(roles == summary["source_reported_roles"] and sum(roles.values()) == old.STORED
            and literal_states == summary["literal_evidence"]["percentage_format_counts"]
            and len({ccn for st, ccn in ids}) == summary["distinct_source_ccns"], "retained population")
    exact = directory & ids
    return dict(organization_role_rows=old.STORED, projected_columns_sha256=hashes.hexdigest(),
                exact_directory_providers=len(exact), unmatched_role_provider_keys=len(ids - directory),
                directory_providers_without_organization_rows=len(directory - ids),
                also_reported_chain_members=len(exact & members),
                also_historical_capacity_providers=len(exact & periods.keys()),
                historical_reports=sum(len(periods[k]) for k in exact if k in periods),
                multi_role_providers=sum(len(by_provider[k]) > 1 for k in exact),
                exact_providers_by_reported_role={k:len(v & directory) for k,v in sorted(covered.items())},
                source_row_partition=dict(partition), stored_literal_status=dict(literal_states))


def temporal_state(dt, start, end):
    # A start date cannot establish that an association lasted through a period.
    if dt is None:
        return "start_unreported"
    if dt > end:
        return "began_after_period"
    return "began_within_period" if dt >= start else "began_before_period"


def audit(archive):
    require(archive.is_file() and archive.stat().st_size == 37083011 and sha(archive) == ARCHIVE, "ZIP")
    with ZipFile(archive) as z:
        require(z.namelist().count(MEMBER) == 1 and z.getinfo(MEMBER).file_size == 57955787, "member")
        raw = z.read(MEMBER)
    require(sha256(raw).hexdigest() == old.PIN, "ownership member")
    def stream():
        return io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8-sig", newline="")
    rec = receipt()
    require(rec["source_sha256"] == old.PIN and rec["publisher"]["released"] == old.RELEASE, "edition")
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("PRAGMA foreign_keys=ON")
        summary = old.q.project(stream(), old.ROWS, db)
        old.verify_projection(summary)
        require(old.retain_literals(stream(), db, old.ROWS) == rec["summary"]["literal_evidence"], "archived shapes")
        info = bridge(db, rec["summary"])
        projected = {x[0]:x[1:] for x in db.execute("SELECT source_ordinal,ccn,state,role FROM organization_role")}
    directory, _, periods = references()
    dates, shares, pairs, share_roles, starts = Counter(), Counter(), Counter(), defaultdict(Counter), sha256()
    for n, row in enumerate(csv.DictReader(stream(), strict=True), 1):
        if n not in projected:
            require(row["Owner Type"].strip().casefold() != "organization", "omitted role")
            continue
        ccn, st, role = projected.pop(n)
        require((ccn,st,role) == (row[old.q.HEADER[0]], row["State"], row[old.q.HEADER[6]].casefold())
                and row["Processing Date"] == PROCESSED and row["Owner Type"].casefold() == "organization",
                "role key")
        dt = association(row["Association Date"])
        value, state = percentage(role, row["Ownership Percentage"])
        dates["reported_start" if dt else "not_provided"] += 1
        shares[state] += 1
        share_roles[role][state] += 1
        starts.update((json.dumps([n,dt,value,state], separators=(",",":")) + "\n").encode())
        if (st,ccn) in directory:
            for start, end in periods.get((st,ccn), ()):
                pairs[temporal_state(dt,start,end)] += 1
    require(not projected and n == old.ROWS and sum(shares.values()) == sum(dates.values()) == old.STORED,
            "source reconciliation")
    return dict(publisher_sha256=old.PIN, archive_sha256=ARCHIVE, receipt_sha256=RECEIPT,
                directory_sha256=DIRECTORY, chain_sha256=CHAIN, capacity_sha256=PERIODS,
                association=dates, percentage=shares, by_role=dict(share_roles),
                role_report_pairs=pairs, recovered_field_digest=starts.hexdigest(),
                logical_projection=info, individual_rows_retained=0, public_admission=False,
                azure_reads=0, azure_writes=0, property_title_verified=False, expense_attribution=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    try:
        print(json.dumps(audit(parser.parse_args().archive), sort_keys=True))
    except Exception:
        raise SystemExit("FS-039 source reconciliation failed. No row output.") from None
