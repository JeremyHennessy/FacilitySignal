"""Qualify the retained public CMS QCOR Hospital 2567 structured projection.

Source observations, including memo rows, remain separate; no narratives,
names, addresses, contacts, current compliance inference, or property merges.
The historical source has no publisher release date: provenance is the
locked workbook digest and retrieval timestamp, never an invented date.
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

ROOT = Path(__file__).resolve().parents[1]
SOURCE_SHA = "0827c681005f3fe61b5e46f6448c3128456b5a7b25b0318738ab764d418c4eec"
SOURCE_CAPTURE = "2026-11-25T19:05:37.859410+00:00"
SOURCE_URL = "https://qcor.cms.gov/downloadHospital2567"
EXPECTED = {"rows":284391,"ccns":6952,"events":81025,"kinds":{"memo":77620,"tag":206771}}
DIRECTORIES = {
    "hospital": ("2026-11-12",5435,"222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"),
    "rehabilitation": ("2026-09-23",1222,"65bbd35e32ff5a1379c30c53c316ebcdee5d1712ee3192df01f9b210aef4f28d"),
    "long-term-hospital": ("2026-09-23",311,"e062c2a3c57be0e47f473c48be2c0c8aa1f77d456091c5a041fe1bf2569894d9"),
}
FIELDS = ("source_ordinal","survey_event_id","survey_date","survey_type","deficiency_tag",
          "published_tag_description","tag_type","row_kind","reported_hospital_subtype","cms_region")
SCOPE = ("Historical CMS QCOR hospital source observations, not distinct open violations, "
         "current certification, verified correction, or property identity. Same CCN and reported "
         "state are source-record candidates; ambiguous and unmatched source records remain separate.")
MAX_SHARD = 16*1024*1024
MAX_TOTAL = 100*1024*1024

def require(ok,message):
    if not ok:
        raise ValueError(message)

def encode(x):
    return (json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(",",":"))+"\n").encode("ascii")

def digest(b):
    return sha256(b).hexdigest()

def decode(b):
    return json.loads(b,object_pairs_hook=directory_pin.exact_json_keys)

def key_ok(ccn,state):
    return (isinstance(ccn,str) and re.fullmatch(r"[A-Z0-9]{6}",ccn) is not None and
            isinstance(state,str) and re.fullmatch(r"[A-Z]{2}",state) is not None)

def bucket(ccn,state):
    require(key_ok(ccn,state),"provider key domain")
    return state+"-"+str(sum(map(ord,ccn))%8)

def load_directories(root=ROOT, pins=DIRECTORIES):
    candidates=defaultdict(list)
    for source,(release,count,hash_) in pins.items():
        raw=(root/"web/public-directory"/(source+".json")).read_bytes()
        require(digest(raw)==hash_,"directory checksum")
        p=decode(raw)
        require(p["source"]==source and p["release"]==release and
                p["row_count"]==count==len(p["records"]),"directory release")
        seen=set()
        for row in p["records"]:
            ccn,state=row["ccn"],row["state"]
            require(key_ok(ccn,state) and (ccn,state) not in seen,"directory key")
            seen.add((ccn,state));candidates[(ccn,state)].append(source)
    return {k:sorted(v) for k,v in candidates.items()}

def directory_meta(pins):
    return {s:{"release":v[0],"records":v[1],"sha256":v[2]} for s,v in pins.items()}

def bounded(v,n):
    require(isinstance(v,str) and 0<len(v)<=n and
            not any(ord(c)<32 or ord(c)==127 for c in v),"structured text domain")
    return v

def validate_row(row):
    require(type(row) is list and len(row)==len(FIELDS),"row schema")
    ordinal,event,day,stype,tag,description,tagtype,kind,subtype,region=row
    require(type(ordinal) is int and ordinal>=2,"source ordinal")
    require(isinstance(event,str) and re.fullmatch(r"[A-Z0-9]{6}",event) is not None,"event key")
    require(isinstance(day,str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}",day) is not None and
            date.fromisoformat(day).isoformat()==day,"survey date")
    bounded(stype,28);bounded(tag,5);bounded(description,60);bounded(tagtype,11);bounded(subtype,36);bounded(region,17)
    require(re.fullmatch(r"[A-Z0-9]{1,5}",tag) is not None,"deficiency tag domain")
    expected_kind="memo" if tagtype.lower()=="memo" or re.fullmatch(r"[A-Z]0{4}",tag) else "tag"
    require(kind==expected_kind,"memo/deficiency classification")

class Audit:
    def __init__(self):
        self.ordinals=set();self.ccns=set();self.events=set();self.keys=set()
        self.kinds=Counter();self.associations=Counter();self.vocab=[set() for _ in range(6)]
    def add(self,ccn,state,candidates,row):
        validate_row(row)
        require(row[0] not in self.ordinals,"duplicate source ordinal")
        self.ordinals.add(row[0]);self.ccns.add(ccn);self.events.add((ccn,row[1],row[2]))
        self.keys.add((ccn,state));self.kinds[row[7]]+=1
        self.associations["no_directory_candidate" if not candidates else "one_exact_ccn_state_candidate" if len(candidates)==1 else "multiple_exact_ccn_state_candidates"]+=1
        for seen,i in zip(self.vocab,(3,4,5,6,8,9)):seen.add(row[i])
    def summary(self,expected):
        result={"rows":len(self.ordinals),"ccns":len(self.ccns),"events":len(self.events),"kinds":dict(self.kinds)}
        require(result==expected,"source population reconciliation")
        require(all(len(v)<=n for v,n in zip(self.vocab,(9,1413,969,6,10,10))),"published structured vocabulary exceeds prior audit")
        return {**result,"source_ccn_state_keys":len(self.keys),
                "directory_association_rows":dict(self.associations),
                "structured_vocabulary_cardinality":[len(v) for v in self.vocab]}

def project(db,directory,expected=EXPECTED,check_pins=True):
    if check_pins:
        actual=defaultdict(list)
        for s,ccn,state in db.execute("SELECT dataset,ccn,state FROM facilities WHERE dataset IN ('hospital','rehabilitation','long-term-hospital')"):
            actual[(ccn,state)].append(s)
        require({k:sorted(v) for k,v in actual.items()}==directory,"national/public directory parity")
        lock=decode((ROOT/"research/snapshot_release_20261125.json").read_bytes())
        pin=next(s for s in lock["sources"] if s["key"]=="qcor-hospital")
        require(pin["sha256"]==SOURCE_SHA and pin["retrieved_at"]==SOURCE_CAPTURE and
                pin["release"] is None and pin["stored_rows"]==EXPECTED["rows"],"original source lock")
        rows=db.execute("""SELECT r.id,r.source_sha256,r.download_url,r.expected_rows,r.stored_rows
          FROM qcor_hospital_current c JOIN qcor_hospital_releases r ON r.id=c.release_id""").fetchall()
        require(len(rows)==1 and rows[0][1:]==(SOURCE_SHA,SOURCE_URL,EXPECTED["rows"],EXPECTED["rows"]),"archive source release")
        rid=rows[0][0]
    else:
        rid=1
    packs=defaultdict(dict);audit=Audit()
    query="""SELECT ccn,state,row_ordinal,event_id,survey_date,survey_type,tag,description,tag_type,row_kind,subtype,region,release_id
              FROM qcor_hospital_rows ORDER BY state,ccn,survey_date DESC,event_id,row_ordinal"""
    for ccn,state,*row,release_id in db.execute(query):
        require(release_id==rid and key_ok(ccn,state),"mixed source or provider identity")
        candidates=directory.get((ccn,state),[])
        audit.add(ccn,state,candidates,row)
        item=packs[bucket(ccn,state)].setdefault(ccn,{"directory_sources":candidates,"rows":[]})
        item["rows"].append(row)
    return dict(packs),audit.summary(expected)

def source_meta():
    return {"source_id":"FS-020","name":"CMS QCOR Hospital 2567s","source_sha256":SOURCE_SHA,
            "source_capture":SOURCE_CAPTURE,"publisher_release":None,"fields":list(FIELDS)}

def write_candidate(output,packs,summary,pins=DIRECTORIES):
    require(not output.exists() and not output.is_symlink(),"new candidate root required")
    output.mkdir(mode=0o700);(output/"shards").mkdir(mode=0o700)
    manifest={"format_version":1,"source":source_meta(),"scope":SCOPE,"directories":directory_meta(pins),
              "summary":summary,"shards":{}}
    for name,records in sorted(packs.items()):
        raw=encode({"format_version":1,"source_sha256":SOURCE_SHA,"bucket":name,"records":records})
        require(0<len(raw)<=MAX_SHARD,"shard size")
        (output/"shards"/(name+".json")).write_bytes(raw)
        manifest["shards"][name]={"bytes":len(raw),"sha256":digest(raw),"provider_keys":len(records),
                                   "rows":sum(len(x["rows"]) for x in records.values())}
    (output/"manifest.json").write_bytes(encode(manifest))

def verify_candidate(output,directory,expected=EXPECTED,pins=DIRECTORIES):
    require(output.is_dir() and not output.is_symlink() and
            {x.name for x in output.iterdir()}=={"manifest.json","shards"},"candidate root contract")
    mpath=output/"manifest.json";sd=output/"shards"
    require(mpath.is_file() and not mpath.is_symlink() and 0<mpath.stat().st_size<=1024*1024 and
            sd.is_dir() and not sd.is_symlink(),"manifest paths")
    raw=mpath.read_bytes();m=decode(raw)
    require(set(m)=={"format_version","source","scope","directories","summary","shards"} and
            m["format_version"]==1 and m["source"]==source_meta() and m["scope"]==SCOPE and
            m["directories"]==directory_meta(pins),"manifest contract")
    require({p.name for p in sd.iterdir()}=={k+".json" for k in m["shards"]},"shard file membership")
    audit=Audit();size=0;seen=set()
    for name,pin in m["shards"].items():
        require(re.fullmatch(r"[A-Z]{2}-[0-7]",name) is not None,"shard key")
        path=sd/(name+".json")
        require(set(pin)=={"bytes","sha256","provider_keys","rows"} and path.is_file() and not path.is_symlink() and
                type(pin["bytes"]) is int and 0<pin["bytes"]<=MAX_SHARD and path.stat().st_size==pin["bytes"],"shard file contract")
        data=path.read_bytes();size+=len(data);require(digest(data)==pin["sha256"],"shard digest")
        shard=decode(data)
        require(set(shard)=={"format_version","source_sha256","bucket","records"} and shard["format_version"]==1 and
                shard["source_sha256"]==SOURCE_SHA and shard["bucket"]==name and len(shard["records"])==pin["provider_keys"],"shard contract")
        count=0;state=name[:2]
        for ccn,item in shard["records"].items():
            k=(ccn,state)
            require(bucket(ccn,state)==name and k not in seen,"provider shard membership");seen.add(k)
            require(set(item)=={"directory_sources","rows"} and item["directory_sources"]==directory.get(k,[]) and
                    isinstance(item["rows"],list) and item["rows"],"source association or rows")
            for row in item["rows"]:
                audit.add(ccn,state,item["directory_sources"],row);count+=1
        require(count==pin["rows"],"shard row reconciliation")
    result=audit.summary(expected)
    require(result==m["summary"] and size<=MAX_TOTAL,"manifest population")
    return {"status":"PASS","manifest_sha256":digest(raw),"shards":len(m["shards"]),"bytes":size,
            "source_summary":result,"publisher_downloads":0,"azure_writes":0,"narrative_fields":0,
            "public_app_deployed":False,"canonical_properties_confirmed":0}

def restore_build(output,receipt):
    require(not output.exists() and not receipt.exists() and not output.is_symlink() and not receipt.is_symlink()
            and not output.resolve().is_relative_to(ROOT) and not receipt.resolve().is_relative_to(ROOT),"output safety")
    directory=load_directories()
    history.archive.run_key(os.environ);os.umask(0o077);store=history.inventory.ReadOnlyAzure(os.environ)
    try:
        national=history.ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="qcor-hospital-candidate-") as tmp:
            base,_=history.ext.restore_national(store,national,Path(tmp)/"national")
            require(history.sha(base)==history.BASE_SHA,"national checksum")
            with closing(history.readonly(base)) as db:packs,summary=project(db,directory)
            write_candidate(output,packs,summary);del packs
            result=verify_candidate(output,directory)
            require(history.sha(base)==history.BASE_SHA,"national checksum after projection")
            history.ext.unchanged(store,national)
            result.update({"national_database_sha256":history.BASE_SHA,"national_receipt_sha256":national["receipt_sha256"]})
    finally:store.close()
    with receipt.open("xb") as out:out.write(encode(result))
    print("CMS_QCOR_HOSPITAL_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build-candidate",type=Path)
    mode.add_argument("--verify-candidate",type=Path)
    parser.add_argument("--receipt",type=Path)
    args=parser.parse_args()
    try:
        if args.build_candidate:
            require(args.receipt is not None,"receipt required")
            restore_build(args.build_candidate,args.receipt)
        else:
            require(args.receipt is None,"verification does not write a receipt")
            print("CMS_QCOR_HOSPITAL_CANDIDATE_RECHECK",json.dumps(verify_candidate(args.verify_candidate,load_directories()),sort_keys=True),flush=True)
    except ValueError as exc:
        # No unbounded source values or credentials in a public CI log.
        reason=str(exc)
        known={"structured text domain","deficiency tag domain","event key","survey date","memo/deficiency classification","source population reconciliation","published structured vocabulary exceeds prior audit","national/public directory parity","archive source release","original source lock","shard size","manifest population","national checksum","national checksum after projection"}
        parser.exit(1,"QCOR hospital candidate failed: "+(reason if reason in known else "qualification contract")+". No source values emitted.\n")
    except Exception:
        parser.exit(1,"QCOR hospital candidate failed; no source values emitted.\n")

if __name__=="__main__":
    main()
