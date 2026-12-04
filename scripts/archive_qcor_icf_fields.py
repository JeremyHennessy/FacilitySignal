"""Create-only exact ICF-IID factual private archive; independent row/selector readback."""
import argparse,hashlib,json,os,re,sqlite3,tempfile
from collections import Counter
from contextlib import closing
from datetime import date
from pathlib import Path
import azure_national_archive as a
from build_combined import require,sha,readonly,check_integrity
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts import regulatory_blob_delivery as delivery
from scripts import qualify_qcor_icf_fields as q

ROOT=Path(__file__).resolve().parents[1]
KEY="cms-qcor-icf-structured-fields"
DIGEST="95c23b4b2657386d28225e43cea70c49151bb7121ce9620e9c70d8b46a1265e2"
PROJECTED="7b5dfa582926373e39adfaae1a3e21264a5a261d96fac67eb3d31f7c5b377ce6"
REDUCED="86443ba6c6622509ca9a8a9915ed8535c59ff0a8ff74f1f7d26f10202b20c3b9"
PIN=ROOT/"research/qcor_icf_field_qualification_20261204.json"
PRIOR_PIN=ROOT/"research/regulatory_blob_delivery_opo_receipt_20261202.json"
PRIOR_RELEASE="19256cba72fcd8dc6b09fc221a50d78be8b710d875c314ea8c373150131897b9"
SCOPE=("Exact separately captured ICF-IID historical observations; source keys not confirmed providers or properties. "
       "Preserve exact two-letter selector membership and separate single-letter lexical evidence, unknown survey types and memo semantics. "
       "No correction, current compliance, names, addresses, descriptions, narratives, raw workbook or public release. Prior reduced edition preserved.")

def proof():
    p=json.loads(PIN.read_bytes());v=p["result"]
    require(p["status"]=="INDEPENDENT_ARTIFACT_RECONCILED" and p["source_commit"]=="70d82e093d53d417607b89ecd3cf9c035b3d4d4f"
            and p["workflow_run"]==47322046189 and p["job_id"]==145003715930
            and p["artifact"]=={"id":15834013174,"bytes":2204,"sha256":"6b9f3d45bcf0cb6aed3ebb540a1c3e49f83b83bd796d9c1f2a21c8de07ab7129","json_sha256":"cc59640bed3ca9b0b590c7fd0f176bd2199156030f01fcf65baf14d393570f8b","independently_rehashed":True}
            and v["status"]=="FIELD_RECOVERY_QUALIFIED" and v["source_id"]=="FS-031"
            and v["source"]["sha256"]==DIGEST and v["source"]["bytes"]==254857586
            and v["source"]["url"]==q.URL and v["source"]["report_url"]==q.REPORT
            and v["historical_archive_sha256"]==q.OLD_SHA and v["same_historical_workbook"] is False
            and v["source_observations"]==385707 and v["blank_rows"]==0
            and v["header"]==list(q.HEADER) and v["projected_fields"]==list(q.FIELDS)
            and v["projected_rows_sha256"]==PROJECTED and v["reduced_rows_sha256"]==REDUCED
            and v["enriched_row_kinds"]=={"memo":143841,"nonmemo_tag":241866}
            and v["survey_type_status"]=={"recognized_literal":345382,"unqualified_literal":40325}
            and v["state_status"]=={"qualified_postal_code":385707}
            and v["source_selector_contract"]["publisher_code_domain_sha256"]==q.DOMAIN_SHA
            and v["source_selector_contract"]["code_family_counts"]==q.DOMAIN_COUNTS
            and v["source_selector_contract"]["publisher_code_domain_size"]==639
            and v["tag_selector_membership"]=={"selector_member":241866,"single_letter_shape_only":143841}
            and v["public_promotion"] is False and v["reuse_review"]=="pending"
            and v["azure_writes"]==v["names_addresses_narratives_retained"]==v["retained_row_level_records"]
                ==v["confirmed_provider_links"]==v["confirmed_property_links"]==0,"independent exact ICF proof")
    return v

def domain_proof(values):
    require(type(values) is list and len(values)==len(set(values))==639 and values==sorted(values)
            and all(isinstance(x,str) and re.fullmatch(r"(?:[A-Z][0-9]{4}|(?:KA|KL|KS)[0-9]{3})",x) for x in values),
            "exact selector code inventory")
    require(hashlib.sha256("\n".join(values).encode()).hexdigest()==q.DOMAIN_SHA
            and dict(Counter(re.match(r"[A-Z]+",x).group() for x in values))==q.DOMAIN_COUNTS,"exact historical selector digest and domain")
    return set(values)

def row_digest(rows):
    h=hashlib.sha256()
    for r in rows:h.update(q.encoded(list(r))+b"\n")
    return h.hexdigest()

def reduced_rows(rows):return [(r[0],r[1],r[2],r[3],r[11]) for r in rows]

def validate(rows,expected,domain):
    require(len(rows)==expected["source_observations"] and row_digest(rows)==expected["projected_rows_sha256"]
            and row_digest(reduced_rows(rows))==expected["reduced_rows_sha256"],"exact factual and reduced digest")
    c={k:Counter() for k in ("row_kinds","enriched_row_kinds","reported_state_counts","state_status",
        "recognized_survey_types","survey_type_status","recognized_tag_types","tag_type_status",
        "unqualified_literal_counts","tag_code_families","tag_selector_membership")}
    providers=set();contexts=set();events=set();tagged=set()
    for o,r in enumerate(rows,2):
        require(len(r)==len(q.FIELDS),"field scope")
        ordinal,ident,event,day,st,ss,typ,ts,tag,tt,tts,legacy,kind=r
        require(type(ordinal) is int and ordinal==o and q.q.provider_key(ident)==ident and isinstance(event,str)
                and len(event)<=32 and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*",event)
                and date.fromisoformat(day).isoformat()==day,"source key/ordinal/date")
        require(ss in {"qualified_postal_code","missing","unqualified_literal"} and ((st in q.STATES) if ss=="qualified_postal_code" else st is None),"state domain")
        for name,v,status,allowed in (("survey_type",typ,ts,q.SURVEY_TYPES),("tag_type",tt,tts,q.TAG_TYPES)):
            require(status in {"recognized_literal","missing","unqualified_literal"}
                    and ((v is not None and q.category(v,allowed)==(v,status)) if status=="recognized_literal" else v is None),"source value state")
            if status=="unqualified_literal":c["unqualified_literal_counts"][name]+=1
        if ss=="unqualified_literal":c["unqualified_literal_counts"]["reported_state"]+=1
        if tag is not None:
            require(isinstance(tag,str) and (re.fullmatch(r"[A-Z][0-9]{4}",tag)
                    or re.fullmatch(r"(?:KA|KL|KS)[0-9]{3}",tag) and tag in domain),"exact tag domain")
            c["tag_code_families"][re.match(r"[A-Z]+",tag).group()]+=1
            c["tag_selector_membership"]["selector_member" if tag in domain else "single_letter_shape_only"]+=1
        else:c["tag_selector_membership"]["no_tag"]+=1
        k="memo" if tt is not None and tt.strip().casefold()=="memo" or tag and re.fullmatch(r"[A-Z]0000",tag) else "nonmemo_tag" if tag else "no_tag_reported"
        require(legacy==k and kind==q.finding_kind(tag,tt,tts,legacy),"separate legacy/enriched kind")
        c["row_kinds"][legacy]+=1;c["enriched_row_kinds"][kind]+=1;c["state_status"][ss]+=1
        c["survey_type_status"][ts]+=1;c["tag_type_status"][tts]+=1
        if st is not None:c["reported_state_counts"][st]+=1;contexts.add((ident,st))
        if typ is not None:c["recognized_survey_types"][typ]+=1
        if tt is not None:c["recognized_tag_types"][tt]+=1
        key=(ident,event,day);providers.add(ident);events.add(key)
        if legacy=="nonmemo_tag":tagged.add(key)
    actual={"source_observations":len(rows),"distinct_provider_keys":len(providers),"distinct_reported_ccn_state_contexts":len(contexts),
            "source_scoped_event_keys":len(events),"event_keys_with_nonmemo_tags":len(tagged),"event_keys_without_nonmemo_tags":len(events-tagged),
            "survey_date_min":min(r[3] for r in rows),"survey_date_max":max(r[3] for r in rows),
            **{k:dict(sorted(v.items())) for k,v in c.items()}}
    require(all(actual[k]==expected[k] for k in actual),"independent population and field-state parity")
    return actual

def compare_prior(rows,prior):
    new=reduced_rows(rows);before={r[0]:r[1:] for r in prior};after={r[0]:r[1:] for r in new}
    require(len(before)==len(prior) and len(after)==len(new),"unique source ordinal within edition")
    c,d=Counter(r[1:] for r in prior),Counter(r[1:] for r in new);overlap=sum((c&d).values())
    return {"prior_observations":len(prior),"new_observations":len(new),"exact_reduced_tuple_multiset_overlap":overlap,
            "prior_only_tuple_occurrences":len(prior)-overlap,"new_only_tuple_occurrences":len(new)-overlap,
            "same_ordinal_reduced_tuple_matches":sum(before[k]==after[k] for k in before.keys()&after.keys()),
            "prior_reduced_rows_sha256":row_digest(sorted(prior)),"new_reduced_rows_sha256":row_digest(new),
            "same_reduced_ordinal_population":before==after,"same_raw_workbook":False}

def old_rows(root):
    p=json.loads(PRIOR_PIN.read_bytes())
    require(p["release"]==PRIOR_RELEASE and p["prior_eight_zip_hashes_unchanged"] is True,"exact prior delivery")
    ds=delivery.RegulatoryAzure(os.environ)
    try:
        out=root/"prior-delivery"
        require(delivery.restore(ds,PRIOR_RELEASE,out)==p["independent_restore"],"prior independent restore")
    finally:ds.close()
    pack=out/"web/cms-qcor-extension";m=delivery.decode((pack/"manifest.json").read_bytes())
    require(m["sources"]["FS-031"]["source_sha256"]==q.OLD_SHA and m["sources"]["FS-031"]["expected"]["rows"]==385312,"prior ICF edition")
    rows=[]
    for bucket,pin in m["shards"].items():
        if not bucket.startswith("FS-031-"):continue
        raw=(pack/"shards"/(bucket+".json")).read_bytes()
        require(len(raw)==pin["bytes"] and hashlib.sha256(raw).hexdigest()==pin["sha256"],"prior ICF shard")
        for ident,v in delivery.decode(raw)["records"].items():
            require(q.q.provider_key(ident)==ident,"prior ICF identifier")
            for ordinal,event,day,kind in v["rows"]:rows.append((ordinal,ident,event,day,kind))
    require(len(rows)==len({r[0] for r in rows})==385312 and len({r[1] for r in rows})==6239
            and len({r[1:4] for r in rows})==113034,"prior exact source population")
    return sorted(rows)

def summary(rows,expected,prior,domain):
    s=validate(rows,expected,domain)
    s.update(stored_rows=len(rows),projected_fields=list(q.FIELDS),projected_rows_sha256=row_digest(rows),
             reduced_rows_sha256=row_digest(reduced_rows(rows)),tag_selector_sha256=hashlib.sha256("\n".join(sorted(domain)).encode()).hexdigest(),
             tag_selector_size=len(domain),historical_reduced_comparison=compare_prior(rows,prior),
             confirmed_provider_links=0,confirmed_property_links=0,names_addresses_narratives_retained=0,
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
        require({x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}=={"observations"}
                and tuple(x[1] for x in db.execute("PRAGMA table_info(observations)"))==q.FIELDS,"exact SQLite schema")
        return db.execute("SELECT * FROM observations ORDER BY source_ordinal").fetchall()

def independent(store,national,root,expected,prior):
    rec=storage.existing(store,KEY,DIGEST)
    require(rec is not None and rec["base_receipt_sha256"]==national["receipt_sha256"],"archive lineage")
    pins={x["path"]:x for x in rec["files"]};prefix=rec["payload_prefix"];db=root/"restored.sqlite3";ap=root/"restored-audit.json"
    ext.fetch_verified(store,prefix+"/projection.sqlite3",pins["projection.sqlite3"],db)
    ext.fetch_verified(store,prefix+"/audit.json",pins["audit.json"],ap)
    audit=json.loads(ap.read_bytes());domain=domain_proof(audit["public_selector_codes"]);pub=rec["publisher"]
    s=summary(read(db),expected,prior,domain)
    require(s==audit["summary"]==rec["summary"] and audit["publisher"]==pub
            and audit["projection_sha256"]==sha(db) and audit["projection_bytes"]==db.stat().st_size
            and pub["sha256"]==DIGEST and pub["projected_rows_sha256"]==PROJECTED
            and pub["prior_delivery_release"]==PRIOR_RELEASE and pub["prior_workbook_sha256"]==q.OLD_SHA
            and pub["qualification_run"]==47322046189 and pub["source_workbook_retained"] is False
            and rec["reuse_review"]=="pending" and rec["public_promotion"] is False,"independent exact archive and selector")
    ext.unchanged(store,national);return rec

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--receipt",type=Path,required=True)
    p.add_argument("--restore-only",action="store_true");args=p.parse_args();stage="preflight"
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh isolated receipt")
        expected=proof();q.validate_prior();a.run_key(os.environ);os.umask(0o077);store=storage.SourceAzure(os.environ)
        try:
            national=storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="icf-structured-") as td:
                root=Path(td);downloads=0;stage="prior_delivery";prior=old_rows(root)
                if not args.restore_only and storage.existing(store,KEY,DIGEST) is None:
                    require(not list(store.list(storage.prefix_for(KEY,DIGEST)+"/files")),"incomplete archive; no fetch")
                    stage="publisher_exact_edition";path=root/"source.xlsx";meta,domain,contract=q.acquire(path);downloads=1
                    require(all(meta[k]==expected["source"][k] for k in ("url","report_url","bytes","sha256")),"publisher edition drift")
                    require(domain_proof(sorted(domain))==domain and contract["publisher_code_domain_sha256"]==q.DOMAIN_SHA,"exact selector")
                    stage="exact_projection";rows=[];result=q.qualify(path,domain,rows.append)
                    require(all(result[k]==expected[k] for k in result),"source qualification parity")
                    s=summary(rows,expected,prior,domain);db=root/"projection.sqlite3";write(db,rows);require(read(db)==rows,"local row parity")
                    meta.update(kind="cms_qcor_icf_structured_fields",projected_rows_sha256=PROJECTED,reduced_rows_sha256=REDUCED,
                                prior_workbook_sha256=q.OLD_SHA,prior_delivery_release=PRIOR_RELEASE,
                                qualification_run=47322046189,qualification_job=145003715930,
                                source_workbook_retained=False,source_use_scope="Minimal private factual projection; public reuse pending")
                    # Only the exact public code selector values, not option descriptions or report HTML.
                    audit={"publisher":meta,"summary":s,"public_selector_codes":sorted(domain),"projection_sha256":sha(db),
                           "projection_bytes":db.stat().st_size,"reuse_review":"pending"}
                    stage="immutable_archive";storage.publish(store,KEY,meta,db,audit,root,national)
                stage="independent_restore";rec=independent(store,national,root,expected,prior)
            out={"status":"PASS","source_sha256":DIGEST,"receipt":rec,"publisher_downloads":downloads,
                 "independent_sqlite_reconciliation":True,"public_promotion":False}
            with args.receipt.open("xb") as f:f.write(a.encode(out))
            print("FACILITYSIGNAL_ICF_STRUCTURED_ARCHIVE",json.dumps(out,sort_keys=True),flush=True)
        finally:store.close()
    except Exception as e:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(e.__traceback__)[-6:]]
        p.exit(1,"ICF private archive stopped; "+json.dumps({"stage":stage,"type":type(e).__name__,"locations":locations})+"; no source values emitted.\n")
if __name__=="__main__":main()
