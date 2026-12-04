"""Private immutable exact-edition ASC factual archive and independent readback.

No confirmed provider/property association, public delivery, raw workbook, names,
addresses, narratives or generic descriptions. Prior reduced edition unchanged.
"""
import argparse,hashlib,json,os,re,sqlite3,tempfile
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path

import azure_national_archive as a
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import qualify_qcor_asc_fields as q
from scripts import regulatory_blob_delivery as delivery

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-qcor-asc-structured-fields"
DIGEST="829b8860894b7a723e727cfa90439ae330bcab12e83d76bf500ef15d10c5e664"
PROJECTED="e7071bb1d96bf66aa071194dacd864a4b405e171656f2423067530ca88ade8e7"
REDUCED="8d6a1ee1b482169843681653219d19882c2422ae459dbdf44001a0c55bf00e66"
PROOF=ROOT/"research/qcor_asc_field_qualification_20261204.json"
PRIOR_PIN=ROOT/"research/regulatory_blob_delivery_opo_receipt_20261202.json"
PRIOR_RELEASE="19256cba72fcd8dc6b09fc221a50d78be8b710d875c314ea8c373150131897b9"
SCOPE=("Exact separately acquired ASC historical source observations, not unique inspections, current compliance or physical sites. "
       "Long source identifiers stay in the ASC namespace; no six-character CCN conversion or automatic linkage. "
       "Unknown survey types and unqualified literals withheld with explicit states; names, addresses, descriptions, narratives, "
       "raw source and correction inferences excluded. Preserve the earlier reduced edition; public reuse pending.")

def proof():
    p=json.loads(PROOF.read_bytes());v=p["result"]
    require(p["status"]=="INDEPENDENT_ARTIFACT_RECONCILED" and p["source_commit"]=="36e07822b9dfa1ff893ff73c21cd3fc6241550c9"
            and p["workflow_run"]==47318801242 and p["job_id"]==144992643343
            and p["artifact"]=={"id":15832357714,"bytes":1799,"sha256":"61b2e97bbe348b2bb6596b8d1e225d789401f2731ab065ff1da97ceb178b2b86","json_sha256":"94b43d827c779505fcbc8466ae9ecff7ca0781a61308bd66b3d52ed7f20e4b82","independently_rehashed":True}
            and v["status"]=="FIELD_RECOVERY_QUALIFIED" and v["source_id"]=="FS-025"
            and v["source"]["sha256"]==DIGEST and v["source"]["bytes"]==37461627
            and v["source"]["url"]==q.URL and v["source"]["report_url"]==q.REPORT
            and v["historical_archive_sha256"]==q.OLD_SHA and v["same_historical_workbook"] is False
            and v["source_observations"]==61524 and v["blank_rows"]==0
            and v["header"]==list(q.HEADER) and v["projected_fields"]==list(q.FIELDS)
            and v["projected_rows_sha256"]==PROJECTED and v["reduced_rows_sha256"]==REDUCED
            and v["enriched_row_kinds"]=={"memo":19111,"nonmemo_tag":42413}
            and v["survey_type_status"]=={"recognized_literal":55883,"unqualified_literal":5641}
            and v["state_status"]=={"qualified_postal_code":61524}
            and v["public_promotion"] is False and v["reuse_review"]=="pending"
            and v["azure_writes"]==v["names_addresses_narratives_retained"]==v["retained_row_level_records"]
                ==v["confirmed_provider_links"]==v["confirmed_property_links"]==0,
            "exact independently verified ASC source qualification")
    return v

def row_digest(rows):
    h=hashlib.sha256()
    for r in rows:h.update(q.encoded(list(r))+b"\n")
    return h.hexdigest()

def reduced_rows(rows):
    return [(r[0],r[1],r[2],r[3],r[11]) for r in rows]

def enriched_kind(tag,tag_type,status):
    if status=="unqualified_literal" or (tag and status=="missing"):return "unresolved_tag_kind"
    t=tag_type.casefold() if tag_type is not None else None
    if tag and t=="memo" and tag.endswith("0000"):return "memo"
    if tag and (tag.endswith("0000") or t=="memo"):return "unresolved_tag_kind"
    if tag and t in {"standard","condition","requirement","element"}:return "nonmemo_tag"
    if tag is None and status=="missing":return "no_tag_reported"
    return "unresolved_tag_kind"

def validate(rows,expected):
    require(len(rows)==expected["source_observations"] and row_digest(rows)==expected["projected_rows_sha256"]
            and row_digest(reduced_rows(rows))==expected["reduced_rows_sha256"],"exact projection and reduced digest")
    kinds=Counter();enriched=Counter();states=Counter();ss=Counter();sv=Counter();svs=Counter();tv=Counter();tvs=Counter()
    providers=set();contexts=set();events=set();tagged=set();unknown=Counter()
    for i,r in enumerate(rows,2):
        require(len(r)==len(q.FIELDS),"field scope")
        o,ident,event,day,st,st_status,survey,survey_status,tag,tt,tt_status,kind,new_kind=r
        require(type(o) is int and o==i and isinstance(ident,str) and re.fullmatch(r"[0-9]{2}C[0-9]{7}",ident)
                and isinstance(event,str) and len(event)<=32 and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*",event)
                and date.fromisoformat(day).isoformat()==day,"source-native ordinal/identifier/event/date")
        require(st_status in {"qualified_postal_code","missing","unqualified_literal"}
                and ((st in q.STATES) if st_status=="qualified_postal_code" else st is None),"source jurisdiction")
        for name,val,status,allowed in (("survey_type",survey,survey_status,q.SURVEY_TYPES),("tag_type",tt,tt_status,q.TAG_TYPES)):
            require(status in {"recognized_literal","missing","unqualified_literal"}
                    and ((val is not None and q.category(val,allowed)==(val,status)) if status=="recognized_literal" else val is None),
                    "bounded source literal and state")
            if status=="unqualified_literal":unknown[name]+=1
        if st_status=="unqualified_literal":unknown["reported_state"]+=1
        require(tag is None or isinstance(tag,str) and re.fullmatch(r"[A-Z][0-9]{4}",tag),"tag domain")
        legacy="memo" if tt is not None and tt.casefold()=="memo" or tag and tag.endswith("0000") else "nonmemo_tag" if tag else "no_tag_reported"
        require(kind==legacy and new_kind==enriched_kind(tag,tt,tt_status),"historical and enriched finding semantics")
        providers.add(ident);events.add((ident,event,day));kinds[kind]+=1;enriched[new_kind]+=1
        ss[st_status]+=1;svs[survey_status]+=1;tvs[tt_status]+=1
        if st is not None:states[st]+=1;contexts.add((ident,st))
        if survey is not None:sv[survey]+=1
        if tt is not None:tv[tt]+=1
        if kind=="nonmemo_tag":tagged.add((ident,event,day))
    actual={"source_observations":len(rows),"distinct_provider_keys":len(providers),"distinct_reported_ccn_state_contexts":len(contexts),
            "source_scoped_event_keys":len(events),"event_keys_with_nonmemo_tags":len(tagged),"event_keys_without_nonmemo_tags":len(events-tagged),
            "row_kinds":dict(kinds),"enriched_row_kinds":dict(enriched),"reported_state_counts":dict(states),"state_status":dict(ss),
            "recognized_survey_types":dict(sv),"survey_type_status":dict(svs),"recognized_tag_types":dict(tv),"tag_type_status":dict(tvs),
            "unqualified_literal_counts":dict(unknown),"survey_date_min":min(r[3] for r in rows),"survey_date_max":max(r[3] for r in rows)}
    require(all(actual[k]==expected[k] for k in actual),"independent full source grain reconciliation")
    return actual

def compare_prior(rows,prior):
    new=reduced_rows(rows);before={r[0]:r[1:] for r in prior};after={r[0]:r[1:] for r in new}
    require(len(before)==len(prior) and len(after)==len(new),"unique ordinal within edition")
    c,d=Counter(r[1:] for r in prior),Counter(r[1:] for r in new)
    overlap=sum((c&d).values())
    return {"prior_observations":len(prior),"new_observations":len(new),"exact_reduced_tuple_multiset_overlap":overlap,
            "prior_only_tuple_occurrences":len(prior)-overlap,"new_only_tuple_occurrences":len(new)-overlap,
            "same_ordinal_reduced_tuple_matches":sum(before[k]==after[k] for k in before.keys()&after.keys()),
            "prior_reduced_rows_sha256":row_digest(sorted(prior)),"new_reduced_rows_sha256":row_digest(new),
            "same_reduced_ordinal_population":before==after,"same_raw_workbook":False}

def old_rows(root):
    pin=json.loads(PRIOR_PIN.read_bytes())
    require(pin["release"]==PRIOR_RELEASE and pin["prior_eight_zip_hashes_unchanged"] is True,"exact prior reduced delivery pin")
    ds=delivery.RegulatoryAzure(os.environ)
    try:
        out=root/"prior-delivery"
        require(delivery.restore(ds,PRIOR_RELEASE,out)==pin["independent_restore"],"exact prior delivery readback")
    finally:ds.close()
    pack=out/"web/cms-qcor-extension";m=delivery.decode((pack/"manifest.json").read_bytes())
    require(m["sources"]["FS-025"]["source_sha256"]==q.OLD_SHA and m["sources"]["FS-025"]["expected"]["rows"]==61443,"old ASC edition")
    rows=[]
    for bucket,p in m["shards"].items():
        if not bucket.startswith("FS-025-"):continue
        raw=(pack/"shards"/(bucket+".json")).read_bytes()
        require(len(raw)==p["bytes"] and hashlib.sha256(raw).hexdigest()==p["sha256"],"prior ASC shard")
        for ident,v in delivery.decode(raw)["records"].items():
            require(re.fullmatch(r"[0-9]{2}C[0-9]{7}",ident) is not None,"prior ASC namespace")
            for o,event,day,kind in v["rows"]:rows.append((o,ident,event,day,kind))
    require(len(rows)==len({r[0] for r in rows})==61443 and len({r[1] for r in rows})==4482
            and len({r[1:4] for r in rows})==13755,"prior reduced ASC population")
    return sorted(rows)

def summary(rows,expected,prior):
    s=validate(rows,expected)
    s.update(stored_rows=len(rows),projected_rows_sha256=row_digest(rows),reduced_rows_sha256=row_digest(reduced_rows(rows)),
             projected_fields=list(q.FIELDS),historical_reduced_comparison=compare_prior(rows,prior),
             identifier_namespace="ASC_REPORTED_LONG_IDENTIFIER",confirmed_provider_links=0,confirmed_property_links=0,
             association_status="separate_registry_crosswalk_required",names_addresses_narratives_retained=0,
             correction_fields_present=False,public_promotion=False,limits=SCOPE)
    return s

def write(path,rows):
    require(not path.exists(),"fresh projection")
    with closing(sqlite3.connect(path)) as db:
        db.execute("""CREATE TABLE observations(source_ordinal INTEGER PRIMARY KEY,reported_ccn TEXT NOT NULL,
          survey_event TEXT NOT NULL,survey_date TEXT NOT NULL,reported_state TEXT,state_status TEXT NOT NULL,
          survey_type TEXT,survey_type_status TEXT NOT NULL,deficiency_tag TEXT,tag_type TEXT,tag_type_status TEXT NOT NULL,
          row_kind TEXT NOT NULL,enriched_row_kind TEXT NOT NULL)""")
        with db:db.executemany("INSERT INTO observations VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",rows)

def read(path):
    with closing(readonly(path)) as db:
        check_integrity(db)
        require({r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations"}
                and tuple(r[1] for r in db.execute("PRAGMA table_info(observations)"))==q.FIELDS,"exact SQLite field inventory")
        return db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()

def independent(store,national,root,expected,prior):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pins={x["path"]:x for x in rec["files"]};prefix=rec["payload_prefix"];db=root/"restored.sqlite3";ap=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],ap)
    s=summary(read(db),expected,prior);audit=json.loads(ap.read_bytes());pub=rec["publisher"]
    require(s==audit["summary"]==rec["summary"] and audit["publisher"]==pub
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and pub["sha256"]==DIGEST and pub["projected_rows_sha256"]==PROJECTED
            and pub["prior_delivery_release"]==PRIOR_RELEASE and pub["prior_workbook_sha256"]==q.OLD_SHA
            and pub["qualification_run"]==47318801242 and pub["source_workbook_retained"] is False
            and rec["reuse_review"]=="pending" and rec["public_promotion"] is False,"independent exact projection and receipt")
    ext.unchanged(store,national)
    return rec

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--restore-only",action="store_true");p.add_argument("--linkage-receipt",type=Path);args=p.parse_args();stage="preflight"
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        if args.linkage_receipt is not None:
            require(args.restore_only and args.linkage_receipt!=args.receipt and not args.linkage_receipt.exists()
                    and not args.linkage_receipt.resolve().is_relative_to(ROOT),"linkage only in isolated independent readback")
        expected=proof();q.validate_prior();a.run_key(os.environ);os.umask(0o077)
        store=storage.SourceAzure(os.environ)
        try:
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="asc-structured-") as td:
                root=Path(td);downloads=0;stage="prior_delivery";prior=old_rows(root)
                if not args.restore_only and storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete prior archive; stop without fetching")
                    stage="publisher_exact_edition";path=root/"source.xlsx";meta=q.acquire(path);downloads=1
                    require(all(meta[k]==expected["source"][k] for k in ("url","report_url","bytes","sha256")),"publisher edition drift")
                    stage="exact_projection";rows=[];result=q.qualify(path,rows.append)
                    require(all(result[k]==expected[k] for k in result),"publisher qualification parity")
                    s=summary(rows,expected,prior);db=root/"projection.sqlite3";write(db,rows);require(read(db)==rows,"local SQLite parity")
                    meta.update(kind="cms_qcor_asc_structured_fields",projected_rows_sha256=PROJECTED,reduced_rows_sha256=REDUCED,
                                prior_workbook_sha256=q.OLD_SHA,qualification_run=47318801242,qualification_job=144992643343,
                                prior_delivery_release=PRIOR_RELEASE,source_workbook_retained=False,
                                source_use_scope="Minimal private factual projection; public reuse pending")
                    audit={"publisher":meta,"summary":s,"projection_sha256":sha(db),"projection_bytes":db.stat().st_size,"reuse_review":"pending"}
                    stage="immutable_archive";storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_restore";rec=independent(store,national,root,expected,prior)
                if args.linkage_receipt is not None:
                    stage="independent_registry_linkage"
                    from scripts import qualify_qcor_asc_registry_linkage as linkage
                    evidence=linkage.qualify(read(root/"restored.sqlite3"),rec,root/"prior-delivery/web/cms-certification")
                    ext.unchanged(store,national)
                    with args.linkage_receipt.open("xb") as f:f.write(a.encode(evidence))
                    print("FACILITYSIGNAL_ASC_REGISTRY_LINKAGE",json.dumps(evidence,sort_keys=True),flush=True)
            out={"status":"PASS","source_sha256":DIGEST,"receipt":rec,"publisher_downloads":downloads,
                 "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("FACILITYSIGNAL_ASC_STRUCTURED_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception as e:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(e.__traceback__)[-6:]]
        p.exit(1,"ASC private archive stopped; "+json.dumps({"stage":stage,"type":type(e).__name__,"locations":locations})+"; no row values emitted.\n")

if __name__=="__main__":main()
