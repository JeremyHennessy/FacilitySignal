"""Enrich exact hospice archive with authoritative CCN prefix and bounded CFR fields.

No publisher narratives, names, addresses or descriptions retained. Original
24-column projection remains immutable; new fields are appended, not rewritten.
"""
import argparse, hashlib, json, os, re, sqlite3, tempfile
from collections import Counter
from contextlib import closing
from pathlib import Path
import openpyxl
import azure_national_archive as a
from build_combined import require,sha,readonly,check_integrity
from scripts import archive_qcor_hospice as prior
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import qualify_qcor_hospice_workbook as source

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-qcor-hospice-enriched-structured"
DIGEST=prior.DIGEST
PIN=ROOT/"research/qcor_hospice_archive_receipt_20261203.json"
DIAG=ROOT/"research/qcor_hospice_held_fields_diagnostic_receipt_20261203.json"
CODES=ROOT/"research/cms_hospice_ccn_prefix_reference_20261203.json"
EXTRA=("qualified_ccn_literal","ccn_prefix_state","ccn_qualification","event_literal","event_literal_status","cfr_literal","cfr_literal_status")
COLS=prior.COLS+EXTRA
CFR=re.compile(r"(?:42\s+CFR\s+)?[0-9]{1,3}\.[0-9]{1,4}(?:\([A-Za-z0-9]{1,5}\))*(?:\s*[,;]\s*(?:42\s+CFR\s+)?[0-9]{1,3}\.[0-9]{1,4}(?:\([A-Za-z0-9]{1,5}\))*)*\Z",re.I)
COMPOUND=re.compile(r"[A-Za-z]{3}[0-9]{4}[./:_][A-Za-z]{3}[./:_][0-9]{2,7}[./:_][A-Za-z]\Z")
# Explicit normalization of reported publisher state labels, not CCN inference.
STATE_LABELS={"alabama":"AL","alaska":"AK","arizona":"AZ","arkansas":"AR","california":"CA","colorado":"CO","connecticut":"CT","delaware":"DE","district of columbia":"DC","florida":"FL","georgia":"GA","hawaii":"HI","idaho":"ID","illinois":"IL","indiana":"IN","iowa":"IA","kansas":"KS","kentucky":"KY","louisiana":"LA","maine":"ME","maryland":"MD","massachusetts":"MA","michigan":"MI","minnesota":"MN","mississippi":"MS","missouri":"MO","montana":"MT","nebraska":"NE","nevada":"NV","new hampshire":"NH","new jersey":"NJ","new mexico":"NM","new york":"NY","north carolina":"NC","north dakota":"ND","ohio":"OH","oklahoma":"OK","oregon":"OR","pennsylvania":"PA","rhode island":"RI","south carolina":"SC","south dakota":"SD","tennessee":"TN","texas":"TX","utah":"UT","vermont":"VT","virginia":"VA","washington":"WA","west virginia":"WV","wisconsin":"WI","wyoming":"WY","american samoa":"AS","guam":"GU","northern mariana islands":"MP","puerto rico":"PR","virgin islands":"VI","u.s. virgin islands":"VI","us virgin islands":"VI"}
STATE_LABELS.update({x.casefold():x for x in prior.STATES})
# Explicit aliases retained even when multiple source labels refer to VI.
STATE_LABELS.update({"virgin islands":"VI","u.s. virgin islands":"VI","us virgin islands":"VI"})
SCOPE=("Private enriched historical hospice structured archive, original projection preserved verbatim. "
       "Exact six-character CCN literal in documented hospice suffix range and state prefix only; "
       "same-state candidate qualification is not provider identity. Conflicting state remains unresolved. "
       "Padded numeric and bounded compound event literals retained as opaque source values, not merged "
       "or interpreted as survey or correction keys. Bounded CFR text is publisher-reported reference, "
       "not adjudicated legal meaning. Generic descriptions, unknown types and narratives remain held. "
       "No current status or public promotion.")

def codes():
    p=json.loads(CODES.read_text());out=p["prefix_state"]
    require(p["hospice_suffix_min"]==1500 and p["hospice_suffix_max"]==1799 and
            out["A0"]=="CA" and out["E1"]=="NV" and out["E2"]==out["E3"]=="TX"
            and out["D1"]=="NY" and out["B7"]=="AL" and
            set(out.values())==prior.STATES and all(re.fullmatch(r"[0-9A-E][0-9]",k) for k in out),
            "official prefix reference")
    return out

def proof():
    p=json.loads(PIN.read_text());x,y=p["archive"],p["independent_readback"];r=x["receipt"]
    d=json.loads(DIAG.read_text())
    require(p["workflow_run"]==47174096121 and p["independent_artifact_byte_rehash"] is True
            and p["independent_receipt_parity"] is True and x["status"]==y["status"]=="PASS"
            and r==y["receipt"] and r["summary"]["stored_rows"]==89041
            and r["source_sha256"]==DIGEST and y["publisher_downloads"]==0
            and r["publisher"]["projected_rows_sha256"]=="b9e35f080e91ea7c68abc4ab5e71457bf662b8132622cc0c05d8e55c4300c7ec"
            and d["run_id"]==47175791765 and d["artifact"]["independently_rehashed"] is True
            and d["diagnostic"]["prior_projection_sha256"]==r["publisher"]["projected_rows_sha256"]
            and d["diagnostic"]["unqualified_ccn_shape_counts"]=={"documented_additional_prefix_shape":19171}
            and d["diagnostic"]["cited_regulation_shape_counts"]=={"blank":17196,"bounded_cfr_text_shape":70790,"unqualified_text_shape":1055},
            "exact prior archive and diagnostic evidence")
    return r

def provider(value,state,prefixes):
    if prior.blank(value):return None,None,"blank"
    if isinstance(value,str) and value.casefold()=="pending":return None,None,"pending"
    if not isinstance(value,str) or not re.fullmatch(r"[0-9A-E][0-9]{5}",value):
        return None,None,"unqualified_shape"
    prefix=prefixes.get(value[:2])
    if prefix is None:return None,None,"unqualified_prefix"
    if not 1500<=int(value[2:])<=1799:return None,None,"outside_hospice_range"
    reported=STATE_LABELS.get((state or "").casefold())
    return value,prefix,("documented_same_state" if reported==prefix else
                          "reported_state_unresolved" if reported is None else "reported_state_conflict")

def event(value):
    ordinary,status=prior.event_id(value)
    if status=="qualified":return ordinary,"prior_qualified"
    if status=="blank":return None,"blank"
    if isinstance(value,str):
        if re.fullmatch(r"[0-9]{7} {1,2}",value):return value,"opaque_padded_numeric"
        if COMPOUND.fullmatch(value):return value,"opaque_compound"
    return None,"unqualified_literal"

def cfr(value):
    if prior.blank(value):return None,"blank"
    if isinstance(value,str) and len(value)<=120 and CFR.fullmatch(value.strip()) and not any(ord(c)<32 for c in value):
        return value,"bounded_reported_reference"
    return None,"unqualified_literal"

def extend(old,raw,prefixes):
    require(len(raw)==29,"source width")
    d=dict(zip(prior.COLS,old))
    return tuple(old)+provider(raw[0],d["reported_state"],prefixes)+event(raw[11])+cfr(raw[15])

def summarize(rows,pin,prefixes,expected=89041):
    require(len(rows)==expected,"population")
    old=[tuple(r[:len(prior.COLS)]) for r in rows]
    summary=prior.summarize(old,expected)
    require(summary==pin["summary"] and prior.rows_digest(old)==pin["publisher"]["projected_rows_sha256"],
            "original immutable projection parity")
    states=Counter();additional=Counter();events=Counter();refs=Counter()
    distinct=set();ctx=set();held_ccn=0
    for ordinal,row in enumerate(rows,2):
        require(len(row)==len(COLS) and row[0]==ordinal,"enriched schema")
        d=dict(zip(COLS,row));v=d["qualified_ccn_literal"];st=d["ccn_prefix_state"];kind=d["ccn_qualification"]
        if v is not None:
            require(provider(v,d["reported_state"],prefixes)==(v,st,kind),"documented CCN parity")
            distinct.add(v)
            if kind=="documented_same_state":ctx.add((v,st))
        else:
            require(st is None and kind in {"blank","pending","unqualified_shape","unqualified_prefix","outside_hospice_range"},"held CCN")
        states[kind]+=1
        if d["reported_ccn_status"]=="unqualified_literal":additional[kind]+=1
        ev=d["event_literal"];evs=d["event_literal_status"]
        require((ev is None and evs in {"blank","unqualified_literal"}) or
                (ev is not None and event(ev)==(ev,evs)),"event literal contract")
        if d["survey_event_status"]=="qualified":require(ev==d["survey_event"] and evs=="prior_qualified","prior event parity")
        rv=d["cfr_literal"];rs=d["cfr_literal_status"]
        require((rv is None and rs in {"blank","unqualified_literal"}) or
                (rv is not None and cfr(rv)==(rv,rs)),"CFR literal contract")
        events[evs]+=1;refs[rs]+=1
    require(sum(states.values())==sum(events.values())==sum(refs.values())==expected,"full field population")
    require(sum(additional.values())==summary["field_states"]["reported_ccn"].get("unqualified_literal",0),"additional CCN parity")
    return {"source_observations":expected,"stored_rows":expected,"prior_projection_sha256":pin["publisher"]["projected_rows_sha256"],
            "projected_rows_sha256":prior.rows_digest(rows),"ccn_qualification_counts":dict(states),
            "prior_held_ccn_dispositions":dict(additional),"distinct_documented_ccn_literals":len(distinct),
            "distinct_same_state_ccn_contexts":len(ctx),"event_literal_states":dict(events),"cfr_literal_states":dict(refs),
            "projected_columns":list(COLS),"held_original_column_ordinals":[2,3,4,6,7,15]+list(range(19,30)),
            "source_rows_removed_as_duplicates":0,"confirmed_facility_associations":0,"confirmed_property_links":0,
            "retained_narratives":0,"public_promotion":False,"scope":SCOPE}

def project(path,q,pin,prefixes,prior_rows):
    source.safe_zip(path,"xl/workbook.xml",2_000_000_000)
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(book.worksheets)==1,"worksheet")
        sheet=book.worksheets[0];sheet.reset_dimensions();it=iter(sheet.iter_rows(values_only=True))
        header=tuple(next(it,()))
        require(len(header)==29 and hashlib.sha256(prior.encode(header)).hexdigest()==prior.HEADER_DIGEST,"exact original header")
        presence=[Counter() for _ in header];out=[]
        for ordinal,raw in enumerate(it,2):
            require(ordinal<=89042 and len(raw)<=29,"row bound")
            raw=tuple(raw)+(None,)*(29-len(raw))
            old=prior.project_row(ordinal,raw)
            require(old==prior_rows[ordinal-2],"exact restored previous row parity")
            for i,c in enumerate(presence):c[source.shape(raw[i])]+=1
            out.append(extend(old,raw,prefixes))
        require(len(out)==len(prior_rows)==89041 and all(dict(c)==f["shape_counts"] for c,f in zip(presence,q["worksheets"][0]["fields"])),"original field profile parity")
        return out
    finally:book.close()

def write(rows,path):
    require(not path.exists(),"fresh projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,"+",".join(c+" TEXT" for c in COLS[1:])+")")
        with db:db.executemany("INSERT INTO observations VALUES("+",".join("?" for _ in COLS)+")",rows)

def read(path,pin,prefixes,expected=89041):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations"}
                and tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==COLS,"exact table scope")
        rows=db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()
    return rows,summarize(rows,pin,prefixes,expected)

def restore(store,national,root,pin,prefixes):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec and rec["base_receipt_sha256"]==national["receipt_sha256"],"enriched archive lineage")
    pins={x["path"]:x for x in rec["files"]};prefix=rec["payload_prefix"];db=root/"restored-enriched.sqlite3";audit_path=root/"restored-enriched-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],audit_path)
    rows,s=read(db,pin,prefixes);audit=json.loads(audit_path.read_bytes())
    require(s==audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"]
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and rec["publisher"]["projected_rows_sha256"]==prior.rows_digest(rows),"independent enriched parity")
    ext.unchanged(store,national);return rec

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True);p.add_argument("--restore-sha256");args=p.parse_args();stage="preflight"
    try:
        require(not args.receipt.exists(),"fresh receipt");q=prior.proof();pin=proof();prefixes=codes();a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hospice-enriched-") as tmp:
                root=Path(tmp);downloads=0
                stage="prior_archive_restore"
                require(prior.independent(store,national,root,q)==pin,"exact prior private archive")
                previous,_=prior.read(root/"restored.sqlite3",q)
                if args.restore_sha256:require(args.restore_sha256==DIGEST,"exact restore pin")
                elif storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete prior enriched archive")
                    stage="exact_edition_recovery";path=root/"source.xlsx"
                    meta=source.download(source.WORKBOOK,path,"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet");downloads=1
                    require(meta["sha256"]==DIGEST and meta["bytes"]==q["workbook"]["bytes"],"source drift")
                    stage="enriched_projection";rows=project(path,q,pin,prefixes,previous);s=summarize(rows,pin,prefixes)
                    db=root/"projection.sqlite3";write(rows,db);back,check=read(db,pin,prefixes)
                    require(back==rows and check==s,"local enriched parity")
                    meta.update(kind="hospice_enriched_structured",source_workbook_retained=False,
                                dictionary_sha256=prior.DICT_DIGEST,prior_projection_sha256=pin["publisher"]["projected_rows_sha256"],
                                projected_rows_sha256=prior.rows_digest(rows),projection_schema=1,
                                ccn_reference_sha256=sha(CODES),source_use_scope=SCOPE)
                    audit={"publisher":meta,"summary":s,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"reuse_review":"pending"}
                    stage="private_immutable_archive";storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_readback";rec=restore(store,national,root,pin,prefixes)
            out={"status":"PASS","source_sha256":DIGEST,"publisher_downloads":downloads,"receipt":rec,
                 "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("FACILITYSIGNAL_QCOR_HOSPICE_ENRICHED",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception:
        p.exit(1,"Hospice enriched archive stopped at "+stage+"; no source values emitted.\n")
if __name__=="__main__":main()
