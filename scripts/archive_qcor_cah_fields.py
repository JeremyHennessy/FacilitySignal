"""Create-only private archive of exact qualified CAH structured fields.

Keep historical reduced release and new source-edition identity separate.
No source names, addresses, descriptions, narratives or correction claims.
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

import azure_national_archive as a
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import qualify_qcor_cah_fields as q
from scripts import qualify_qcor_expansion as source
from scripts import regulatory_blob_delivery as delivery
from scripts import build_cms_qcor_extension_regulatory as old

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-qcor-cah-structured-fields"
DIGEST="3155a2152874f5b89767de4834b6e500dcaeed78020a6350b6078c824089c386"
PROJECTED="f51313b14486f5633cbcba3fc1fb45e482b8fa272f3ac0f5d126bda3e7db0d9e"
REDUCED="06854f6b8dd1d79cdda130a692ea02608ea18c24e2f21ee2b337e2333ab648a0"
PROOF=ROOT/"research/qcor_cah_field_qualification_20261202.json"
DELIVERY_PIN=ROOT/"research/regulatory_blob_delivery_opo_receipt_20261202.json"
DELIVERY_RELEASE="19256cba72fcd8dc6b09fc221a50d78be8b710d875c314ea8c373150131897b9"
LIMIT=("Exact CAH structured historical observations in the separately captured workbook edition. "
       "Same CCN/state public hospital directory associations are historical candidates only. "
       "No confirmed provider, property or current compliance, no correction fields, generic descriptions, "
       "names, addresses, narratives or raw workbook. Survey and tag type recognized literals casefolded; "
       "unqualified values omitted with explicit status. Prior reduced edition preserved.")

def proof():
    p=json.loads(PROOF.read_bytes());v=p["result"]
    require(p["run"]==46859801761 and p["job"]==143385763849 and p["artifact"]["independently_downloaded_verified"] is True
            and v["status"]=="FIELD_RECOVERY_QUALIFIED" and v["source"]["sha256"]==DIGEST and v["source"]["bytes"]==41148705
            and v["projected_rows_sha256"]==PROJECTED and v["reduced_rows_sha256"]==REDUCED and v["source_observations"]==56226
            and v["header"]==list(q.HEADER) and v["projected_fields"]==list(q.FIELDS)
            and v["retained_row_level_records"]==v["confirmed_provider_links"]==v["confirmed_property_links"]==0
            and v["public_promotion"] is False and v["same_historical_workbook"] is False,"exact field qualification proof")
    return v

def row_digest(rows):
    h=hashlib.sha256()
    for r in rows:h.update(q.encoded(list(r))+b"\n")
    return h.hexdigest()

def reduced_rows(rows):
    return [(r[0],r[1],r[2],r[3],r[11]) for r in rows]

def validate(rows,expected):
    require(len(rows)==expected["source_observations"] and row_digest(rows)==expected["projected_rows_sha256"]
            and row_digest(reduced_rows(rows))==expected["reduced_rows_sha256"],"exact factual projection")
    kinds=Counter();states=Counter();ss=Counter();sv=Counter();svs=Counter();tv=Counter();tvs=Counter();providers=set();contexts=set();events=set();tagged=set()
    for i,r in enumerate(rows,2):
        require(len(r)==len(q.FIELDS),"field scope")
        o,ccn,event,day,st,st_status,survey,survey_status,tag,tt,tt_status,kind=r
        require(type(o) is int and o==i and source.provider_key(ccn)==ccn and isinstance(event,str) and len(event)<=32
                and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*",event) and date.fromisoformat(day).isoformat()==day,"native key/date")
        require(st_status in ("qualified_postal_code","missing","unqualified_literal") and
                ((st in q.STATES) if st_status=="qualified_postal_code" else st is None),"state domain")
        for val,status,allowed in ((survey,survey_status,q.SURVEY_TYPES),(tt,tt_status,q.TAG_TYPES)):
            require(status in ("recognized_literal","missing","unqualified_literal") and
                    ((val in allowed) if status=="recognized_literal" else val is None),"type domain")
        require(tag is None or re.fullmatch(r"[A-Z][0-9]{4}",tag),"tag domain")
        require(kind in ("memo","nonmemo_tag","no_tag_reported") and
                (kind=="memo" if tt=="memo" or (tag and re.fullmatch(r"[A-Z]0000",tag)) else kind=="nonmemo_tag" if tag else kind=="no_tag_reported"),"memo classification")
        providers.add(ccn);events.add((ccn,event,day));kinds[kind]+=1;ss[st_status]+=1;svs[survey_status]+=1;tvs[tt_status]+=1
        if st is not None:states[st]+=1;contexts.add((ccn,st))
        if survey is not None:sv[survey]+=1
        if tt is not None:tv[tt]+=1
        if kind=="nonmemo_tag":tagged.add((ccn,event,day))
    actual={"source_observations":len(rows),"distinct_provider_keys":len(providers),"distinct_reported_ccn_state_contexts":len(contexts),
            "source_scoped_event_keys":len(events),"event_keys_with_nonmemo_tags":len(tagged),"event_keys_without_nonmemo_tags":len(events-tagged),
            "row_kinds":dict(kinds),"reported_state_counts":dict(states),"state_status":dict(ss),"recognized_survey_types":dict(sv),
            "survey_type_status":dict(svs),"recognized_tag_types":dict(tv),"tag_type_status":dict(tvs),
            "survey_date_min":min(r[3] for r in rows),"survey_date_max":max(r[3] for r in rows)}
    require(all(actual[k]==expected[k] for k in actual),"independent source grain")
    return actual

def associations(rows,directory):
    out=[]
    for r in rows:
        ccn,st,ss=r[1],r[4],r[5];states=directory.get(("hospital",ccn),[])
        disposition="unqualified_state" if ss!="qualified_postal_code" else "no_ccn_candidate" if not states else "one_exact_ccn_state_candidate" if st in states else "ccn_state_mismatch"
        out.append((r[0],disposition,st if disposition=="one_exact_ccn_state_candidate" else None))
    return out

def compare_prior(rows,prior):
    new=reduced_rows(rows);before={r[0]:r[1:] for r in prior};after={r[0]:r[1:] for r in new}
    require(len(before)==len(prior) and len(after)==len(new),"unique source ordinals per edition")
    c,d=Counter(r[1:] for r in prior),Counter(r[1:] for r in new)
    overlap=sum((c&d).values())
    return {"prior_observations":len(prior),"new_observations":len(new),"exact_reduced_tuple_multiset_overlap":overlap,
            "prior_only_tuple_occurrences":len(prior)-overlap,"new_only_tuple_occurrences":len(new)-overlap,
            "same_ordinal_reduced_tuple_matches":sum(before[k]==after[k] for k in before.keys()&after.keys()),
            "prior_reduced_rows_sha256":row_digest(sorted(prior)),"new_reduced_rows_sha256":row_digest(new),
            "same_reduced_ordinal_population":before==after,"same_raw_workbook":False}

def old_rows(root):
    pin=json.loads(DELIVERY_PIN.read_bytes())
    require(pin["release"]==DELIVERY_RELEASE and pin["prior_eight_zip_hashes_unchanged"] is True,"nine-family prior release pin")
    ds=delivery.RegulatoryAzure(os.environ)
    try:
        out=root/"prior-delivery"
        require(delivery.restore(ds,DELIVERY_RELEASE,out)==pin["independent_restore"],"prior exact delivery readback")
    finally:ds.close()
    pack=out/"web/cms-qcor-extension";m=json.loads((pack/"manifest.json").read_bytes())
    require(m["sources"]["FS-023"]["source_sha256"]==q.OLD_SHA and m["sources"]["FS-023"]["expected"]["rows"]==56226,"old CAH edition")
    rows=[]
    for bucket,pin in m["shards"].items():
        if not bucket.startswith("FS-023-"):continue
        raw=(pack/"shards"/(bucket+".json")).read_bytes()
        require(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"prior CAH shard")
        for ccn,v in json.loads(raw)["records"].items():
            for o,event,day,kind in v["rows"]:rows.append((o,ccn,event,day,kind))
    require(len(rows)==56226,"prior CAH scope")
    return sorted(rows)

def summary(rows,links,expected,prior,directory):
    result=validate(rows,expected)
    require(links==associations(rows,directory),"historical association parity")
    result.update(stored_rows=len(rows),association_states=dict(Counter(r[1] for r in links)),
                  distinct_exact_directory_candidates=len({(r[1],r[4]) for r,l in zip(rows,links) if l[1]=="one_exact_ccn_state_candidate"}),
                  association_rows_sha256=row_digest(links),historical_reduced_comparison=compare_prior(rows,prior),
                  confirmed_provider_links=0,confirmed_property_links=0,names_addresses_narratives_retained=0,
                  correction_fields_present=False,public_promotion=False,limits=LIMIT)
    return result

def write(path,rows,links):
    require(not path.exists(),"fresh projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,reported_ccn TEXT NOT NULL,
          survey_event TEXT NOT NULL,survey_date TEXT NOT NULL,reported_state TEXT,state_status TEXT NOT NULL,
          survey_type TEXT,survey_type_status TEXT NOT NULL,deficiency_tag TEXT,tag_type TEXT,tag_type_status TEXT NOT NULL,row_kind TEXT NOT NULL)""")
        db.execute("""CREATE TABLE directory_candidates(source_ordinal INTEGER PRIMARY KEY,
          association_state TEXT NOT NULL,directory_state TEXT)""")
        with db:
            db.executemany("INSERT INTO observations VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",rows)
            db.executemany("INSERT INTO directory_candidates VALUES(?,?,?)",links)

def read(path):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations","directory_candidates"},"table scope")
        require(tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==q.FIELDS and
                tuple(x[1] for x in db.execute("PRAGMA table_info(directory_candidates)"))==("source_ordinal","association_state","directory_state"),"column scope")
        return db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall(),db.execute("SELECT * FROM directory_candidates ORDER BY source_ordinal").fetchall()

def independent(store,national,root,expected,prior,directory):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pins={x["path"]:x for x in rec["files"]};prefix=rec["payload_prefix"];db=root/"restored.sqlite3";ap=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],ap)
    rows,links=read(db);s=summary(rows,links,expected,prior,directory);audit=json.loads(ap.read_bytes())
    require(s==audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"]
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and rec["publisher"]["sha256"]==DIGEST and rec["publisher"]["projected_rows_sha256"]==PROJECTED,"restored factual and candidate evidence")
    ext.unchanged(store,national)
    return rec

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);p.add_argument("--restore-only",action="store_true");args=p.parse_args();stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh output");expected=proof();a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cah-structured-") as td:
                root=Path(td);downloads=0;stage="prior_delivery";prior=old_rows(root);directory=old.load_directory()
                if not args.restore_only and storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete prior archive")
                    stage="publisher_fetch_and_pin";path=root/"source.xlsx";meta=q.acquire(path);downloads=1
                    require(all(meta[k]==expected["source"][k] for k in ("url","bytes","sha256")),"publisher edition changed")
                    stage="exact_field_projection";rows=[];result=q.qualify(path,rows.append)
                    require(all(result[k]==expected[k] for k in result),"source qualification parity")
                    links=associations(rows,directory);s=summary(rows,links,expected,prior,directory)
                    db=root/"projection.sqlite3";write(db,rows,links);require(read(db)==(rows,links),"local SQLite row parity")
                    meta.update(kind="cms_qcor_cah_structured_fields",projected_rows_sha256=PROJECTED,reduced_rows_sha256=REDUCED,
                                prior_workbook_sha256=q.OLD_SHA,qualification_run=46859801761,qualification_job=143385763849,
                                directory_sha256=old.DIR_PINS["hospital"][2],directory_release=old.DIR_PINS["hospital"][0],
                                prior_delivery_release=DELIVERY_RELEASE,source_workbook_retained=False,source_use_scope="Official public structured factual fields; minimal private projection; public reuse pending.")
                    audit={"publisher":meta,"summary":s,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"reuse_review":"pending"}
                    stage="immutable_archive";storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_restore";rec=independent(store,national,root,expected,prior,directory)
            out={"status":"PASS","source_sha256":DIGEST,"receipt":rec,"publisher_downloads":downloads,"independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("FACILITYSIGNAL_CAH_STRUCTURED_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,f"CAH structured archive stopped at {stage}; no source values emitted.\n")
if __name__=="__main__":main()
