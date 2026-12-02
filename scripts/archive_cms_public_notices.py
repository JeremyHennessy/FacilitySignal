"""Immutable private projection of official CMS legal notice index.

The public listing includes practitioner names; omit every provider name and
document link. Preserve notice-date grain, published provider type/state,
qualified literal action and reported identifier, and unresolved field digests.
No interpretation as an effective termination, current sanction or property link.
"""
import argparse
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from urllib.request import Request, build_opener

import azure_national_archive as a
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage
from scripts import azure_verified_extension as ext
from scripts import qualify_cms_public_notices as source

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-public-certification-notices"
DIGEST="2b4e8264d90ce5c9cc3a13d32b37112b68cb1d64f0316661164d40dfa323f825"
PROOF=ROOT/"research/cms_public_notices_structural_qualification_20261202.json"
EXTRA_ACTION="Cancellation of Approval to receive Medicare"
ALLOWED_ACTIONS=source.ACTIONS|{EXTRA_ACTION}
LIMIT="Historical CMS public notice observations; notice date is not effective date. Provider names and document links excluded, unresolved identifiers/actions digest-only. No inferred current participation, facility/property relationship or public redistribution."
COLS=("ordinal","normalized_row_sha256","notice_date","provider_type","reported_state","action_literal","action_sha256","reported_identifier","identifier_sha256","identifier_shape")

def digest(v):
    return hashlib.sha256(a.encode(v)).hexdigest()

def proof():
    p=json.loads(PROOF.read_text())
    require(p["run"]==46778937465 and p["job"]==143111688453 and p["result"]["status"]=="STRUCTURAL_PASS" and p["result"]["sha256"]==DIGEST,"structural qualification pin")
    return p["result"]

def project(raw,expected):
    structural=source.qualify(raw)
    require(structural==expected,"exact structural qualification parity")
    rows,_=source.strip_uniform_layout_labels(source.native(raw))
    out=[]
    for i,row in enumerate(rows,1):
        day,_,action,ident,typ,state=row
        shape=source.identifier_shape(ident)
        require(typ in source.TYPES and (state in source.STATES or state==""),"provider type/state domain")
        # Exact source bytes are pinned. Unqualified fields are not published
        # or repaired. Preserve all notice rows, not inferred facility events.
        literal=action if action in ALLOWED_ACTIONS else None
        identifier=ident if shape not in ("other","missing") else None
        out.append((i,digest(row),day,typ,state or None,literal,digest(action),identifier,digest(ident),shape))
    validate(out,expected)
    return out

def validate(rows,expected):
    actions=Counter();known=Counter();types=Counter();states=Counter();shapes=Counter();years=Counter()
    id_contexts={};pair_actions={};row_hashes=set();unknown_actions=0;unresolved_actions=0
    for i,row in enumerate(rows,1):
        ordinal,rhash,day,typ,state,action,ahash,ident,ihash,shape=row
        require(ordinal==i and re.fullmatch(r"[a-f0-9]{64}",rhash) and rhash not in row_hashes,"exact normalized row identity")
        row_hashes.add(rhash)
        require(date.fromisoformat(day).isoformat()==day and typ in source.TYPES and (state is None or state in source.STATES),"notice date/type/state")
        require(re.fullmatch(r"[a-f0-9]{64}",ahash) and re.fullmatch(r"[a-f0-9]{64}",ihash),"field digest")
        if action is None:
            unresolved_actions+=1
        else:
            require(action in ALLOWED_ACTIONS and digest(action)==ahash,"qualified action literal")
            actions[action]+=1
        if action in source.ACTIONS:known[action]+=1
        else:unknown_actions+=1
        require(shape in {"numeric_6","alphanumeric_6","clia_10","other_alphanumeric_10","other","missing"},"reported identifier shape")
        if shape in {"other","missing"}:require(ident is None,"unqualified identifier must not be retained")
        else:require(isinstance(ident,str) and source.identifier_shape(ident)==shape and digest(ident)==ihash,"identifier parity")
        if shape!="missing":
            id_contexts.setdefault(ihash,set()).add((typ,state))
            pair_actions.setdefault((typ,state,ihash),set()).add(ahash)
        types[typ]+=1;states[state or "missing"]+=1;shapes[shape]+=1;years[day[:4]]+=1
    n=len(rows)
    require(n==expected["notice_rows"] and len(row_hashes)==n and expected["exact_normalized_duplicate_row_excess"]==0,"source population")
    require(dict(known)==expected["known_action_counts"] and unknown_actions==expected["unknown_action_rows"] and sum(actions.values())+unresolved_actions==n,"action population")
    require(dict(types)==expected["known_provider_type_counts"] and dict(states)==expected["jurisdiction_counts"] and dict(shapes)==expected["identifier_shape_counts"] and dict(years)==expected["notice_year_counts"],"source domain populations")
    require(min(x[2] for x in rows)==expected["notice_date_min"] and max(x[2] for x in rows)==expected["notice_date_max"],"notice date range")
    require(len(id_contexts)==expected["distinct_nonblank_reported_identifiers"] and sum(len(v)>1 for v in id_contexts.values())==expected["identifiers_with_multiple_provider_type_state_contexts"] and sum(len(v)>1 for v in pair_actions.values())==expected["provider_type_state_identifier_keys_with_multiple_actions"],"reported identifier population")
    return {"source_observations":n,"stored_rows":n,"notice_date_min":expected["notice_date_min"],"notice_date_max":expected["notice_date_max"],"action_counts":dict(sorted(actions.items())),"unresolved_action_rows":unresolved_actions,"prior_unknown_action_rows":unknown_actions,"provider_type_counts":dict(sorted(types.items())),"jurisdiction_counts":dict(sorted(states.items())),"missing_reported_state_rows":states["missing"],"identifier_shape_counts":dict(sorted(shapes.items())),"unresolved_identifier_rows":shapes["other"]+shapes["missing"],"distinct_nonblank_reported_identifiers":len(id_contexts),"identifiers_with_multiple_provider_type_state_contexts":sum(len(v)>1 for v in id_contexts.values()),"provider_type_state_identifier_keys_with_multiple_actions":sum(len(v)>1 for v in pair_actions.values()),"provider_names_retained":0,"document_downloads":0,"confirmed_property_links":0,"public_promotion":False,"limits":LIMIT}

def write(rows,path):
    require(not path.exists(),"fresh projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE notices(ordinal INTEGER PRIMARY KEY,normalized_row_sha256 TEXT NOT NULL UNIQUE,
           notice_date TEXT NOT NULL,provider_type TEXT NOT NULL,reported_state TEXT,action_literal TEXT,
           action_sha256 TEXT NOT NULL,reported_identifier TEXT,identifier_sha256 TEXT NOT NULL,identifier_shape TEXT NOT NULL)""")
        with db:db.executemany("INSERT INTO notices VALUES(?,?,?,?,?,?,?,?,?,?)",rows)

def read(path,expected):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"notices"},"table scope")
        require(tuple(x[1] for x in db.execute("PRAGMA table_info(notices)"))==COLS,"column scope")
        rows=db.execute("SELECT * FROM notices ORDER BY ordinal").fetchall()
    return rows,validate(rows,expected)

def fetch():
    req=Request(source.URL,headers={"Accept":"text/html","User-Agent":"FacilitySignal research qualification"})
    with build_opener(source.NoRedirect()).open(req,timeout=45) as res:
        require(res.geturl()==source.URL and res.headers.get_content_type()=="text/html","official source response")
        raw=res.read(source.MAX_BYTES+1)
    require(len(raw)==791602 and hashlib.sha256(raw).hexdigest()==DIGEST,"exact source capture changed")
    return raw

def independent(store,national,root,expected):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pins={f["path"]:f for f in rec["files"]};prefix=rec["payload_prefix"]
    db=root/"restored.sqlite3";audit_path=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],audit_path)
    audit=json.loads(audit_path.read_bytes())
    require(audit["publisher"]==rec["publisher"] and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size,"private audit pin")
    rows,summary=read(db,expected)
    require(summary==audit["summary"]==rec["summary"] and rec["publisher"]["sha256"]==DIGEST and rec["publisher"]["projected_rows_sha256"]==digest(rows),"restored semantic parity")
    ext.unchanged(store,national)
    return rec

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);p.add_argument("--restore-sha256")
    args=p.parse_args();stage="receipt_preflight"
    try:
        require(not args.receipt.exists(),"fresh receipt")
        expected=proof()
        stage="environment_preflight";a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            stage="national_manifest_read";national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cms-public-notices-") as td:
                root=Path(td);downloads=0
                if args.restore_sha256:require(args.restore_sha256==DIGEST,"exact restore pin")
                else:
                    stage="existing_release_lookup"
                    if storage.existing(store,KEY,DIGEST) is None:
                        stage="partial_archive_preflight"
                        require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete prior release")
                        stage="publisher_fetch";raw=fetch();downloads=1
                        stage="field_projection";rows=project(raw,expected)
                        stage="local_reconciliation";db=root/"projection.sqlite3";write(rows,db)
                        restored,summary=read(db,expected);require(restored==rows,"source/projected row parity")
                        meta={"kind":"cms_public_certification_notice_index","url":source.URL,"sha256":DIGEST,"bytes":len(raw),
                              "retrieved_at":datetime.now(timezone.utc).isoformat(),"publisher_edition_date":None,
                              "projected_rows_sha256":digest(rows),"structural_qualification_run":46778937465,
                              "raw_html_retained":False,"provider_names_retained":False,"projection_schema":1,
                              "source_use_scope":"Official public factual legal-notice table. Private minimal projection only; no document content or practitioner labels; public reuse requires separate qualification."}
                        audit={"publisher":meta,"summary":summary,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"reuse_review":"pending","limits":LIMIT}
                        stage="immutable_archive_publish";storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_archive_readback";rec=independent(store,national,root,expected)
            out={"status":"PASS","source_sha256":DIGEST,"publisher_downloads":downloads,"document_downloads":0,"receipt":rec,"independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("FACILITYSIGNAL_CMS_PUBLIC_NOTICE_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,f"CMS public notice archive stopped at {stage}; no source values emitted or public acceptance.\n")

if __name__=="__main__":main()
