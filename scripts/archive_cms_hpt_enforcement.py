"""R03/FS-169: archive official CMS hospital price-transparency enforcement history.

Retain the seven published source fields in private SQLite, preserving source
ordinals, repeated cases, action/date missingness and exact directory candidates.
No public promotion, penalty amount inference, current compliance or property merge.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

import azure_national_archive as a
import collect_registry as registry
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage
from scripts import azure_verified_extension as ext
from scripts import build_cms_qcor_hospital_regulatory as hospital
from scripts.qualify_hospital_cost import calendar

TITLE = "Hospital Price Transparency Enforcement Activities and Outcomes"
VERSION = "1d33e294-6eed-48eb-a073-0c3e09847526"
API = "https://data.cms.gov/data-api/v1/dataset/" + VERSION + "/data"
EXPECTED = 13355
MAX_BYTES = 10000000
KEY = "cms-hpt-enforcement-july-2026"
FIELDS = ("Case_ID", "Hosp_Name", "Hosp_Address", "City", "State", "Action", "Date_of_Action")
ACTIONS = {"Met Requirements", "Administrative Closure", "Warning Notice", "CAP Request",
           "Closure Notice", "CMP Notice", "Appealed"}
DICTIONARY = "https://data.cms.gov/sites/default/files/2024-08/cbd7aba9-85fd-4d9c-9250-4135dbcf5ad8/Hospital%20Price%20Transparency%20Enforcement%20Activities%20and%20Outcomes.pdf"
LIMITS = ("Source-specific historical enforcement action observations; Case_ID is a CMS investigation case, "
          "not a unique facility or deficiency. Exact name/address/city/state matches are directory candidates only. "
          "No current compliance, penalty balance, amount, ownership or physical-site conclusion. "
          "Private source projection; raw CSV not retained and public field promotion pending.")


def select(catalog):
    ds = [x for x in catalog.get("dataset", []) if x.get("title") == TITLE]
    require(len(ds) == 1 and ds[0].get("accessLevel") == "public", "catalog scope")
    d = ds[0]
    dist = d.get("distribution", [])
    versions = [x for x in dist if x.get("format", "").upper() == "API" and x.get("accessURL") == API]
    require(len(versions) == 1 and isinstance(versions[0].get("temporal"), str)
            and "2026-07" in versions[0]["temporal"], "pinned edition")
    period = versions[0]["temporal"]
    files = [x for x in dist if x.get("temporal") == period and x.get("downloadURL")
             and (x.get("format", "").upper() == "CSV" or x.get("mediaType") == "text/csv")]
    require(len(files) == 1, "CSV edition scope")
    url = registry.allowed(files[0]["downloadURL"])
    require(url.lower().endswith(".csv"), "CSV file type")
    return {"title": TITLE, "version": VERSION, "period": period, "api": API,
            "url": url, "modified": d.get("modified"), "license": d.get("license"),
            "dictionary": DICTIONARY, "zipped": False}


def fetch(meta, path):
    h = hashlib.sha256()
    n = 0
    with registry.response(meta["url"], "text/csv") as res, path.open("xb") as out:
        require(res.geturl() == meta["url"], "publisher URL changed")
        while chunk := res.read(1024 * 1024):
            n += len(chunk)
            require(n <= MAX_BYTES, "source size bound")
            h.update(chunk)
            out.write(chunk)
    require(n > 0 and sha(path) == h.hexdigest(), "source digest")
    return h.hexdigest(), n


def exact_key(name, address, city, state):
    # No fuzzy matching, street abbreviation expansion or entity coalescence.
    parts = tuple(" ".join(v.split()).casefold() for v in (name, address, city, state))
    return parts if all(parts) else None


def directory_map(docs):
    out = defaultdict(set)
    for source, doc in docs.items():
        for row in doc["records"]:
            key = exact_key(row["name"] or "", row["address"] or "", row["city"] or "", row["state"] or "")
            if key is not None:
                require(hospital.key_ok(row["ccn"], row["state"]), "directory identity")
                out[key].add((source, row["state"], row["ccn"]))
    return {k: sorted(v) for k, v in out.items()}


def restore_directories(store, national, root):
    docs = {}
    for source, (edition, count, digest) in hospital.DIRECTORIES.items():
        key = "web/public-directory/" + source + ".json"
        pin = national["files"][key]
        require(pin["sha256"] == digest, "directory archive edition")
        dest = root / (source + ".json")
        ext.fetch_verified(store, national["receipt"]["payload_prefix"] + "/" + key, pin, dest)
        doc = hospital.decode(dest.read_bytes())
        require(doc["source"] == source and doc["release"] == edition
                and doc["row_count"] == count == len(doc["records"]), "directory population")
        docs[source] = doc
    ext.unchanged(store, national)
    return directory_map(docs)


def row_facts(values, directory):
    require(len(values) == len(FIELDS)
            and all(type(x) is str and len(x) <= 512 and not any(ord(ch) < 32 and ch not in "\t\r\n" for ch in x)
                    for x in values), "structured source row bounds")
    case, name, address, city, state, action, raw_date = values
    act = action.strip()
    category = act if act in ACTIONS else "not_reported" if not act else "unqualified_literal"
    day, date_state = calendar(raw_date)
    key = exact_key(name, address, city, state)
    candidates = directory.get(key, []) if key is not None else []
    match_state = "missing_identity_fields" if key is None else "no_exact_candidate" if not candidates else "single_exact_candidate" if len(candidates) == 1 else "multiple_exact_candidates"
    digest = hashlib.sha256(a.encode(list(values))).hexdigest()
    return digest, category, day.isoformat() if day is not None else None, date_state, match_state, candidates


def project(path, db_path, directory, expected, encoding, api_fields):
    require(not db_path.exists(), "new projection")
    with closing(sqlite3.connect(db_path)) as db, path.open("r", encoding=encoding, newline="") as src:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""CREATE TABLE observations(
            ordinal INTEGER PRIMARY KEY, source_row_sha256 TEXT NOT NULL,
            case_id TEXT NOT NULL, hospital_name TEXT NOT NULL, hospital_address TEXT NOT NULL,
            city TEXT NOT NULL, state TEXT NOT NULL, action TEXT NOT NULL, action_date_raw TEXT NOT NULL,
            action_category TEXT NOT NULL, action_date_iso TEXT, action_date_state TEXT NOT NULL,
            association_state TEXT NOT NULL);
            CREATE TABLE directory_candidates(
            ordinal INTEGER NOT NULL REFERENCES observations(ordinal), source TEXT NOT NULL,
            state TEXT NOT NULL, ccn TEXT NOT NULL, PRIMARY KEY(ordinal,source,state,ccn));""")
        reader = csv.DictReader(src, strict=True)
        header = reader.fieldnames or []
        mapping = {x.strip().casefold(): x for x in header}
        require(len(header) == len(mapping) == len(FIELDS)
                and set(mapping) == {x.casefold() for x in FIELDS}
                and set(mapping) == {x.strip().casefold() for x in api_fields}, "CSV/API field scope")
        n = 0
        with db:
            for n, row in enumerate(reader, 1):
                require(n <= expected and None not in row and all(v is not None for v in row.values()), "source width/count")
                values = tuple(row[mapping[f.casefold()]] for f in FIELDS)
                digest, category, day, date_state, match_state, candidates = row_facts(values, directory)
                db.execute("INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (n, digest, *values, category, day, date_state, match_state))
                db.executemany("INSERT INTO directory_candidates VALUES (?,?,?,?)", [(n, *x) for x in candidates])
        require(n == expected, "exact source count")
    return reconcile(db_path, directory, expected)


def reconcile(db_path, directory, expected):
    with closing(readonly(db_path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                == {"observations", "directory_candidates"}, "private projection scope")
        links = defaultdict(list)
        for ordinal, source, state, ccn in db.execute("SELECT ordinal,source,state,ccn FROM directory_candidates ORDER BY ordinal,source,state,ccn"):
            links[ordinal].append((source, state, ccn))
        fields, actions, dates, associations = Counter(), Counter(), Counter(), Counter()
        row_hashes, cases = set(), set()
        n = 0
        for n, row in enumerate(db.execute("SELECT * FROM observations ORDER BY ordinal"), 1):
            ordinal, digest, *rest = row
            values = tuple(rest[:7])
            actual = row_facts(values, directory)
            require(ordinal == n and (digest, *rest[7:], links.pop(n, [])) == actual, "independent row and candidate reconciliation")
            for k, v in zip(FIELDS, values):
                if not v.strip():
                    fields[k] += 1
            if values[0].strip():
                cases.add(values[0])
            row_hashes.add(digest)
            actions[actual[1]] += 1
            dates[actual[3]] += 1
            associations[actual[4]] += 1
        require(not links and n == expected == sum(actions.values()) == sum(dates.values()) == sum(associations.values()), "population reconciliation")
        return {"source_id": "FS-169", "stored_rows": n, "source_observations": n,
                "distinct_nonblank_case_ids": len(cases), "exact_duplicate_row_excess": n - len(row_hashes),
                "blank_fields": dict(fields), "action_categories": dict(actions),
                "action_date_states": dict(dates), "directory_association_rows": dict(associations),
                "candidate_relationships": db.execute("SELECT count(*) FROM directory_candidates").fetchone()[0],
                "canonical_properties_confirmed": 0, "directory_editions": hospital.directory_meta(hospital.DIRECTORIES),
                "public_promotion": False, "limits": LIMITS}


def independent(store, national, root, digest, directory):
    receipt = storage.existing(store, KEY, digest)
    require(receipt is not None and receipt["base_receipt_sha256"] == national["receipt_sha256"], "source receipt lineage")
    files = {f["path"]: f for f in receipt["files"]}
    prefix = receipt["payload_prefix"]
    db, audit_path = root / "restored.sqlite3", root / "restored-audit.json"
    ext.fetch_verified(store, prefix + "/projection.sqlite3", files["projection.sqlite3"], db)
    ext.fetch_verified(store, prefix + "/audit.json", files["audit.json"], audit_path)
    audit = hospital.decode(audit_path.read_bytes())
    require(audit["publisher"] == receipt["publisher"] and audit["projection_sha256"] == sha(db)
            and audit["projection_bytes"] == db.stat().st_size, "restored audit pin")
    summary = reconcile(db, directory, EXPECTED)
    require(summary == audit["summary"] == receipt["summary"], "restored semantic parity")
    ext.unchanged(store, national)
    return receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--restore-sha256")
    args = p.parse_args()
    try:
        require(not args.receipt.exists(), "new receipt")
        a.run_key(os.environ)
        os.umask(0o077)
        store = storage.SourceAzure(os.environ)
        try:
            national = storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cms-hpt-private-") as td:
                root = Path(td)
                directory = restore_directories(store, national, root)
                downloads = 0
                if args.restore_sha256:
                    require(re.fullmatch(r"[a-f0-9]{64}", args.restore_sha256), "restore source identity")
                    digest = args.restore_sha256
                else:
                    meta = select(registry.get_json(registry.CATALOG))
                    require(registry.expected_rows(meta) == EXPECTED, "pinned API population")
                    sample = registry.get_json(meta["api"] + "?size=1")
                    require(isinstance(sample, list) and len(sample) == 1 and isinstance(sample[0], dict)
                            and len(sample[0]) == len(FIELDS)
                            and {x.strip().casefold() for x in sample[0]} == {x.casefold() for x in FIELDS}, "API field contract")
                    raw = root / "source.csv"
                    digest, size = fetch(meta, raw)
                    downloads = 1
                    require(select(registry.get_json(registry.CATALOG)) == meta
                            and registry.expected_rows(meta) == EXPECTED and sha(raw) == digest, "publisher edition changed")
                    prior = storage.existing(store, KEY, digest)
                    if prior is None:
                        encoding = registry.source_encoding(raw, False)
                        db = root / "projection.sqlite3"
                        summary = project(raw, db, directory, EXPECTED, encoding, list(sample[0]))
                        publisher = {**meta, "sha256": digest, "bytes": size, "encoding": encoding,
                                     "retrieved_at": datetime.now(timezone.utc).isoformat()}
                        raw.unlink()
                        audit = {"publisher": publisher, "summary": summary, "projection_sha256": sha(db),
                                 "projection_bytes": db.stat().st_size, "reuse_review": "pending", "limits": LIMITS}
                        storage.publish(store, KEY, publisher, db, audit, root, national)
                receipt = independent(store, national, root, digest, directory)
            result = {"status": "PASS", "source_sha256": digest, "publisher_downloads": downloads,
                      "receipt": receipt, "independent_sqlite_reconciliation": True, "public_promotion": False}
            with args.receipt.open("xb") as out:
                out.write(a.encode(result))
            print("FACILITYSIGNAL_HPT_ARCHIVE", json.dumps(result, sort_keys=True), flush=True)
        finally:
            store.close()
    except Exception:
        p.exit(1, "CMS HPT source archive stopped; no public release acceptance. Source values suppressed.\n")


if __name__ == "__main__":
    main()
