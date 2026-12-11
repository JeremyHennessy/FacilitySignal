"""Read-only qualification of the exact pinned NEI native projection.

No source acquisition, archive mutation, identity promotion, unit conversion
or row-level output. Period vocabulary candidates are not changes to the pin.
"""
import json
import os
import sqlite3
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

PIN = Path(__file__).resolve().parents[1] / "research/nei_native_healthcare_archive_20261201.json"
SOURCE_SHA = "212f9e77cb1318438476d700c40bb0fc93edad8bf6432463c2ad9ad3853b9dd2"
BYTES = 3800467
FIELDS = ("source_ordinal","eis_facility_id","native_naics","reported_postal_abbreviation",
          "native_pollutant_code","native_amount","native_unit","native_period_literal","period_state","numeric_state")

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def period_bucket(literal, state):
    if state in ("missing", "unqualified_omitted"):
        need(literal == "", "inconsistent omitted period")
        return state
    need(state == "unqualified_literal" and isinstance(literal, str) and literal != "", "unexpected period state")
    # EPA EIS reporting vocabulary; matching these strings is a review
    # candidate only, not an interpretation of the exact file's dates.
    return {"Annual":"annual_label_candidate","A":"annual_code_candidate"}.get(literal, "other_unqualified")

def profile(db):
    need({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")} == {"observations"}, "unexpected tables")
    need(tuple(r[1] for r in db.execute("PRAGMA table_info(observations)")) == FIELDS, "unexpected fields")
    periods = Counter()
    period_units = Counter()
    n = 0
    for literal,state,unit in db.execute("SELECT native_period_literal,period_state,native_unit FROM observations"):
        need(unit in ("LB","TON"), "unexpected unit")
        bucket = period_bucket(literal,state)
        periods[bucket] += 1
        period_units[(bucket,unit)] += 1
        n += 1
        need(n <= 60000, "row limit")
    need(n > 0, "empty projection")
    grain = db.execute("""SELECT COUNT(*), SUM(n), SUM(CASE WHEN n>1 THEN 1 ELSE 0 END),
      SUM(CASE WHEN n>1 THEN n ELSE 0 END), MAX(n) FROM (
      SELECT COUNT(*) n FROM observations GROUP BY eis_facility_id,native_pollutant_code,
        native_period_literal,period_state,native_unit)""").fetchone()
    need(grain[1] == n, "grain population mismatch")
    # Conflicting source descriptions of an ID are not proof of distinct sites.
    ids = db.execute("""SELECT COUNT(*), SUM(CASE WHEN naics>1 THEN 1 ELSE 0 END),
      SUM(CASE WHEN states>1 THEN 1 ELSE 0 END), SUM(CASE WHEN states=0 THEN 1 ELSE 0 END)
      FROM (SELECT COUNT(DISTINCT native_naics) naics,
      COUNT(DISTINCT NULLIF(reported_postal_abbreviation,'')) states
      FROM observations GROUP BY eis_facility_id)""").fetchone()
    return {"rows":n,"period_candidates":dict(periods),
      "period_unit_counts":[{"period_bucket":k[0],"unit":k[1],"rows":v} for k,v in sorted(period_units.items())],
      "projected_grain":{"groups":grain[0],"rows":grain[1],"multiple_groups":grain[2],
          "rows_in_multiple_groups":grain[3],"max_group_rows":grain[4]},
      "native_identity_consistency":{"distinct_eis_ids":ids[0],"ids_with_multiple_naics":ids[1],
          "ids_with_multiple_nonempty_states":ids[2],"ids_without_nonempty_state":ids[3]},
      "converted_measurements":0,"confirmed_properties":0,"new_archive_observations":0,
      "publisher_requests":0,"azure_writes":0,"public_promotion":False}

class Fixtures(unittest.TestCase):
    def test_grain_and_identity_and_privacy(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE observations (" + ",".join(c+" TEXT" for c in FIELDS) + ")")
            db.executemany("INSERT INTO observations VALUES (?,?,?,?,?,?,?,?,?,?)",[
                ("1","SECRET_ID","622110","NY","SECRET_POLL","1","LB","Annual","unqualified_literal","positive"),
                ("2","SECRET_ID","622110","NY","SECRET_POLL","2","LB","Annual","unqualified_literal","positive"),
                ("3","SECRET_ID","621111","PA","SECRET_POLL","2","TON","A","unqualified_literal","positive"),
                ("4","SECOND_ID","623110","","SECRET_POLL","0","LB","SECRET_PERIOD","unqualified_literal","zero")])
            r=profile(db)
            self.assertEqual(r["period_candidates"],{"annual_label_candidate":2,"annual_code_candidate":1,"other_unqualified":1})
            self.assertEqual(r["projected_grain"],{"groups":3,"rows":4,"multiple_groups":1,"rows_in_multiple_groups":2,"max_group_rows":2})
            self.assertEqual(r["native_identity_consistency"],{"distinct_eis_ids":2,"ids_with_multiple_naics":1,"ids_with_multiple_nonempty_states":1,"ids_without_nonempty_state":1})
            for literal in ("SECRET_ID","SECOND_ID","SECRET_POLL","SECRET_PERIOD"):
                self.assertNotIn(literal,json.dumps(r))
    def test_inconsistent_period(self):
        with self.assertRaises(ValueError):
            period_bucket("Annual","missing")
        with self.assertRaises(ValueError):
            period_bucket("","unqualified_literal")
        self.assertEqual(period_bucket("","missing"),"missing")
        self.assertEqual(period_bucket("","unqualified_omitted"),"unqualified_omitted")

def main():
    import azure_national_archive as archive
    from build_combined import readonly, check_integrity, sha
    from scripts import azure_source_archive as storage, azure_verified_extension as ext
    from scripts.archive_nei_healthcare_native import recover
    pin=json.loads(PIN.read_text())
    rec=pin["receipt"]
    need(pin["status"]=="PASS" and pin["independent_restore"]["status"]=="PASS","unverified receipt")
    need(rec["source_sha256"]==SOURCE_SHA and rec["key"]=="epa-nei-2023-native-healthcare","receipt identity")
    need(len(rec["files"])==2 and {f["path"] for f in rec["files"]}=={"projection.sqlite3","audit.json"},"receipt files")
    need(rec["total_bytes"]==BYTES and sum(f["bytes"] for f in rec["files"])==BYTES,"receipt bytes")
    archive.run_key(os.environ)
    os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="nei-period-grain-") as tmp:
            root=Path(tmp)
            for f in rec["files"]:
                ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,root/f["path"])
            audit=json.loads((root/"audit.json").read_text())
            path=root/"projection.sqlite3"
            need(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and audit["projection_sha256"]==sha(path),"audit reconciliation")
            need(recover(path,rec["summary"])==48157,"parent recovery mismatch")
            with closing(readonly(path)) as db:
                check_integrity(db)
                result=profile(db)
            need(result["rows"]==48157 and result["native_identity_consistency"]["distinct_eis_ids"]==1451,"parent cardinality mismatch")
            ext.unchanged(store,national)
        print("FACILITYSIGNAL_NEI_PERIOD_GRAIN_REVIEW",json.dumps({**result,"status":"PASS","source_sha256":SOURCE_SHA,
              "checksum_files":2,"readback_bytes":BYTES,"scope":"Native period spelling and projected grain only; no deduplication, conversions, canonical identity, dates, risk or publication."},sort_keys=True))
    finally:
        store.close()

if __name__=="__main__":
    try:
        main()
    except Exception as exc:
        print("FACILITYSIGNAL_NEI_PERIOD_GRAIN_REVIEW_FAILED",type(exc).__name__,getattr(exc,"code",None))
        raise SystemExit(1) from None
