"""Build private research tables from the two verified readback artifacts.

Run python -m scripts.water_history_tables INPUT_DIRECTORY NEW_DATABASE
outside the checkout for output. No publisher requests, public bundle or site joins.
"""
import hashlib
import json
import sqlite3
from argparse import ArgumentParser
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTER = ROOT / "research/water_history_readback_20261215.json"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def readback(folder, entry):
    raw = (folder / entry["file"]).read_bytes()
    check(hashlib.sha256(raw).hexdigest() == entry["sha256"], "unexpected readback")
    proof = json.loads(raw)
    rule = json.loads((ROOT / entry["contract"]).read_bytes())
    check(proof["verified"] is True and proof["checksummed_files"] == 2
          and proof["job"] == "readback" and proof["commit"] == entry["commit"]
          and proof["run"] == entry["run"] and rule["source"] == entry["source"],
          "unverified source or edition")
    options = {"indent": 2} if rule["source"] == "FS-195" else {"separators": (",", ":")}
    encoded = json.dumps(proof["summary"], sort_keys=True, **options) + "\n"
    check(hashlib.sha256(encoded.encode()).hexdigest() == rule["summary_sha256"]
          and proof["summary"]["public_rows"] == 0, "summary mismatch")
    return proof


def populate(db, folder):
    register = json.loads(REGISTER.read_bytes())
    db.executescript("""
        CREATE TABLE provenance(source TEXT PRIMARY KEY, dataset TEXT, edition TEXT,
            receipt_sha256 TEXT, proof_sha256 TEXT, run TEXT, contract TEXT);
        CREATE TABLE dictionary(field TEXT PRIMARY KEY, definition TEXT);
        CREATE TABLE nors_onset(year INTEGER PRIMARY KEY, water_reports INTEGER,
            legionella_reports INTEGER, care_legionella_reports INTEGER,
            CHECK (water_reports >= legionella_reports AND legionella_reports >= care_legionella_reports));
        CREATE TABLE nors_exposure_area(area TEXT PRIMARY KEY, water_reports INTEGER,
            legionella_reports INTEGER CHECK(legionella_reports <= water_reports));
        CREATE TABLE nors_legionella(dimension TEXT, reported_label TEXT, reports INTEGER,
            PRIMARY KEY(dimension,reported_label));
        CREATE TABLE dep_month(month TEXT PRIMARY KEY, observations INTEGER,
            private_bytes INTEGER, private_sha256 TEXT);
        CREATE TABLE dep_field(field TEXT PRIMARY KEY, present INTEGER, missing INTEGER);
    """)
    db.executemany("INSERT INTO dictionary VALUES (?,?)", register["dictionary"].items())
    sources = {}
    for entry in register["inputs"]:
        proof = readback(folder, entry)
        sources[entry["source"]] = proof
        db.execute("INSERT INTO provenance VALUES (?,?,?,?,?,?,?)", (
            entry["source"], entry["dataset"], proof["source_sha256"], proof["receipt_sha256"],
            entry["sha256"], entry["run"], entry["contract"]))
    c = sources["FS-195"]["summary"]
    check(c["confirmed_facility_links"] == 0, "unexpected linkage")
    for year, count in c["water_by_onset"].items():
        db.execute("INSERT INTO nors_onset VALUES (?,?,?,?)", (
            int(year), count, c["legionella_by_onset"].get(year, 0), c["clinical_by_onset"].get(year, 0)))
    for area, count in c["area"].items():
        db.execute("INSERT INTO nors_exposure_area VALUES (?,?,?)", (
            area, count, c["legionella_by_area"].get(area, 0)))
    for dimension in ("etiology_status", "exposure", "water_type", "setting", "clinical_settings"):
        counts = c[dimension]
        if dimension != "clinical_settings":
            check(sum(counts.values()) == c["legionella"], "incomplete marginal")
        db.executemany("INSERT INTO nors_legionella VALUES (?,?,?)",
                       ((dimension, name, n) for name, n in counts.items()))
    labels = c["clinical_settings"]
    selected = {key: 0 for key in labels}
    union = 0
    for value, count in c["setting"].items():
        matches = {s.strip() for s in value.split(";")} & labels.keys()
        if matches:
            union += count
            for label in matches:
                selected[label] += count
    check(selected == labels and union == c["clinical_outbreaks"], "overlap reconciliation")
    expected = (c["waterborne"], c["legionella"], union)
    check(db.execute("SELECT sum(water_reports),sum(legionella_reports),sum(care_legionella_reports) "
                     "FROM nors_onset").fetchone() == expected, "onset totals")
    check(db.execute("SELECT sum(water_reports),sum(legionella_reports) FROM nors_exposure_area"
                     ).fetchone() == expected[:2], "area totals")
    dep = sources["FS-184"]
    s = dep["summary"]
    check(dep["public_promotion"] is False and s["facility_links"] == 0
          and set(dep["private_months"]) == set(s["monthly"]), "DEP scope")
    for month, item in dep["private_months"].items():
        check(item["held"] is False and item["rows"] == s["monthly"][month], "held or changed month")
        db.execute("INSERT INTO dep_month VALUES (?,?,?,?)",
                   (month, item["rows"], item["bytes"], item["sha256"]))
    check(db.execute("SELECT sum(observations) FROM dep_month").fetchone()[0] == s["observations"],
          "observation totals")
    for field, missing in s["missing"].items():
        check(0 <= missing <= s["observations"], "missing count")
        db.execute("INSERT INTO dep_field VALUES (?,?,?)", (field, s["observations"] - missing, missing))
    check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "database integrity")


def build(folder, target):
    target = target.resolve()
    check(not target.is_relative_to(ROOT), "use a private destination outside the checkout")
    target.touch(mode=0o600, exist_ok=False)
    try:
        with closing(sqlite3.connect(target)) as db, db:
            populate(db, folder)
    except BaseException:
        target.unlink()
        raise


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    build(args.folder, args.target)
