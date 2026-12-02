"""Create-only private archive of the previously qualified WA institutional projection."""
import argparse
import json
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

import azure_national_archive as a
from build_combined import require, sha
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import qualify_wa_nursing_private_projection as q
from scripts.probe_wa_dshs_nursing_gis import LAYER

KEY = "wa-dshs-nursing-institutional-identity"
DIGEST = "9f523b597b49a7170151642e090c5586f8ef6ad7d4eccbc82d5e72e26679bc31"
ROW_DIGEST = "4e3977d9e9f23193d6f4a179c1411c5aec59a0788fea14348754762eaa649070"
QUALIFICATION_RUN = 46825990970
QUALIFICATION_JOB = 143271067403
SUMMARY = {"counts":q.EXPECTED, "distinct_six_digit_literals":189,
           "federal_states":{"null":2,"other_format_omitted":7,"six_digit_literal":189},
           "null_report_markers":198,"projected_rows_sha256":ROW_DIGEST,
           "unique_state_license_literals":198}
LIMIT = ("Current edition state institutional source identity observations only; source object IDs are edition scoped. "
         "Federal matches are historical directory candidates, not confirmed provider, site, parcel or ownership relationships. "
         "Null inspection availability markers are not absence of inspections. No names, addresses, geometry or raw responses retained; public reuse pending.")

def read(path, expected=SUMMARY):
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        require(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)],"WA archive integrity")
        require(db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()==[("observations",)],"WA archive table scope")
        require(tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==q.COLS,"WA archive column scope")
        rows=db.execute("SELECT * FROM observations ORDER BY source_oid").fetchall()
    require(q.summarize(rows)==expected,"WA archive canonical rows")
    return rows

def acquire(root, fetch=q.retrieve):
    # Exactly one new narrow projection retrieval is required because the prior
    # isolated qualification intentionally did not persist source rows.
    index,_=q.directory(q.DIRECTORY_PATH.read_bytes())
    evidence={}
    def call(label,path,params):
        value,receipt=fetch(path,params); evidence[label]=receipt
        return value
    before=q.edition(call("before","",{"f":"json"}))
    require(before==q.PIN and evidence["before"]["sha256"]==q.METADATA_SHA,"WA archive prior edition")
    count=q.checked_count(call("count","/query",{"f":"json","where":q.CURRENT,"returnCountOnly":"true","returnGeometry":"false"}))
    require(count==198,"WA archive count")
    value=call("projection","/query",{"f":"json","where":q.CURRENT,"returnGeometry":"false",
           "outFields":",".join(q.FIELDS),"orderByFields":"OBJECTID ASC","resultRecordCount":"250"})
    require(evidence["projection"]=={"bytes":25703,"sha256":DIGEST},"WA archive exact response pin")
    rows=q.project(value,index,count)
    require(q.edition(call("after","",{"f":"json"}))==before and evidence["after"]==evidence["before"],"WA archive edition stability")
    require(q.summarize(rows)==SUMMARY,"WA archive exact projection pin")
    db=root/"projection.sqlite3"
    require(q.write_and_read(rows,db)==SUMMARY and read(db)==rows,"WA archive local restore")
    publisher={"kind":"wa_dshs_current_nursing_institutional_identity","url":LAYER,
               "sha256":DIGEST,"layer_item":q.ITEM,"edition_milliseconds":list(q.PIN),
               "directory_sha256":q.DIRECTORY_SHA,"qualification_run":QUALIFICATION_RUN,
               "qualification_job":QUALIFICATION_JOB,"response_evidence":evidence,
               "projected_rows_sha256":ROW_DIGEST,"raw_source_retained":False,
               "source_use_scope":"Official Category 1 downloadable institutional GIS data; minimal private factual projection; public commercial reuse pending.",
               "source_metadata_url":"https://www.arcgis.com/sharing/rest/content/items/08be3e4013f845748c0c838236d9d675/info/metadata/metadata.xml?format=default&output=html"}
    summary={**SUMMARY,"stored_rows":198,"retained_columns":list(q.COLS),"confirmed_provider_links":0,
             "confirmed_property_links":0,"personal_or_address_fields_retained":0,"public_promotion":False,"limits":LIMIT}
    audit={"publisher":publisher,"summary":summary,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"reuse_review":"pending"}
    return publisher,db,audit

def restore(store,national,root):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"WA archive lineage")
    pins={f["path"]:f for f in rec["files"]}
    prefix=rec["payload_prefix"]
    db=root/"restored.sqlite3"; auditpath=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],auditpath)
    audit=json.loads(auditpath.read_bytes())
    rows=read(db)
    require(len(rows)==198 and audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"]
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and rec["publisher"]["sha256"]==DIGEST and rec["publisher"]["projected_rows_sha256"]==ROW_DIGEST
            and rec["summary"]["projected_rows_sha256"]==ROW_DIGEST and rec["summary"]["stored_rows"]==198
            and rec["summary"]["confirmed_provider_links"]==rec["summary"]["confirmed_property_links"]==0
            and rec["public_promotion"] is False,"WA archive restored evidence")
    ext.unchanged(store,national)
    return rec

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--restore-only",action="store_true")
    args=p.parse_args(); stage="preflight"
    try:
        require(not args.receipt.exists(),"WA archive fresh receipt")
        a.run_key(os.environ); os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            stage="national_manifest"; national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="wa-nursing-archive-") as td:
                root=Path(td); downloads=0
                if not args.restore_only and storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"WA archive incomplete previous release")
                    stage="exact_source_projection"; publisher,db,audit=acquire(root); downloads=1
                    stage="immutable_archive"; storage.publish(store,KEY,publisher,db,audit,root,national)
                stage="verified_restore"; rec=restore(store,national,root)
            out={"status":"PASS","receipt":rec,"publisher_projection_retrievals":downloads,
                 "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f: f.write(a.encode(out))
            print("FACILITYSIGNAL_WA_NURSING_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally: store.close()
    except Exception:
        p.exit(1,f"WA nursing archive stopped at {stage}; no source records emitted.\n")

if __name__=="__main__":
    main()
