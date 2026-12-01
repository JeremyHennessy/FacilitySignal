"""Project ten retained CMS QCOR provider report families, source-native only.

The extension schema retains source ID, row ordinal, CCN, event ID, date
and memo/tag class, NOT state, tag text, names or survey narratives.
Never infer geography or a full deficiency record from this reduced grain.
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

from scripts import nursing_regulatory_history as history
from scripts import qualify_nursing_cycle1_fire_summary as directory_pin
from scripts.qualify_qcor_expansion import provider_key

ROOT=Path(__file__).resolve().parents[1]
FAMILIES={"FS-023":"cah","FS-024":"transplant","FS-025":"asc","FS-026":"rhc","FS-027":"fqhc",
          "FS-028":"xray","FS-029":"prtf","FS-030":"corf","FS-031":"icf","FS-032":"hha"}
LABELS={"cah":"Critical access hospitals","transplant":"Transplant programs","asc":"Ambulatory surgery centers",
        "rhc":"Rural health clinics","fqhc":"Federally qualified health centers","xray":"X-ray suppliers",
        "prtf":"Psychiatric residential treatment facilities","corf":"Comprehensive outpatient rehabilitation facilities",
        "icf":"Intermediate care facilities for individuals with intellectual disabilities","hha":"Home health agencies"}
TARGETS={"FS-023":"hospital","FS-032":"home-health"}
DIR_PINS={"hospital":("2026-11-12",5435,"222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"),
          "home-health":("2026-10-21",12409,"3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d")}
FIELDS=["source_ordinal","survey_event_id","survey_date","row_kind"]
SCOPE=("Reduced historical CMS QCOR report observations. The archived projection does not retain source state, "
       "individual deficiency tag, description, type, correction, or narrative. No current compliance or physical "
       "property inference. Only CAH and HHA allow same-source-family CCN-only directory candidates, not confirmed identity.")
MAX_SHARD=16*1024*1024
MAX_TOTAL=100*1024*1024

def require(ok,message):
    if not ok:raise ValueError(message)

def encode(x):
    return (json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")
def digest(raw):return sha256(raw).hexdigest()
def decode(raw):return json.loads(raw,object_pairs_hook=directory_pin.exact_json_keys)

def source_pins(root=ROOT):
    lock=decode((root/"research/expanded_source_lock_20261126.json").read_bytes())
    receipt=decode((root/"research/azure_extension_recovery_pin_20261126.json").read_bytes())
    coverage=decode((root/"research/coverage_status.json").read_bytes())
    prior={**coverage["qcor_provider_qualified_baselines"],**coverage["qcor_expansion_qualified_baselines"]}
    specs={v["source_id"]:v for v in lock["expanded_sources"] if v["source_id"] in FAMILIES}
    require(set(specs)==set(FAMILIES),"source lock membership")
    out={}
    for sid,family in FAMILIES.items():
        p=specs[sid];q=receipt["source_log_results"][sid];a=prior[family]["audit"]
        require(p["key"]=="qcor-"+family and p["sha256"]==q["source_sha256"]==a["source"]["sha256"] and
                p["qualified_rows"]==q["rows"]==a["stored_rows"] and
                q["distinct_source_provider_keys"]==a["distinct_provider_keys"] and
                q["source_event_keys"]==a["distinct_survey_event_keys"] and
                sum(a["row_kinds"].values())==q["rows"],"prior exact source evidence")
        out[sid]={"family":family,"name":LABELS[family],"source_sha256":p["sha256"],
                  "original_qualification_run":q["original_qualification_run"],
                  "source_capture":a["source"]["retrieved_at"],"publisher_release":None,
                  "fields":FIELDS,"directory_candidate_family":TARGETS.get(sid),
                  "expected":{"rows":q["rows"],"ccns":q["distinct_source_provider_keys"],
                              "events":q["source_event_keys"],"kinds":a["row_kinds"]}}
    require(sum(p["expected"]["rows"] for p in out.values())==628073,"ten-source population")
    return out

def directory_pins(pins=DIR_PINS):
    return {s:{"release":v[0],"records":v[1],"sha256":v[2]} for s,v in pins.items()}

def load_directory(root=ROOT,pins=DIR_PINS):
    out=defaultdict(list)
    for s,(release,count,hash_) in pins.items():
        raw=(root/"web/public-directory"/(s+".json")).read_bytes()
        require(digest(raw)==hash_,"directory checksum")
        j=decode(raw)
        require(j["source"]==s and j["release"]==release and j["row_count"]==count==len(j["records"]),"directory release")
        seen=set()
        for x in j["records"]:
            ccn,state=x["ccn"],x["state"]
            require(re.fullmatch(r"[A-Z0-9]{6}",ccn) and re.fullmatch(r"[A-Z]{2}",state) and
                    (ccn,state) not in seen,"directory key")
            seen.add((ccn,state));out[(s,ccn)].append(state)
    return {k:sorted(v) for k,v in out.items()}

def check_ccn(sid,ccn):
    require(sid in FAMILIES and isinstance(ccn,str),"source provider key")
    if sid in ("FS-025","FS-028"):
        letter="C" if sid=="FS-025" else "X"
        require(re.fullmatch(r"[0-9]{2}"+letter+r"[0-9]{7}",ccn) is not None,"source provider key")
    else:
        require(provider_key(ccn)==ccn,"source provider key normalization")
    return ccn

def bucket(sid,ccn):
    check_ccn(sid,ccn)
    return sid+"-"+str(sum(map(ord,ccn))%32).zfill(2)

def candidates(sid,ccn,directory):
    family=TARGETS.get(sid)
    return [[family,state] for state in directory.get((family,ccn),[])] if family else []

def validate_row(row):
    require(type(row) is list and len(row)==4,"source row shape")
    ordinal,event,day,kind=row
    require(type(ordinal) is int and 2<=ordinal<=1500001,"source ordinal")
    require(isinstance(event,str) and len(event)<=32 and re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)*",event) is not None,"event key")
    require(isinstance(day,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",day) and date.fromisoformat(day).isoformat()==day,"survey date")
    require(kind in ("memo","nonmemo_tag","no_tag_reported"),"source kind")

class Audit:
    def __init__(self):
        self.ord=set();self.ids=set();self.events=set();self.kinds=Counter();self.associations=Counter()
    def add(self,ccn,row,links,sid):
        validate_row(row)
        require(row[0] not in self.ord,"duplicate source ordinal")
        self.ord.add(row[0]);self.ids.add(ccn);self.events.add((ccn,row[1],row[2]));self.kinds[row[3]]+=1
        label=("no_applicable_directory_family" if sid not in TARGETS else "no_ccn_candidate" if not links else
               "one_ccn_only_candidate" if len(links)==1 else "multiple_ccn_only_candidates")
        self.associations[label]+=1
    def result(self,expected):
        summary={"rows":len(self.ord),"ccns":len(self.ids),"events":len(self.events),"kinds":dict(self.kinds)}
        require(summary==expected,"source population reconciliation")
        return {**summary,"directory_association_rows":dict(self.associations)}

def project(base,extension,pins,directory,check_pins=True):
    if check_pins:
        actual=defaultdict(list)
        for s,ccn,state in base.execute("SELECT dataset,ccn,state FROM facilities WHERE dataset IN ('hospital','home-health')"):
            actual[(s,ccn)].append(state)
        require({k:sorted(v) for k,v in actual.items()}==directory,"national/public directory parity")
        for sid,p in pins.items():
            meta=extension.execute("SELECT table_name,source_sha256,rows,qualification_run FROM extension_sources WHERE source_id=?",(sid,)).fetchone()
            require(meta==("qcor_provider_rows",p["source_sha256"],p["expected"]["rows"],p["original_qualification_run"]),"extension release pin")
        require(set(x[0] for x in extension.execute("SELECT DISTINCT source_id FROM qcor_provider_rows"))==set(pins),"extension QCOR source membership")
    packs=defaultdict(dict);summaries={}
    for sid,p in sorted(pins.items()):
        audit=Audit()
        for ccn,ordinal,event,day,kind in extension.execute(
            "SELECT ccn,ordinal,event,day,kind FROM qcor_provider_rows WHERE source_id=? ORDER BY ccn,day DESC,event,ordinal",(sid,)):
            check_ccn(sid,ccn)
            links=candidates(sid,ccn,directory);row=[ordinal,event,day,kind]
            audit.add(ccn,row,links,sid)
            packs[bucket(sid,ccn)].setdefault(ccn,{"directory_candidates":links,"rows":[]})["rows"].append(row)
        summaries[sid]=audit.result(p["expected"])
    return dict(packs),summaries

def write_candidate(out,packs,summaries,pins,dirpins=DIR_PINS):
    require(not out.exists() and not out.is_symlink(),"new candidate root")
    out.mkdir(mode=0o700);(out/"shards").mkdir(mode=0o700)
    m={"format_version":1,"scope":SCOPE,"directories":directory_pins(dirpins),"sources":pins,"summaries":summaries,"shards":{}}
    for name,records in sorted(packs.items()):
        sid=name[:6]
        raw=encode({"format_version":1,"source_id":sid,"source_sha256":pins[sid]["source_sha256"],"bucket":name,"records":records})
        require(0<len(raw)<=MAX_SHARD,"shard byte cap")
        (out/"shards"/(name+".json")).write_bytes(raw)
        m["shards"][name]={"bytes":len(raw),"sha256":digest(raw),"provider_keys":len(records),"rows":sum(len(v["rows"]) for v in records.values())}
    (out/"manifest.json").write_bytes(encode(m))

def verify_candidate(out,pins,directory,dirpins=DIR_PINS):
    require(out.is_dir() and not out.is_symlink() and {x.name for x in out.iterdir()}=={"manifest.json","shards"},"candidate root")
    mp=out/"manifest.json";sd=out/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"candidate paths")
    raw=mp.read_bytes();m=decode(raw)
    require(set(m)=={"format_version","scope","directories","sources","summaries","shards"} and
            m["format_version"]==1 and m["scope"]==SCOPE and m["sources"]==pins and
            m["directories"]==directory_pins(dirpins),"manifest contract")
    require({p.name for p in sd.iterdir()}=={k+".json" for k in m["shards"]},"shard file membership")
    audits={s:Audit() for s in pins};seen=set();size=0
    for name,pin in m["shards"].items():
        require(re.fullmatch(r"FS-\d{3}-(?:[0-2][0-9]|3[01])",name) is not None,"bucket name")
        sid=name[:6];require(sid in pins,"source bucket")
        path=sd/(name+".json")
        require(set(pin)=={"bytes","sha256","provider_keys","rows"} and path.is_file() and not path.is_symlink() and
                type(pin["bytes"]) is int and 0<pin["bytes"]<=MAX_SHARD and path.stat().st_size==pin["bytes"],"shard contract")
        body=path.read_bytes();size+=len(body);require(digest(body)==pin["sha256"],"shard digest")
        j=decode(body)
        require(set(j)=={"format_version","source_id","source_sha256","bucket","records"} and
                j["format_version"]==1 and j["source_id"]==sid and j["source_sha256"]==pins[sid]["source_sha256"] and
                j["bucket"]==name and len(j["records"])==pin["provider_keys"],"shard payload")
        n=0
        for ccn,v in j["records"].items():
            require(bucket(sid,ccn)==name and (sid,ccn) not in seen,"source provider membership");seen.add((sid,ccn))
            require(set(v)=={"directory_candidates","rows"} and v["directory_candidates"]==candidates(sid,ccn,directory) and
                    isinstance(v["rows"],list) and v["rows"],"candidate association")
            for row in v["rows"]:
                audits[sid].add(ccn,row,v["directory_candidates"],sid);n+=1
        require(n==pin["rows"],"shard row reconciliation")
    results={s:a.result(pins[s]["expected"]) for s,a in audits.items()}
    require(results==m["summaries"] and size<=MAX_TOTAL,"manifest reconciliation")
    return {"status":"PASS","manifest_sha256":digest(raw),"shards":len(m["shards"]),"bytes":size,
            "source_rows":sum(x["rows"] for x in results.values()),"sources":results,
            "publisher_downloads":0,"azure_writes":0,"narrative_fields":0,"source_state_fields":0,
            "public_app_deployed":False,"canonical_properties_confirmed":0}

def restore_build(out,receipt):
    require(not out.exists() and not receipt.exists() and not out.is_symlink() and not receipt.is_symlink() and
            not out.resolve().is_relative_to(ROOT) and not receipt.resolve().is_relative_to(ROOT),"output safety")
    pins=source_pins();directory=load_directory()
    archive,ext,recovery,inventory=history.archive,history.ext,history.recovery,history.inventory
    archive.run_key(os.environ);os.umask(0o077);store=inventory.ReadOnlyAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="qcor-extension-candidate-") as tmp:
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
                packs,summaries=project(base,extension,pins,directory)
            write_candidate(out,packs,summaries,pins);del packs
            result=verify_candidate(out,pins,directory)
            history.pinned_paths(base_path,extension_path);ext.unchanged(store,national)
            require(ext.read_small(store,ext.EXT_POINTER,psha)[2]==phead and ext.read_small(store,pointer["receipt"],rsha)[2]==rhead,"archive pointer drift")
            result.update({"national_database_sha256":history.BASE_SHA,"extension_database_sha256":history.EXT_SHA,
                           "national_receipt_sha256":national["receipt_sha256"],"extension_receipt_sha256":rsha})
    finally:store.close()
    with receipt.open("xb") as f:f.write(encode(result))
    print("CMS_QCOR_EXTENSION_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build-candidate",type=Path);mode.add_argument("--verify-candidate",type=Path)
    parser.add_argument("--receipt",type=Path);args=parser.parse_args()
    try:
        if args.build_candidate:
            require(args.receipt is not None,"receipt required");restore_build(args.build_candidate,args.receipt)
        else:
            require(args.receipt is None,"no verification receipt")
            print("CMS_QCOR_EXTENSION_CANDIDATE_RECHECK",json.dumps(verify_candidate(args.verify_candidate,source_pins(),load_directory()),sort_keys=True),flush=True)
    except Exception:
        parser.exit(1,"QCOR extension qualification failed; no source values or private details emitted.\n")

if __name__=="__main__":main()
