"""Append source-qualified HHA structured fields to the exact immutable prior projection.

No narratives, addresses, names, arbitrary header text, publication or identity merges.
One bounded exact publisher workbook retrieval on trusted main only if the new archive
does not already exist. Readback never requests the publisher.
"""
import argparse,hashlib,json,os,re,sqlite3,tempfile
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path
import openpyxl
import azure_national_archive as a
from build_combined import require,sha,readonly,check_integrity
from scripts import archive_qcor_hha_current as prior
from scripts import archive_qcor_hospice as common
from scripts import enrich_qcor_hospice as bounded
from scripts import qualify_qcor_hha_fields as source

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-qcor-hha-current-enriched-structured"
PIN=ROOT/"research/qcor_hha_current_verified_association_20261203.json"
ROLES={
    "reported_tag_level":{"condition, standard, or memo tag","tag type","deficiency tag type"},
    "reported_ij":{"immediate jeopardy","immediate jeopardy (ij)","immediate jeopardy (y/n)","immediate jeopardy (yes/no)","immediate jeopardy?"},
    "reported_certification":{"certification status"},
    "reported_cfr":{"cited regulation, cfr"},
    "reported_visit":{"survey visit number","survey visit","survey visit no.","survey visit #"},
}
EXTRA=tuple(k for role in ROLES for k in (role,role+"_status"))+("enriched_row_kind","disclosure_review_state")
COLS=prior.COLS+EXTRA
LEVEL={"condition","standard","memo","condition-level","standard-level"}
SCOPE=("Exact posted HHA source, October 2021–September 2026. Prior 20 columns unchanged, "
       "append source-native structured categories and bounded references only. Historical observations; "
       "no current certification/compliance, inferred correction, unique-survey or physical site claim. "
       "State agency and AO kept separate. Disclosure-screen candidates only under QSO-25-19-All and "
       "42 CFR 401.126(b)(2)(ii)(A); no blanket public approval. No patient/practitioner information, "
       "names, addresses, narrative, generic description or raw source workbook retained.")

def proof():
    p=json.loads(PIN.read_text())
    require(p["status"]=="INDEPENDENT_ARTIFACT_RECONCILED" and p["archive_run"]==47207327486
            and p["association_run"]==47211673976 and p["archive_artifact_independently_rehashed"] is True
            and p["readback_artifact_independently_rehashed"] is True
            and p["association_artifact_independently_rehashed"] is True
            and p["archive_receipt_sha256"]=="5213eae237943527e8be1637f7060951b21388125fc34f218acb3439d6c0f584"
            and p["source_sha256"]==prior.DIGEST and p["source_observations"]==prior.N
            and p["prior_projection_sha256"]=="ed2c34ae542940349de387fcf97e5fd16aa467271743b71f18e761775e6d5a28"
            and p["public_promotion"] is False,"exact archive and association proof")
    return p

def mapping(header):
    require(len(header)==len(set(header)) and all(isinstance(x,str) for x in header),"unique headers")
    normalized=[" ".join(x.split()).casefold() for x in header]
    out={}
    for role,labels in ROLES.items():
        hits=[i for i,x in enumerate(normalized) if x in labels]
        require(len(hits)<=1,"ambiguous exact field role")
        if hits:out[role]=hits[0]
    require(out.get("reported_tag_level")==16 and out.get("reported_certification")==7 and out.get("reported_cfr")==15,
            "required exact reviewed header anchors")
    return out

def disclosure(d):
    if d["survey_authority_status"]!="qualified" or d["survey_date_status"]!="qualified":
        return "held_unqualified_authority_or_date"
    day=d["survey_date"];authority=d["survey_authority"]
    try:
        if not isinstance(day,str) or not date(2021,10,1)<=date.fromisoformat(day)<=date(2026,9,30):
            return "held_unqualified_authority_or_date"
    except ValueError:
        return "held_unqualified_authority_or_date"
    if not isinstance(authority,str) or authority.casefold() not in common.AUTHORITY:
        return "held_unqualified_authority_or_date"
    return "posted_sa_factual_review_candidate" if authority.casefold() in common.STATE_AUTHORITY else "posted_ao_hha_factual_review_candidate"

def kind(tag,ts,level,ls):
    if ts=="blank" and ls=="blank":return "no_tag_reported"
    if ts!="qualified" or ls!="qualified":return "unresolved_tag_kind"
    if level.casefold()=="memo":return "memo"
    if tag.endswith(("0000","9999")):return "tag_level_conflict"
    return "nonmemo_tag"

def extend(old,raw,m):
    d=dict(zip(prior.COLS,old));use=disclosure(d)
    sa=use=="posted_sa_factual_review_candidate"
    funcs={"reported_tag_level":lambda x:common.literal(x,LEVEL),
           "reported_ij":lambda x:common.literal(x,common.YES_NO),
           "reported_certification":lambda x:common.literal(x,common.CERTIFICATION),
           "reported_cfr":bounded.cfr,"reported_visit":common.visit}
    vals={}
    for role,fn in funcs.items():
        if role not in m:vals[role]=(None,"unresolved_header");continue
        v=raw[m[role]]
        if role in ("reported_certification","reported_visit") and not sa and not common.blank(v):
            vals[role]=(None,"authority_scope_held")
        else:vals[role]=fn(v)
    level,ls=vals["reported_tag_level"]
    return tuple(old)+tuple(v for role in ROLES for v in vals[role])+(kind(d["deficiency_tag"],d["deficiency_tag_status"],level,ls),use)

def summarize(rows,old_summary,old_map,m,expected=prior.N):
    require(len(rows)==expected,"full population")
    old=[tuple(r[:len(prior.COLS)]) for r in rows]
    require(prior.summarize(old,expected,old_map)==old_summary,"all prior columns and row states unchanged")
    counts={role:Counter() for role in ROLES};kinds=Counter();eligibility=Counter()
    for o,r in enumerate(rows,2):
        require(len(r)==len(COLS) and r[0]==o,"enriched ordinal/schema")
        d=dict(zip(COLS,r));use=disclosure(d)
        require(use==d["disclosure_review_state"],"source authority/date disposition")
        for role in ROLES:
            v,s=d[role],d[role+"_status"];counts[role][s]+=1
            require(s in {"qualified","bounded_reported_reference","blank","unqualified_literal","unresolved_header","authority_scope_held"},"closed field states")
            require((s in {"qualified","bounded_reported_reference"})==(isinstance(v,str) and bool(v)),"literal presence parity")
            require((s=="unresolved_header")==(role not in m),"exact field mapping parity")
            if role in ("reported_certification","reported_visit") and use!="posted_sa_factual_review_candidate":
                require(v is None,"non-SA certification/visit held")
            if v is not None:
                checker={"reported_tag_level":lambda x:common.literal(x,LEVEL),
                         "reported_ij":lambda x:common.literal(x,common.YES_NO),
                         "reported_certification":lambda x:common.literal(x,common.CERTIFICATION),
                         "reported_cfr":bounded.cfr,"reported_visit":common.visit}[role]
                require(checker(v)==(v,s),"exact retained category contract")
        k=kind(d["deficiency_tag"],d["deficiency_tag_status"],d["reported_tag_level"],d["reported_tag_level_status"])
        require(k==d["enriched_row_kind"],"kind parity");kinds[k]+=1;eligibility[use]+=1
    require(sum(kinds.values())==sum(eligibility.values())==expected and all(sum(c.values())==expected for c in counts.values()),"full field count")
    return {"source_observations":expected,"stored_rows":expected,"projected_columns":list(COLS),
            "prior_projection_sha256":old_summary["projected_rows_sha256"],"projected_rows_sha256":common.rows_digest(rows),
            "enriched_field_states":{k:dict(sorted(v.items())) for k,v in counts.items()},"row_kinds":dict(sorted(kinds.items())),
            "disclosure_review_states":dict(sorted(eligibility.items())),"source_rows_removed_as_duplicates":0,
            "retained_narratives":0,"confirmed_facility_associations":0,"confirmed_property_links":0,"public_promotion":False,"scope":SCOPE}

def project(path,p,old_rows,old_map):
    book=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
    try:
        require(len(book.worksheets)==1,"one worksheet")
        sheet=book.worksheets[0];sheet.reset_dimensions();it=iter(sheet.iter_rows(values_only=True));header=tuple(next(it,()))
        require(len(header)==30 and hashlib.sha256(source.encoded(list(map(str,header)))).hexdigest()==prior.HEADER_DIGEST
                and prior.role_map(header)==old_map,"exact immutable header")
        m=mapping(header);presence=[Counter() for _ in header];out=[]
        for o,raw in enumerate(it,2):
            require(o<=prior.N+1 and len(raw)<=30 and any(not common.blank(v) for v in raw),"source row bounds")
            raw=tuple(raw)+(None,)*(30-len(raw))
            old=prior.project_row(o,raw,old_map)
            require(old==old_rows[o-2],"exact original row parity")
            for i,v in enumerate(raw):presence[i]["blank" if common.blank(v) else "nonblank"]+=1
            out.append(extend(old,raw,m))
        require(len(out)==len(old_rows)==prior.N and [dict(c) for c in presence]==p["column_presence"],"all source field presence")
        inv=[{"role":role,"ordinal":i+1,"header_sha256":hashlib.sha256(header[i].encode()).hexdigest()} for role,i in sorted(m.items())]
        return out,m,inv
    finally:book.close()

def write(rows,path):
    require(not path.exists(),"fresh database")
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,"+",".join(c+" TEXT" for c in COLS[1:])+")")
        with db:db.executemany("INSERT INTO observations VALUES("+",".join("?" for _ in COLS)+")",rows)

def read(path,old_summary,old_map,m):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations"}
                and tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==COLS,"exact schema")
        rows=db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()
    return rows,summarize(rows,old_summary,old_map,m)

def restore(store,national,root,old,old_map,pin):
    rec=prior.storage.existing(store,KEY,prior.DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"] and rec["public_promotion"] is False,"exact enriched receipt")
    pins={x["path"]:x for x in rec["files"]};prefix=rec["payload_prefix"];db=root/"enriched-restored.sqlite3";audit_path=root/"enriched-restored-audit.json"
    prior.ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    prior.ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],audit_path)
    audit=json.loads(audit_path.read_bytes());m=audit["role_mapping"]
    require(set(m)<=set(ROLES) and len(set(m.values()))==len(m) and m.get("reported_tag_level")==16 and m.get("reported_certification")==7 and m.get("reported_cfr")==15
            and {x["role"]:x["ordinal"]-1 for x in audit["mapped_header_inventory"]}==m,"mapped header inventory")
    rows,s=read(db,old["summary"],old_map,m)
    require(s==audit["summary"]==rec["summary"] and audit["publisher"]==rec["publisher"]
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and rec["publisher"]["prior_receipt_sha256"]==pin["archive_receipt_sha256"]
            and rec["publisher"]["projected_rows_sha256"]==common.rows_digest(rows),"independent enriched parity")
    prior.ext.unchanged(store,national);return rec

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--receipt",type=Path,required=True);parser.add_argument("--restore-sha256");args=parser.parse_args()
    stage="preflight";progress={"stage":"none","report_requests":0,"workbook_requests":0}
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"isolated receipt")
        pin=proof();p=prior.proof();source.validate_prior();a.run_key(os.environ);os.umask(0o077)
        store=prior.storage.SourceAzure(os.environ)
        try:
            national=prior.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hha-enriched-") as td:
                root=Path(td);stage="restore_original"
                old,inventory=prior.independent(store,national,root,p)
                require(hashlib.sha256(a.encode(old)).hexdigest()==pin["archive_receipt_sha256"],"independently verified prior receipt")
                old_map={x["role"]:x["ordinal"]-1 for x in inventory if x["role"] is not None}
                old_rows,s=prior.read(root/"restored.sqlite3",old_map)
                require(s==old["summary"],"original summary")
                if args.restore_sha256:require(args.restore_sha256==prior.DIGEST,"exact restore pin")
                elif prior.storage.existing(store,KEY,prior.DIGEST) is None:
                    require(not list(store.list(prior.storage.prefix_for(KEY,prior.DIGEST)+"/files")),"incomplete enriched archive")
                    stage="publisher_acquisition";path=root/"source.xlsx";meta=source.acquire(path,progress)
                    require(all(meta[k]==p["source"][k] for k in ("sha256","bytes","url")),"exact original edition")
                    stage="enriched_projection";rows,m,inv=project(path,p,old_rows,old_map)
                    s=summarize(rows,old["summary"],old_map,m)
                    db=root/"projection.sqlite3";write(rows,db);back,check=read(db,old["summary"],old_map,m)
                    require(back==rows and check==s,"local enriched parity")
                    meta.update(kind=KEY,projection_schema=1,source_workbook_retained=False,prior_receipt_sha256=pin["archive_receipt_sha256"],
                                projected_rows_sha256=s["projected_rows_sha256"],original_header_sha256=prior.HEADER_DIGEST,source_use_scope=SCOPE)
                    audit={"publisher":meta,"summary":s,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,
                           "role_mapping":m,"mapped_header_inventory":inv,"reuse_review":"pending"}
                    stage="immutable_private_archive";prior.storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_readback";rec=restore(store,national,root,old,old_map,pin)
            result={"status":"PASS","source_sha256":prior.DIGEST,"publisher_downloads":progress["workbook_requests"],"receipt":rec,
                    "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(result))
            print("FACILITYSIGNAL_HHA_ENRICHED",json.dumps(result,sort_keys=True),flush=True)
        finally:store.close()
    except Exception as exc:
        from urllib.error import HTTPError
        parser.exit(1,json.dumps({"status":"FAILED_CLOSED","stage":stage,"transport_stage":progress["stage"],
                                  "exception_type":type(exc).__name__,"http_status":exc.code if isinstance(exc,HTTPError) else progress.get("http_status"),
                                  "publisher_workbook_requests":progress["workbook_requests"],"public_promotion":False})+"\n")
if __name__=="__main__":main()
