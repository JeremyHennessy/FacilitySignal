"""Read-only aggregate of the existing pinned FRS program counts; no publisher requests."""
import json, os, tempfile, unittest
from pathlib import Path
from contextlib import closing
import sqlite3
PROGRAMS=("ACRES","SEMS","CERCLIS")

def summarize(db):
    registry=db.execute("SELECT COUNT(*) FROM registry").fetchone()[0]
    all_pairs, all_rows=db.execute("SELECT COUNT(*),COALESCE(SUM(reported_rows),0) FROM program_counts").fetchone()
    result={}
    for program in PROGRAMS:
        keys,rows=db.execute("SELECT COUNT(*),COALESCE(SUM(reported_rows),0) FROM program_counts WHERE program_acronym=?",(program,)).fetchone()
        candidates=db.execute("SELECT COUNT(*) FROM (SELECT DISTINCT p.dataset,p.provider_state,p.ccn FROM provider_candidates p JOIN program_counts c USING(registry_id) WHERE c.program_acronym=?)",(program,)).fetchone()[0]
        if not (0<=keys<=registry and rows>=keys): raise ValueError("program count inconsistency")
        result[program]={"registry_program_pairs":keys,"historical_reported_link_rows":rows,"distinct_directory_candidate_keys":candidates}
    overlap=db.execute("SELECT COUNT(*) FROM (SELECT registry_id FROM program_counts WHERE program_acronym IN ('ACRES','SEMS','CERCLIS') GROUP BY registry_id HAVING COUNT(*)>1)").fetchone()[0]
    if not (0<=overlap<=registry): raise ValueError("overlap inconsistency")
    return {"registry_observations":registry,"all_registry_program_pairs":all_pairs,"all_reported_link_rows":all_rows,"literal_program_counts":result,"registry_keys_with_multiple_selected_programs":overlap,"confirmed_property_links":0,"confirmed_current_program_status":0,"publisher_requests":0,"azure_writes":0,"public_row_promotion":False}

class Fixture(unittest.TestCase):
    def test_exact_grain_and_overlap(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("""CREATE TABLE registry(registry_id TEXT PRIMARY KEY);
CREATE TABLE provider_candidates(registry_id TEXT,dataset TEXT,provider_state TEXT,ccn TEXT);
CREATE TABLE program_counts(registry_id TEXT,program_acronym TEXT,reported_rows INTEGER,PRIMARY KEY(registry_id,program_acronym));
INSERT INTO registry VALUES ('a'),('b'),('c');
INSERT INTO provider_candidates VALUES ('a','hospital','XX','key1'),('b','hospital','XX','key1'),('a','other','XX','key2');
INSERT INTO program_counts VALUES ('a','ACRES',3),('b','ACRES',1),('a','SEMS',2),('c','OTHER',1);""")
            result=summarize(db)
            self.assertEqual(result["literal_program_counts"]["ACRES"],{"registry_program_pairs":2,"historical_reported_link_rows":4,"distinct_directory_candidate_keys":2})
            self.assertEqual(result["literal_program_counts"]["CERCLIS"]["registry_program_pairs"],0)
            self.assertEqual(result["registry_keys_with_multiple_selected_programs"],1)
            self.assertEqual(result["all_reported_link_rows"],7)
            self.assertNotIn("key1",json.dumps(result))
            self.assertEqual(result["confirmed_property_links"],0)
    def test_empty(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript("CREATE TABLE registry(registry_id TEXT); CREATE TABLE provider_candidates(registry_id TEXT,dataset TEXT,provider_state TEXT,ccn TEXT); CREATE TABLE program_counts(registry_id TEXT,program_acronym TEXT,reported_rows INTEGER);")
            self.assertEqual(summarize(db)["all_registry_program_pairs"],0)

def main():
    import azure_national_archive as archive
    from build_combined import readonly, check_integrity
    from scripts import azure_source_archive as storage, azure_verified_extension as ext
    from scripts.archive_acres_registry_membership import restore_parent,PARENT
    archive.run_key(os.environ)
    os.umask(0o077)
    store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="frs-program-coverage-") as d:
            root=Path(d)
            eligible,receipt_sha=restore_parent(store,national,root)
            with closing(readonly(root/"parent"/"projection.sqlite3")) as db:
                check_integrity(db)
                result=summarize(db)
            if result["registry_observations"]!=len(eligible): raise ValueError("parent cardinality mismatch")
            ext.unchanged(store,national)
        print("FACILITYSIGNAL_FRS_PROGRAM_COVERAGE",json.dumps({**result,"status":"PASS","parent_source_sha256":PARENT,"parent_checksum_files":2,"scope":"Historical pinned FRS registry/program literal counts; no new source observations, physical identity, current status, or risk inference."},sort_keys=True))
    finally:
        store.close()

if __name__=="__main__":
    main()
