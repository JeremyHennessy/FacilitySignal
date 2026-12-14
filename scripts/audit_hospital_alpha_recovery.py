"""Read only the pinned FY2024 RPT and alpha members in a private workspace.

Use --receipts DIR (original Actions ZIPs named a<ID>.zip) for receipt
reconciliation, or --archive ZIP for a publisher-only replay. Use both plus
--restored DIR and optionally --extension SQLITE for private comparisons.
--profile-numeric also checks the seven already restored shards for the
corroborated cohort only. No network, numeric ZIP member parsing, raw exports,
expense assignment or public admission.
Receipt-only or publisher-only results exit 3. A bad input exits 2.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import csv
import json
from pathlib import Path
import sqlite3
import zipfile

from scripts import qualify_irf_hcris_relationship as original
from scripts import qualify_hcris_three_way as three
from scripts import hospital_alpha_selector as selector
from scripts import profile_hospital_property_cells as cells
from scripts.audit_hospital_hcris_restored_numeric import (
    ROOT, PARENT, SOURCE, TOTAL, digest, open_db, pinned_json, require,
)
from scripts.qualify_hcris_provider_period import directory_index

RECEIPTS = {
    15134949506: ("hcris-form-receipt.json", "0d12b6ab640f9d3fa1f79831ad0b6f0c61b14395db2a8198543f44c8451020aa"),
    15137739706: ("large-numeric-receipt.json", "9ac46bb50e3fe50578d49f3ba84e4473aa453cd70798499e96b5ca0de58addbd"),
    15133255742: ("extension-recovery.json", "6639cb762e9697d77f23ecfcccab6d77a50d2a09ecc86df92ab023ed77396975"),
}
EXTENSION = "4090f140a45bdee990a0669e357d6d8d4672aff829ff0e52fb8f34e2e5d7e9bf"
ALPHA = 3763488


def receipt(folder, artifact):
    name, pin = RECEIPTS[artifact]
    path = folder / f"a{artifact}.zip"
    require(digest(path) == pin, "receipt ZIP hash")
    with zipfile.ZipFile(path) as z:
        require(z.namelist() == [name], "unexpected receipt member")
        return json.loads(z.read(name))


def capacity_scope(prior):
    directory, identity = directory_index(ROOT, "hospital")
    require(identity == prior["directory"], "directory edition")
    capacity = ROOT / "web/hcris-capacity/hospital.json"
    require(digest(capacity) == "48691c4574b372eed3dd50b17b75b04cbeb48b4c1e03f4789d57c4ce8554e3d5", "capacity")
    records = json.loads(capacity.read_bytes())["records"]
    ids = {r["report_key"] for r in records}
    require(len(ids) == len(records) == prior["nonconflicting_three_way_candidate_reports"] == 3561
            and all(directory[r["ccn"]][r["state"]] == 1 for r in records), "capacity cohort")
    return directory, records


def reconcile(folder):
    inv = pinned_json(ROOT / "research/azure_archive_inventory_20261126.json",
                      "1b788ddeb02810d829e781aead0951f52b5e6c2e")
    prior = pinned_json(ROOT / "research/hcris_three_way_candidates_20261126.json",
                        "bddd4c5fa098d940f48757443ce7fc8417e0adc6")["forms"]["hospital"]
    ext = pinned_json(ROOT / "research/azure_extension_recovery_pin_20261126.json",
                      "1ffce7f894fae7589b4072e6c234292295ffd342")["source_log_results"]["FS-056"]
    index, numeric, extension = (receipt(folder, n) for n in RECEIPTS)
    pins = {p["key"]: p for p in inv["receipts"] if p["source_sha256"] == SOURCE}
    require(len(pins) == 8 and index["key"] == numeric["source_index_key"] == PARENT, "source set")
    parent = pins[PARENT]
    require(index["publisher"]["bytes"] == original.ZIP_BYTES and SOURCE == original.ZIP_HASH
            == prior["publisher_archive_sha256"] == numeric["source_sha256"], "edition")
    for r in [index, *numeric["receipts"]]:
        p = pins[r["key"]]
        require(r["source_sha256"] == r["publisher"]["sha256"] == SOURCE and r["files"] == p["files"]
                and r["status"] == "COMPLETE" and r["sha256_readback"] is True
                and r["public_promotion"] is False and r["summary"]["alpha_values_retained"] == 0,
                "original receipt lineage")
    s = index["summary"]
    year = s["annual_partitions"]["2024"]
    require(year["report_width_counts"] == {"18": 6113} and s["stored_rows"] == 6113
            and s["report_metadata_fields_retained"] == ["source_year", "report_key", "ordinal"],
            "parent schema")
    for kind, suffix, rows in (("alpha", "alpha", ALPHA), ("numeric", "nmrc", TOTAL)):
        member = year["child_tables"][kind]
        require(member["rows"] == rows and member["reports_with_cells"] == 6113 and
                (member["uncompressed_bytes"], member["zip_crc32"]) ==
                original.MEMBERS[f"HOSP10_2024_{suffix}.csv"], "child coverage")
    require(numeric["status"] == "COMPLETE" and numeric["all_shard_sha256_readback"] is True
            and not numeric["public_promotion"] and len(numeric["receipts"]) == numeric["shards"] == 7
            and numeric["source_index_sha256"] == next(f["sha256"] for f in parent["files"]
                                                       if f["path"] == "projection.sqlite3"), "numeric pins")
    end = 0
    signs = Counter()
    for r in sorted(numeric["receipts"], key=lambda x: x["summary"]["ordinal_start"]):
        p, q = pins[r["key"]], r["summary"]
        require(q["ordinal_start"] == p["ordinal_start"] == end + 1 and q["ordinal_end"] == p["ordinal_end"]
                and q["stored_rows"] == p["observations"] == p["ordinal_end"] - end
                and q["source_index_sha256"] == p["parent_database_sha256"] == numeric["source_index_sha256"]
                and q["source_year"] == "2024" and q["units_interpreted"] is False
                and q["coordinate_review_rows"] == q["numeric_syntax_review_rows"] == q["unresolved_parent_rows"] == 0,
                "shard coverage")
        signs.update(q["retained_value_states"])
        end = p["ordinal_end"]
    require(end == numeric["retained_numeric_rows"] == TOTAL
            and dict(signs) == year["child_tables"]["numeric"]["value_states"], "whole member")
    require(extension["status"] == "COMPLETE" and extension["sqlite_integrity"] == "passed"
            and extension["database_sha256"] == EXTENSION and extension["pointer_verified"] is True
            and ext["rows"] == 6109 and ext["source_sha256"] == prior["puf_sha256"], "extension")
    require(digest(ROOT / "scripts/hospital_alpha_selector.py") ==
            "558676676fff081c32a9a9283ea08c30e3abc51b578e1b1e8f82b2999d9f1ede", "reviewed selector")
    directory, records = capacity_scope(prior)
    result = dict(status="RECEIPTS_VERIFIED_PRIVATE_INPUTS_REQUIRED", artifacts=list(RECEIPTS),
                  report_keys=s["stored_rows"], numeric_rows=end, numeric_shards=7,
                  numeric_value_states=dict(signs), alpha_rows_screened_historically=ALPHA,
                  alpha_values_retained_in_index_and_shards=0, capacity_report_keys=len(records),
                  selected_puf_reports=ext["rows"], public_serving_allowed=False,
                  native_accepted=False, alpha_member_replayed=False, numeric_member_opened=False,
                  monetary_scale_qualified=False, facility_financial_attribution=False)
    return result, parent, prior, directory, records


def read_parent(restored, parent):
    with closing(open_db(restored, parent)) as db:
        index = db.execute("SELECT report_key,ordinal,alpha_rows,numeric_rows FROM reports "
                           "WHERE source_year='2024' ORDER BY ordinal").fetchall()
    require(len(index) == 6113 and sum(x[2] for x in index) == ALPHA and sum(x[3] for x in index) == TOTAL,
            "parent population")
    require([x[1] for x in index] == list(range(1, 6114)), "parent ordinals")
    return index


def capacity_match(records, headers, fields, puf=None):
    for row in records:
        k, provider, state = row["report_key"], row["ccn"], row["state"]
        require(k in headers and headers[k][0] == provider and fields[k]["state"] == [state]
                and fields[k]["ccn"] == [provider], "capacity identity")
        if puf is not None:
            require(k in puf and puf[k][:2] == (provider, state), "PUF identity")
        for i, name in enumerate(("begin", "end")):
            expected = original.formatted_date(row["period_" + name])
            dates = fields[k][name]
            require(len(dates) == 1 and expected is not None, "missing or duplicate date")
            values = [dates[0], headers[k][i+2]]
            if puf is not None:
                values.append(puf[k][i+2])
            require(all(three.documented_date(raw)[0] == expected for raw in values), "period conflict")
    return len(records)


# CMS-2552-10 Table 5. A line number alone is insufficient. Compare only
# complete base descriptions, ignoring case, spaces and & versus "and".
STANDARD_TEXT = {"00600":"maintenance and repairs", "00700":"operation of plant",
                 "00800":"laundry and linen service", "00900":"housekeeping", "01000":"dietary"}


def label_text_state(line, raw):
    if line not in STANDARD_TEXT or not raw.startswith(line) or "\n" in raw or "\r" in raw:
        return "unresolved_code_or_text"
    text = " ".join(raw[5:].lower().replace("&"," and ").split())
    return "standard_text_candidate" if text == STANDARD_TEXT[line] else "unresolved_code_or_text"


def measure_states(rows, ids, *, comparison=None):
    from scripts.qualify_hospital_cost import MEASURES, number
    states = {name: Counter() for name in MEASURES}
    seen = set()
    for key, raw in rows:
        if key not in ids:
            continue
        require(key not in seen, "duplicate measure record")
        seen.add(key)
        values = json.loads(raw)
        require(set(values) == set(MEASURES), "retained PUF measure schema")
        for name, value in values.items():
            if value is None:
                state = "stored_null_unresolved"
            else:
                parsed, state = number(value)
                require(parsed == value and state in ("zero", "positive", "negative"), "PUF literal")
            states[name][state] += 1
        if comparison is not None:
            comparison[key] = values
    require(seen == ids, "historical measure coverage")
    return {k:dict(v) for k,v in states.items()}


def note_label(states, row):
    report, sheet, line, col, raw = row
    if sheet != "A000000" or col != "00000" or line not in selector.STANDARD:
        return
    key = (report, line)
    if key in states:
        states[key] = "multiple_labels"
    elif not raw.strip():
        states[key] = "blank_label"
    elif raw.startswith(line) and raw[5:].strip() and "\n" not in raw and "\r" not in raw:
        states[key] = "standard_code_candidate"
    else:
        states[key] = "other_or_unresolved"


def recover(archive, restored, extension, parent, prior, directory, records, *, profile_numeric=False):
    require(not profile_numeric or (restored is not None and extension is not None and parent is not None),
            "numeric analysis requires verified private identity inputs")
    index = read_parent(restored, parent) if restored is not None else None
    original.pinned(archive)
    with zipfile.ZipFile(archive) as z:
        members = z.infolist()
        require(len(members) == 3 and {x.filename: (x.file_size, f"{x.CRC:08x}") for x in members}
                == original.MEMBERS, "ZIP members")
        headers = original.load_reports(z)
        if index is not None:
            require(list(headers) == [r[0] for r in index], "parent keys in exact RPT order")
        fields, counts = defaultdict(lambda: defaultdict(list)), Counter()

        labels, descriptions = {}, {}

        def observed():
            for row in original.alpha_rows(z, "HOSP10_2024_alpha.csv"):
                require(len(row) == 5 and row[0] in headers, "alpha parent or width")
                counts[row[0]] += 1
                if profile_numeric:
                    note_label(labels, row)
                    k = (row[0], row[2])
                    if row[1] == "A000000" and row[3] == "00000" and row[2] in selector.STANDARD:
                        descriptions[k] = ("multiple_labels" if k in descriptions else
                                           label_text_state(row[2], row[4]))
                name = selector.HEADER.get(tuple(row[1:4]))
                if name:
                    fields[row[0]][name].append(row[4])
                yield row
        out = selector.profile(headers, observed(), ALPHA)
        require(set(counts) == set(headers), "alpha parent population")
        if index is not None:
            require(counts == {r[0]: r[2] for r in index}, "parent alpha multiplicity")
    puf = None
    if extension is not None:
        require(extension.stat().st_size == 107786240 and digest(extension) == EXTENSION and
                not any(Path(str(extension) + s).exists() for s in ("-wal", "-shm", "-journal")), "extension pin")
        with closing(sqlite3.connect(extension.resolve().as_uri()+"?mode=ro&immutable=1", uri=True)) as db:
            require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "extension integrity")
            rows = db.execute("SELECT report_key,ccn,state,begin_raw,end_raw FROM hospital_cost_report").fetchall()
            if profile_numeric:
                # Ephemeral, within the authenticated replay only. Never attach PUF rows to out.
                comparison = {}
                out["retained_puf_measure_states"] = measure_states(
                    db.execute("SELECT report_key,measures_json FROM hospital_cost_report"),
                    {r["report_key"] for r in records}, comparison=comparison)
        puf = {key: tuple(values) for key, *values in rows}
        require(len(puf) == len(rows) == 6109, "PUF multiplicity")
        triple = three.assess({k: (v[0], v[2], v[3]) for k, v in headers.items()}, puf, fields, directory)
        require(all(value == prior[key] for key,value in triple.items()), "three-way replay")
        out["common_report_keys"] = triple["report_key_intersection"]
    out["capacity_period_matches"] = capacity_match(records, headers, fields, puf)
    if profile_numeric:
        inv = pinned_json(ROOT / "research/azure_archive_inventory_20261126.json",
                          "1b788ddeb02810d829e781aead0951f52b5e6c2e")
        shards = [v for v in inv["receipts"] if v["source_sha256"] == SOURCE and
                  v["kind"] == "supplemental_numeric"]
        require(len(shards) == 7 and len(records) == 3561 and triple["candidate_reports_in_period_conflicts"] == 0,
                "financial cohort scope")
        for line in selector.STANDARD:
            observed_counts = Counter(state for (_, code), state in labels.items() if code == line)
            require(observed_counts["standard_code_candidate"] ==
                    out["labels_by_line"][line].get("matching_standard_code_candidate", 0),
                    "inconsistent cost center prefix count")
        out["archive_profile"] = cells.profile(restored, parent, shards, expected_rows=TOTAL,
                                               expected_reports=6113,
                                               recovery=({r["report_key"] for r in records}, labels),
                                               descriptions=descriptions, matched_puf=comparison)
    out.update(status="PRIVATE_AGGREGATE_PROFILE_ONLY" if index is not None else
               "PUBLISHER_PROFILE_ONLY_PRIVATE_INDEX_REQUIRED", archive_sha256=SOURCE,
               alpha_member_replayed=True, index_replayed=index is not None,
               extension_replayed=extension is not None, numeric_member_opened=False,
               monetary_scale_qualified=False, facility_financial_attribution=False,
               azure_writes=0)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("receipts", "archive", "restored", "extension"):
        p.add_argument("--" + name, type=Path)
    p.add_argument("--profile-numeric", action="store_true")
    a = p.parse_args()
    try:
        require(not a.profile_numeric or all((a.archive, a.receipts, a.restored, a.extension)),
                "numeric profile needs all inputs")
        if a.receipts is not None:
            result, *scope = reconcile(a.receipts)
        else:
            require(a.archive is not None and a.restored is None and a.extension is None,
                    "publisher only")
            prior = pinned_json(ROOT / "research/hcris_three_way_candidates_20261126.json",
                                "bddd4c5fa098d940f48757443ce7fc8417e0adc6")["forms"]["hospital"]
            result, scope = {}, (None, prior, *capacity_scope(prior))
        if a.archive is None:
            require(a.restored is None and a.extension is None, "missing publisher archive")
        else:
            require(a.restored is not None or a.extension is None, "missing parent index")
            result.update(recover(a.archive, a.restored, a.extension, *scope, profile_numeric=a.profile_numeric))
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, KeyError, sqlite3.Error, zipfile.BadZipFile, csv.Error):
        p.exit(2, "Pinned hospital input verification failed. No financial output.\n")
    return 3 if a.restored is None else 0


if __name__ == "__main__":
    raise SystemExit(main())
