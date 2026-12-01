"""Build a bounded, public-source CMS nursing regulatory candidate from verified archives.

Only published structured PDC fields are selected. No raw databases, names,
addresses, contacts, survey narratives, or private/archive credentials leave
the read-only qualification job. A separate candidate promotion is required.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

from citation_evidence import correction_state, date_state, domain
from scripts import nursing_regulatory_history as history
from scripts import qualify_nursing_cycle1_fire_summary as directory_pin

ROOT = Path(__file__).resolve().parents[1]
RELEASE = history.RELEASE
CUTOFF = date.fromisoformat(RELEASE)
EXPECTED = dict(history.EXPECTED)
DIRECTORY = ROOT / "web/public-directory/nursing.json"
LIMIT = ("CMS historical source observations at the pinned edition, not unique inspections, "
         "current compliance, outstanding liabilities, verified remediation, property risk, or equipment.")
SOURCES = {
    "health_citations": ("r5ix-sfxw", "15185c61678f9bcc663076de666d5054a0ca34249c97206cf9e0e3f4ae922473",
        "exact_ccn_state", ("survey_date","survey_type","tag","category","tag_description","scope_severity",
                            "reported_correction_wording","correction_evidence","reported_correction_date","correction_date_evidence")),
    "fire_citations": ("ifjz-ge4w", "54a18c6409013e2bdcac2da315ddc4557430a993fd324abecd34d7d071c70cb7",
        "exact_ccn_state", ("survey_date","survey_type","tag","category","tag_description","scope_severity",
                            "reported_correction_wording","correction_evidence","reported_correction_date","correction_date_evidence")),
    "survey_dates": ("svdt-c123", "f4997d4adbbc155e3e6472a3d12fc1f278766f9f815c300d48f35ea35a813d20",
        "ccn_only_directory_candidate", ("source_ordinal","survey_date","survey_type","cycle","processing_date")),
    "survey_summary": ("tbry-pc2d", "2aefb25a631161fc060af82bd3fa10923356e08b93d8521f4061051e8271f687",
        "prior_same_state_check_raw_state_not_retained", ("source_ordinal","cycle","health_survey_date",
        "fire_survey_date","reported_health_count","reported_fire_count","processing_date")),
    "penalties": ("g6vv-u9sr", "5b2be235e7cfbba04d3a6fb6441b2634aa43d309f4cb61cd247410211207cd01",
        "exact_ccn_state", ("source_ordinal","penalty_date","penalty_type","fine_id","reported_fine_usd",
        "reported_payment_denial_start","reported_denial_days","processing_date")),
}
CITATION_BOUNDS = {"health_citations": (1,10,239,11,6), "fire_citations": (1,9,143,11,7)}
CORRECTIONS = {"source_reports_date_of_correction","source_reports_plan",
               "source_reports_past_noncompliance","blank","unmapped"}
DATE_STATES = {"blank","non_iso_uninterpreted","invalid_iso","after_release","on_or_before_release"}
SHARD_MAX = 16 * 1024 * 1024
TOTAL_MAX = 256 * 1024 * 1024

def require(ok, message):
    if not ok:
        raise ValueError(message)

def encode(value):
    return (json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")

def digest(raw):
    return sha256(raw).hexdigest()

def source_meta(expected):
    return {name: {"dataset": spec[0], "source_sha256": spec[1], "release": RELEASE,
                   "linkage": spec[2], "fields": list(spec[3]), "source_rows": expected[name]}
            for name,spec in SOURCES.items()}

def iso(value, optional=False):
    if optional and value in (None,""):
        return None
    require(isinstance(value,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",value) is not None,
            "calendar date shape")
    require(date.fromisoformat(value).isoformat()==value,"calendar date domain")
    return value

def count(value, optional=True):
    if optional and value is None:
        return None
    require(type(value) is int and 0<=value<=10**12,"nonnegative integer domain")
    return value

def catalog_text(value, bound=1024):
    # Only columns explicitly documented as structured, publisher-generic tag
    # wording are allowed here. A separate cardinality gate checks each edition.
    require(isinstance(value,str) and 0<len(value)<=bound and
            all(ord(c)>=32 and ord(c)!=127 for c in value),"structured catalog text domain")
    return value

def citation_row(source, survey, survey_type, tag, category, description, severity, correction, corrected):
    dataset = history.CITATIONS[source]
    require(domain(dataset,tag)!="unmapped","tag namespace")
    require(isinstance(severity,str) and re.fullmatch(r"[B-L]",severity) is not None,"severity code domain")
    correction_evidence = correction_state(correction)
    state = date_state(corrected,CUTOFF)
    correction_day = corrected.strip() if state in ("after_release","on_or_before_release") else None
    return [iso(survey),catalog_text(survey_type,64),tag,catalog_text(category,128),
            catalog_text(description),severity,catalog_text(correction,160) if correction else None,
            correction_evidence,correction_day,state]

def validate_row(source,row):
    require(type(row) is list and len(row)==len(SOURCES[source][3]),"row width")
    if source in history.CITATIONS:
        survey,kind,tag,category,description,severity,wording,correction,corrected,state=row
        iso(survey);catalog_text(kind,64);catalog_text(category,128);catalog_text(description)
        require(isinstance(tag,str) and domain(history.CITATIONS[source],tag)!="unmapped","tag namespace")
        require(isinstance(severity,str) and re.fullmatch(r"[B-L]",severity) is not None,"severity code domain")
        if wording is not None:catalog_text(wording,160)
        require(correction in CORRECTIONS and correction_state(wording or "")==correction and
                state in DATE_STATES,"correction evidence domain")
        if state in ("after_release","on_or_before_release"):
            require(iso(corrected) and date_state(corrected,CUTOFF)==state,"correction day evidence")
        else:
            require(corrected is None,"unqualified correction literal excluded")
    elif source=="survey_dates":
        ordinal,day,kind,cycle,processing=row
        require(count(ordinal,False)>0 and kind in history.TYPES and type(cycle) is int and cycle in (1,2,3),"inspection domain")
        iso(day,True);iso(processing)
    elif source=="survey_summary":
        ordinal,cycle,health,fire,h,f,processing=row
        require(count(ordinal,False)>0 and type(cycle) is int and cycle in (1,2,3),"summary domain")
        iso(health,True);iso(fire,True);count(h);count(f);iso(processing)
    elif source=="penalties":
        ordinal,day,kind,fine_id,amount,start,days,processing=row
        require(count(ordinal,False)>0 and kind in ("Fine","Payment Denial"),"penalty domain")
        iso(day,True);iso(start,True);iso(processing);count(amount);count(days)
        require(fine_id is None or isinstance(fine_id,str) and re.fullmatch(r"[0-9]{1,20}",fine_id) is not None,"fine identifier domain")
        if kind=="Fine":
            require(fine_id is not None and amount is not None,"fine source fields")
        else:
            require(fine_id is None and amount is None,"payment denial has no fine")
    else:
        raise ValueError("unexpected source")

def bucket(ccn,state):
    require(isinstance(ccn,str) and re.fullmatch(r"[A-Z0-9]{6}",ccn) is not None and
            isinstance(state,str) and re.fullmatch(r"[A-Z]{2}",state) is not None,"provider key domain")
    return state+"-"+str(sum(map(ord,ccn))%8)

def blank_sources():
    return {source: [] for source in SOURCES}

def project(base,extension,providers,expected=EXPECTED,check_pins=True):
    """Produce exact source records; never merge same-day observations."""
    require(dict(base.execute("SELECT ccn,state FROM facilities WHERE dataset='nursing'"))==providers,
            "archive/public directory exact membership")
    require(set(expected)==set(SOURCES),"source count scope")
    if check_pins:
        lock=json.loads((ROOT/"research/snapshot_release_20261125.json").read_text())
        pins={s["key"]:s for s in lock["sources"] if s["key"] in ("nursing",*history.CITATIONS.values())}
        require(len(pins)==3,"source release pin set")
        for dataset,p in pins.items():
            actual=base.execute("SELECT r.sha256,r.published_on,r.stored_rows FROM current_release c JOIN releases r ON r.id=c.release_id WHERE c.dataset=? AND r.dataset=c.dataset",(dataset,)).fetchone()
            require(actual==(p["sha256"],p["release"],p["stored_rows"]),"national source edition drift")
        for source,sid in history.EXT_IDS.items():
            actual=extension.execute("SELECT rows,source_sha256 FROM extension_sources WHERE source_id=?",(sid,)).fetchone()
            require(actual==(expected[source],SOURCES[source][1]),"extension source edition drift")
    packs=defaultdict(dict)
    for ccn,state in providers.items():
        packs[bucket(ccn,state)][ccn]=blank_sources()
    totals=Counter()
    vocab={source:[set() for _ in range(5)] for source in history.CITATIONS}
    def append(source,ccn,state,row):
        require(ccn in providers and providers[ccn]==state,"source membership differs")
        validate_row(source,row)
        packs[bucket(ccn,state)][ccn][source].append(row)
        totals[source]+=1
        if source in vocab:
            for seen,value in zip(vocab[source],(row[1],row[3],row[4],row[5],row[6])):
                seen.add(value)
    for source,dataset in history.CITATIONS.items():
        sql=("SELECT ccn,state,survey_date,survey_type,tag,category,description,severity,"
             "correction_status,correction_date,release_id FROM findings WHERE dataset=? "
             "ORDER BY ccn,survey_date DESC,row_hash")
        release=base.execute("SELECT release_id FROM current_release WHERE dataset=?",(dataset,)).fetchone()
        require(release is not None,"citation release missing")
        for ccn,state,*values,rid in base.execute(sql,(dataset,)):
            require(rid==release[0],"mixed citation editions")
            append(source,ccn,state,citation_row(source,*values))
    for ordinal,ccn,cycle,processing,kind,d1,d2,h,f,link in extension.execute(
            "SELECT ordinal,ccn,cycle,processing,kind,date1,date2,health_count,fire_count,link_state "
            "FROM inspection_dates ORDER BY ccn,date1 DESC,ordinal"):
        require(link=="ccn_present" and ccn in providers,"inspection candidate membership")
        require(d2 is None and h is None and f is None,"unexpected inspection summary fields")
        append("survey_dates",ccn,providers[ccn],[ordinal,iso(d1,True),kind,cycle,iso(processing)])
    for ordinal,ccn,cycle,processing,kind,d1,d2,h,f,link in extension.execute(
            "SELECT ordinal,ccn,cycle,processing,kind,date1,date2,health_count,fire_count,link_state "
            "FROM survey_summary ORDER BY ccn,cycle,ordinal"):
        require(link=="same_state" and kind=="source_summary" and ccn in providers,"summary candidate membership")
        append("survey_summary",ccn,providers[ccn],[ordinal,cycle,iso(d1,True),iso(d2,True),h,f,iso(processing)])
    for ordinal,ccn,state,day,kind,fine_id,amount,start,days,processing,link in extension.execute(
            "SELECT row_number,ccn,state,penalty_date,kind,fine_id,fine_amount,denial_start,denial_days,processing_date,link_state "
            "FROM penalty ORDER BY ccn,penalty_date DESC,row_number"):
        require(link=="same_state","penalty linkage differs")
        append("penalties",ccn,state,[ordinal,iso(day,True),kind,fine_id or None,amount,iso(start,True),days,iso(processing)])
    require({s:totals[s] for s in SOURCES}==expected,"complete source population reconciliation")
    for source,sets in vocab.items():
        require(all(len(values)<=bound for values,bound in zip(sets,CITATION_BOUNDS[source])),
                "publisher structured vocabulary exceeds audited cardinality")
    return dict(packs)

def write_candidate(output,packs,providers,expected=EXPECTED,directory_sha=directory_pin.DIRECTORY_SHA):
    require(not output.exists() and not output.is_symlink(),"candidate destination already exists")
    output.mkdir(mode=0o700)
    (output/"shards").mkdir(mode=0o700)
    manifest={"format_version":1,"release":RELEASE,"directory_sha256":directory_sha,
              "provider_records":len(providers),"scope":LIMIT,"sources":source_meta(expected),"shards":{}}
    for name,records in sorted(packs.items()):
        item={"format_version":1,"release":RELEASE,"bucket":name,"records":records}
        raw=encode(item)
        require(0<len(raw)<=SHARD_MAX,"shard byte cap")
        path=output/"shards"/(name+".json")
        path.write_bytes(raw)
        totals={source:sum(len(x[source]) for x in records.values()) for source in SOURCES}
        manifest["shards"][name]={"bytes":len(raw),"sha256":digest(raw),"providers":len(records),"rows":totals}
    raw=encode(manifest);(output/"manifest.json").write_bytes(raw)
    return digest(raw)

def verify_candidate(output,providers,expected=EXPECTED,directory_sha=directory_pin.DIRECTORY_SHA):
    require(output.is_dir() and not output.is_symlink(),"candidate root")
    require({x.name for x in output.iterdir()}=={"manifest.json","shards"},"unexpected candidate files")
    mpath=output/"manifest.json";shard_dir=output/"shards"
    require(mpath.is_file() and not mpath.is_symlink() and 0<mpath.stat().st_size<=1024*1024 and
            shard_dir.is_dir() and not shard_dir.is_symlink(),"candidate manifest path")
    raw=mpath.read_bytes();manifest=json.loads(raw,object_pairs_hook=directory_pin.exact_json_keys)
    require(set(manifest)=={"format_version","release","directory_sha256","provider_records","scope","sources","shards"} and
            manifest["format_version"]==1 and manifest["release"]==RELEASE and manifest["directory_sha256"]==directory_sha and
            manifest["provider_records"]==len(providers) and manifest["scope"]==LIMIT and
            manifest["sources"]==source_meta(expected),"manifest contract")
    names={bucket(ccn,state) for ccn,state in providers.items()}
    require(type(manifest["shards"]) is dict and set(manifest["shards"])==names and
            {x.name for x in shard_dir.iterdir()}=={n+".json" for n in names},"exact shard membership")
    totals=Counter();seen=set();size=0
    ordinals={s:set() for s in history.EXT_IDS}
    vocab={s:[set() for _ in range(5)] for s in history.CITATIONS}
    for name,pin in manifest["shards"].items():
        path=shard_dir/(name+".json")
        require(set(pin)=={"bytes","sha256","providers","rows"} and path.is_file() and not path.is_symlink() and
                type(pin["bytes"]) is int and 0<pin["bytes"]<=SHARD_MAX and path.stat().st_size==pin["bytes"],"shard path or size")
        body=path.read_bytes();size+=len(body);require(digest(body)==pin["sha256"],"shard digest")
        item=json.loads(body,object_pairs_hook=directory_pin.exact_json_keys)
        require(set(item)=={"format_version","release","bucket","records"} and item["format_version"]==1 and
                item["release"]==RELEASE and item["bucket"]==name and type(item["records"]) is dict and
                len(item["records"])==pin["providers"],"shard contract")
        subtotals=Counter()
        for ccn,sections in item["records"].items():
            require(ccn in providers and ccn not in seen and bucket(ccn,providers[ccn])==name,"provider shard membership")
            seen.add(ccn);require(type(sections) is dict and set(sections)==set(SOURCES),"unexpected provider fields")
            for source,rows in sections.items():
                require(type(rows) is list,"source list")
                for row in rows:
                    validate_row(source,row)
                    if source in ordinals:
                        require(row[0] not in ordinals[source],"duplicate source ordinal")
                        ordinals[source].add(row[0])
                    if source in vocab:
                        for values,value in zip(vocab[source],(row[1],row[3],row[4],row[5],row[6])):values.add(value)
                    subtotals[source]+=1
        require({s:subtotals[s] for s in SOURCES}==pin["rows"],"shard row reconciliation")
        totals.update(subtotals)
    require(seen==set(providers) and {s:totals[s] for s in SOURCES}==expected and size<=TOTAL_MAX,"candidate totals")
    for source,sets in vocab.items():
        require(all(len(values)<=bound for values,bound in zip(sets,CITATION_BOUNDS[source])),"structured vocabulary audit")
    return {"status":"PASS","manifest_sha256":digest(raw),"provider_records":len(seen),
            "source_rows":dict(expected),"total_source_rows":sum(expected.values()),"shards":len(names),
            "shard_bytes":size,"publisher_downloads":0,"azure_writes":0,"raw_archive_files":0,
            "narrative_fields":0,"current_compliance_inferences":0,"public_app_deployed":False}

def restore_and_build(output,receipt):
    archive,ext,recovery,inventory=history.archive,history.ext,history.recovery,history.inventory
    require(not output.exists() and not receipt.exists() and not receipt.is_symlink() and
            not output.resolve().is_relative_to(ROOT) and not receipt.resolve().is_relative_to(ROOT),
            "build outputs must be new and outside repository")
    providers=directory_pin.directory_ids(DIRECTORY.read_bytes(),directory_pin.EXACT)
    archive.run_key(os.environ);os.umask(0o077);store=inventory.ReadOnlyAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="cms-regulatory-candidate-") as tmp:
            root=Path(tmp);base_path,_=ext.restore_national(store,national,root/"national")
            pointer,psha,phead=ext.read_small(store,ext.EXT_POINTER)
            rec,rsha,rhead=ext.read_small(store,pointer["receipt"],pointer["receipt_sha256"])
            pin=recovery.load_pin();files=recovery.validate_receipt(rec,national,pin)
            require(pointer["release"]==pin["release"] and pointer["receipt"]==recovery.COMPLETE,"extension pointer scope")
            for f in files:ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,root/f["path"])
            require(history.sha(root/"expanded-source-lock.json")==history.sha(ROOT/"research/expanded_source_lock_20261126.json"),"extension lock mismatch")
            extension_path=root/"extension.sqlite3"
            recovery.verify_db(extension_path,json.loads((root/"extension-audit.json").read_text()),rec,pin,base_path)
            history.pinned_paths(base_path,extension_path)
            with closing(history.readonly(base_path)) as base,closing(history.readonly(extension_path)) as extension:
                packs=project(base,extension,providers)
            write_candidate(output,packs,providers)
            del packs
            result=verify_candidate(output,providers)
            history.pinned_paths(base_path,extension_path);ext.unchanged(store,national)
            require(ext.read_small(store,ext.EXT_POINTER,psha)[2]==phead and
                    ext.read_small(store,pointer["receipt"],rsha)[2]==rhead,"archive pointer drift")
            result.update({"national_database_sha256":history.BASE_SHA,"extension_database_sha256":history.EXT_SHA,
                           "national_receipt_sha256":national["receipt_sha256"],"extension_receipt_sha256":rsha})
    finally:
        store.close()
    with receipt.open("xb") as out:out.write(encode(result))
    print("CMS_NURSING_REGULATORY_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build-candidate",type=Path)
    mode.add_argument("--verify-candidate",type=Path)
    parser.add_argument("--receipt",type=Path)
    args=parser.parse_args()
    try:
        if args.build_candidate:
            require(args.receipt is not None,"aggregate receipt required")
            restore_and_build(args.build_candidate,args.receipt)
        else:
            require(args.receipt is None,"verification does not write receipts")
            providers=directory_pin.directory_ids(DIRECTORY.read_bytes(),directory_pin.EXACT)
            print("CMS_NURSING_REGULATORY_CANDIDATE_RECHECK",json.dumps(verify_candidate(args.verify_candidate,providers),sort_keys=True),flush=True)
    except Exception:
        parser.exit(1,"CMS nursing regulatory qualification failed; no candidate release. Private details suppressed.\n")

if __name__=="__main__":
    main()
