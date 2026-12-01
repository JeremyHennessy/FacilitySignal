"""Read-only native unit and projected-grain review of the exact ECHO receipt.

No publisher request, no data conversion, no property inference, no row or private
identifier output, no archive modification. Unit spelling candidates are not
promotion decisions; original archive states remain immutable.
"""
import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
from collections import Counter
from contextlib import closing
from pathlib import Path

PIN = Path(__file__).resolve().parents[1] / "research/echo_air_emissions_private_archive_20261201.json"
SOURCE_SHA = "c50fbf73ea027e155500d6bb1a032e2f03666ca0dcce7906705a08c58c65b4ae"
DOC = "https://echo.epa.gov/tools/data-downloads/air-emissions-download-summary"
COLUMNS = ("source_ordinal","registry_id","reporting_year","program","pollutant",
           "annual_emission","unit","nei_type","hap_voc_flag","numeric_state","year_state","unit_state")
PROGRAMS = {"EIS","E-GGRT","TRIS","CAMDBS"}
SAFE_UNIT_LABELS = {
    "lb","lbs","pound","pounds","mtco2e/year","mtco2e/yr","mtco2e","metric tons",
    "metric ton","metric tonnes","metric tonne","metric tons co2e","metric tonnes co2e",
    "metric tons/year","metric tons/yr","mt","ton","tons","tonnes","kg",
}
def require(condition, message):
    if not condition: raise ValueError(message)

def unit_bucket(program, value):
    if value == "": return "missing"
    label = value.casefold()
    if label not in SAFE_UNIT_LABELS: return "other_unrecognized"
    if program == "E-GGRT":
        if label in {"mtco2e/year","mtco2e/yr"}: return "documented_spelling"
        if label in {"mtco2e","metric tons","metric ton","metric tonnes","metric tonne",
                     "metric tons co2e","metric tonnes co2e","metric tons/year","metric tons/yr","mt"}:
            return "possible_greenhouse_unit_review_required"
        return "inconsistent_or_unqualified"
    return "documented_spelling" if label in {"lb","lbs","pound","pounds"} else "inconsistent_or_unqualified"

def summarize(db):
    require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"emissions"},"unexpected tables")
    require(tuple(x[1] for x in db.execute("PRAGMA table_info(emissions)"))==COLUMNS,"unexpected columns")
    n=0
    digest=hashlib.sha256()
    states=Counter(); numbers=Counter(); years=Counter(); programs=Counter()
    domains=Counter(); ids=set(); year_values=set()
    for row in db.execute("SELECT "+",".join(COLUMNS)+" FROM emissions ORDER BY source_ordinal"):
        n+=1
        require(row[3] in PROGRAMS and isinstance(row[6],str),"unexpected program or unit type")
        digest.update(json.dumps(list(row),ensure_ascii=True,separators=(",",":")).encode()+b"\n")
        ids.add(row[1]); programs[row[3]]+=1
        states[row[11]]+=1; numbers[row[9]]+=1; years[row[10]]+=1
        if row[10]=="qualified_calendar_year" and len(row[2])==4 and row[2].isdigit():year_values.add(int(row[2]))
        literal=row[6].casefold()
        # Only reviewed vocabulary; never output arbitrary archive strings.
        safe=literal if literal in SAFE_UNIT_LABELS else ("missing" if not literal else "other_unrecognized")
        domains[(row[3],safe,row[11],unit_bucket(row[3],row[6]))]+=1
    # Multiple source rows at the projected grain are not duplicate source records.
    # Source program-system IDs were excluded by the parent projector.
    grain=db.execute("""SELECT COUNT(*),COALESCE(SUM(n),0),COALESCE(SUM(CASE WHEN n>1 THEN 1 ELSE 0 END),0),
      COALESCE(SUM(CASE WHEN n>1 THEN n ELSE 0 END),0),COALESCE(MAX(n),0)
      FROM (SELECT COUNT(*) n FROM emissions GROUP BY registry_id,reporting_year,program,pollutant)""").fetchone()
    require(grain[1]==n,"projected grain does not reconcile")
    program_years=db.execute("""SELECT program,COUNT(DISTINCT reporting_year),
      COUNT(DISTINCT registry_id),COUNT(*) FROM emissions GROUP BY program ORDER BY program""").fetchall()
    return {"stored_rows":n,"distinct_matched_registry_keys":len(ids),"selected_stream_sha256":digest.hexdigest(),
            "unit_states":dict(states),"numeric_states":dict(numbers),"year_states":dict(years),"program_counts":dict(programs),
            "native_unit_domains":[{"program":p,"normalized_literal_or_safe_bucket":u,"archived_unit_state":s,
                                    "review_class":c,"observations":k} for (p,u,s,c),k in sorted(domains.items())],
            "qualified_calendar_year_range":[min(year_values),max(year_values)] if year_values else [],
            "program_grains":[{"program":p,"distinct_year_literals":y,"distinct_registry_keys":r,"observations":o} for p,y,r,o in program_years],
            "projected_grain":{"registry_year_program_pollutant_groups":grain[0],"rows":grain[1],
              "groups_with_multiple_observations":grain[2],"rows_in_multiple_observation_groups":grain[3],"max_group_rows":grain[4]},
            "confirmed_property_links":0,"unit_conversions":0,"publisher_requests":0,"azure_writes":0,"public_row_promotion":False}

class Fixture(unittest.TestCase):
    def test_domains_grain_and_no_private_values(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.execute("CREATE TABLE emissions ("+",".join(c+(" INTEGER" if c=="source_ordinal" else " TEXT") for c in COLUMNS)+")")
            rows=[(1,"PRIVATE_REG","2020","EIS","PRIVATE_POLL","1","LB","","","positive","qualified_calendar_year","documented"),
                  (2,"PRIVATE_REG","2020","EIS","PRIVATE_POLL","2","LB","","","positive","qualified_calendar_year","documented"),
                  (3,"PRIVATE_REG","2021","E-GGRT","PRIVATE_POLL","3","Metric Tons","","","positive","qualified_calendar_year","unqualified"),
                  (4,"PRIVATE_REG","2021","E-GGRT","PRIVATE_POLL","0","SECRET_LITERAL","","","zero","qualified_calendar_year","unqualified")]
            db.executemany("INSERT INTO emissions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",rows)
            result=summarize(db)
            self.assertEqual(result["projected_grain"],{"registry_year_program_pollutant_groups":2,"rows":4,
                "groups_with_multiple_observations":2,"rows_in_multiple_observation_groups":4,"max_group_rows":2})
            self.assertEqual(result["unit_states"],{"documented":2,"unqualified":2})
            self.assertEqual(unit_bucket("E-GGRT","Metric Tons"),"possible_greenhouse_unit_review_required")
            self.assertEqual(unit_bucket("E-GGRT","LB"),"inconsistent_or_unqualified")
            self.assertEqual(unit_bucket("E-GGRT",""),"missing")
            for value in ("PRIVATE_REG","PRIVATE_POLL","SECRET_LITERAL"):self.assertNotIn(value,json.dumps(result))
            self.assertEqual(result["unit_conversions"],0)

def main():
    import azure_national_archive as archive
    from build_combined import readonly, check_integrity, sha
    from scripts import azure_source_archive as storage, azure_verified_extension as ext
    pin=json.loads(PIN.read_text())
    rec=pin["receipt"]
    require(pin["status"]=="PASS" and pin["independent_restore"]["status"]=="PASS","unverified pin")
    require(rec["source_sha256"]==SOURCE_SHA and rec["key"]=="epa-echo-air-emissions-institutional-history","pin identity")
    require(len(rec["files"])==2 and {x["path"] for x in rec["files"]}=={"projection.sqlite3","audit.json"},"pin inventory")
    require(rec["total_bytes"]==1669428 and sum(x["bytes"] for x in rec["files"])==1669428,"pin byte count")
    archive.run_key(os.environ); os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="echo-unit-grain-") as tmp:
            root=Path(tmp)
            for f in rec["files"]:
                ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,root/f["path"])
            audit=json.loads((root/"audit.json").read_text())
            require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"],"audit pin mismatch")
            require(audit["projection_sha256"]==sha(root/"projection.sqlite3"),"projection digest mismatch")
            with closing(readonly(root/"projection.sqlite3")) as db:
                check_integrity(db)
                result=summarize(db)
            for k in ("stored_rows","distinct_matched_registry_keys","selected_stream_sha256","unit_states","numeric_states","year_states","program_counts"):
                require(result[k]==rec["summary"][k],"pinned row/domain reconciliation failed")
            require(result["stored_rows"]==14073 and result["distinct_matched_registry_keys"]==94,"pinned cardinality mismatch")
            ext.unchanged(store,national)
        print("FACILITYSIGNAL_ECHO_UNIT_GRAIN_REVIEW",json.dumps({**result,"status":"PASS","source_sha256":SOURCE_SHA,
              "checksum_files":2,"readback_bytes":1669428,"publisher_definition":DOC,
              "scope":"Native unit and projected grain review only; no unit conversion, duplicate deletion, confirmed property identity, new archive or public promotion."},sort_keys=True))
    finally:
        store.close()

if __name__=="__main__":
    try:main()
    except Exception as e:
        print("FACILITYSIGNAL_ECHO_UNIT_GRAIN_REVIEW_FAILED",type(e).__name__,getattr(e,"code",None))
        raise SystemExit(1) from None
