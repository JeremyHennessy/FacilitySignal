"""Bounded EMTALA structured field qualification; only reviewed public-source vocabulary."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import re
import tempfile
from datetime import datetime, timezone
from scripts import probe_qcor_hospital as probe
from scripts import build_cms_qcor_hospital_regulatory as hospital
from collect_qcor_hospital import identifier,survey_date,text_field
import openpyxl

ROOT=Path(__file__).resolve().parents[1]
URL="https://qcor.cms.gov/downloadEMTALA2567"
REPORT="https://qcor.cms.gov/reportEMTALA.jsp"
SOURCE_SHA="a7ce02e260fb2b2bcbb5838bb3dff97b34674347e2f1c21840386a82e3cb212b"
SOURCE_CAPTURE="2026-12-01T19:40:25.097541+00:00"
EXPECTED_ROWS=11772
EXPECTED_MISSING_SURVEY_TYPE=22  # Exact pinned-source diagnostic, run 46735367960.
SHEET="EMTALA 2567s"
HEADER=("CCN","Facility Name","Hospital Subtype","Street Address","City","State/Territory","ZIP","Survey Event ID","Survey Date","Survey Type","Deficiency Tag","Deficiency Description","Deficiency Tag Type",*("Statement of Deficiency Text (Part "+str(i)+")" for i in range(1,5)))
FIELDS=["source_ordinal","survey_event_id","survey_date","survey_type","deficiency_tag","published_tag_description","tag_type","row_kind","reported_hospital_subtype"]
require,encode,digest,decode=hospital.require,hospital.encode,hospital.digest,hospital.decode

def known_hospital(root=ROOT):
    p=root/"web/cms-qcor-hospital"
    directory=hospital.load_directories(root)
    m=decode((p/"manifest.json").read_bytes())
    require(digest((p/"manifest.json").read_bytes())=="abf49ff108e06e7444fe8184d7137586866ee6e8f75e9a91a8f418a8cdfb149d","hospital manifest pin")
    # Use only exact already qualified public generic descriptions and structured vocabularies.
    vocab={i:set() for i in (3,4,6,8)}
    descriptions=set();events=set();findings=set();n=0
    for bucket,pin in m["shards"].items():
        raw=(p/"shards"/(bucket+".json")).read_bytes()
        require(digest(raw)==pin["sha256"],"hospital shard checksum")
        sh=decode(raw);state=bucket[:2];count=0
        for ccn,item in sh["records"].items():
            require(hospital.bucket(ccn,state)==bucket,"hospital bucket")
            for row in item["rows"]:
                for i in vocab:vocab[i].add(row[i])
                descriptions.add((row[4],row[5],row[6]))
                events.add((ccn,state,row[1],row[2]))
                findings.add((ccn,state,row[1],row[2],row[4],row[6],row[7]))
                count+=1
        require(count==pin["rows"],"hospital shard population");n+=count
    require(n==284391,"hospital reference rows")
    return directory,vocab,descriptions,events,findings

def project_row(ordinal,values,vocab,descriptions):
    require(2<=ordinal<=EXPECTED_ROWS+1 and len(values)==len(HEADER),"source row shape")
    ccn=identifier(values[0],ccn=True)
    state=text_field(values[5],80).upper()
    require(hospital.key_ok(ccn,state),"source provider key")
    event=identifier(values[7]);day=survey_date(values[8])
    stype=text_field(values[9],150)
    tag=text_field(values[10],40).upper()
    desc=text_field(values[11],500)
    tagtype=text_field(values[12],100)
    subtype=text_field(values[2],100)
    require((stype == "" or stype in vocab[3]) and tag in vocab[4] and tagtype in vocab[6] and subtype in vocab[8],"unqualified structured source vocabulary")
    require(re.fullmatch(r"[A-Z0-9]{1,5}",tag) is not None,"deficiency tag domain")
    kind="memo" if tagtype.lower()=="memo" or re.fullmatch(r"[A-Z]0{4}",tag) else "tag"
    # Never publish an unreviewed description even if the publisher labels it as such.
    safe_desc=desc if (tag,desc,tagtype) in descriptions else None
    return ccn,state,[ordinal,event,day,stype,tag,safe_desc,tagtype,kind,subtype]

def summarize(rows,known):
    directory,vocab,descriptions,hevents,hfindings=known
    ords=set();events=set();keys=set();kinds=Counter();associations=Counter()
    overlaps=Counter();suppressed=0;missing_survey_type=0
    for ccn,state,row,links in rows:
        require(hospital.key_ok(ccn,state) and type(row) is list and len(row)==9,"record shape")
        ordinal,event,day,stype,tag,desc,tagtype,kind,subtype=row
        require(type(ordinal) is int and 2<=ordinal<=EXPECTED_ROWS+1 and ordinal not in ords,"source ordinal")
        require(isinstance(event,str) and identifier(event)==event and isinstance(day,str) and survey_date(day)==day,"event date")
        require((stype == "" or stype in vocab[3]) and tag in vocab[4] and tagtype in vocab[6] and subtype in vocab[8] and (desc is None or (tag,desc,tagtype) in descriptions),"qualified public vocabulary")
        missing_survey_type+=stype == ""
        require(kind==("memo" if tagtype.lower()=="memo" or re.fullmatch(r"[A-Z]0{4}",tag) else "tag"),"row kind")
        require(links==directory.get((ccn,state),[]),"directory candidate parity")
        ords.add(ordinal);keys.add((ccn,state));events.add((ccn,state,event,day));kinds[kind]+=1
        associations["none" if not links else "single" if len(links)==1 else "multiple"]+=1
        overlaps["exact_hospital_event_key_rows" if (ccn,state,event,day) in hevents else "other_event_key_rows"]+=1
        overlaps["exact_hospital_structured_finding_key_rows" if (ccn,state,event,day,tag,tagtype,kind) in hfindings else "other_structured_finding_key_rows"]+=1
        suppressed+=desc is None
    require(ords==set(range(2,EXPECTED_ROWS+2)),"exact source row count and ordinals")
    require(missing_survey_type==EXPECTED_MISSING_SURVEY_TYPE,"exact missing survey type count")
    return {"source_rows":len(ords),"source_ccn_state_keys":len(keys),"source_event_keys":len(events),"row_kinds":dict(kinds),"directory_association_rows":dict(associations),"hospital_overlap_rows":dict(overlaps),"suppressed_unreviewed_description_rows":suppressed,"missing_survey_type_rows":missing_survey_type,"narrative_fields":0,"canonical_properties_confirmed":0}

def build(workbook,output):
    known=known_hospital()
    require(digest(workbook.read_bytes())==SOURCE_SHA,"publisher workbook digest changed")
    require(not output.exists(),"new candidate root")
    book=openpyxl.load_workbook(workbook,read_only=True,data_only=True,keep_links=False)
    packs=defaultdict(dict);rows=[]
    try:
        require(book.sheetnames==[SHEET],"source worksheet")
        sheet=book[SHEET];sheet.reset_dimensions()
        iterator=sheet.iter_rows(values_only=True)
        require(tuple(next(iterator,()))==HEADER,"exact source header")
        for ordinal,values in enumerate(iterator,2):
            if not any(v is not None and v!="" for v in values):continue
            ccn,state,row=project_row(ordinal,values,known[1],known[2])
            links=known[0].get((ccn,state),[])
            packs[hospital.bucket(ccn,state)].setdefault(ccn,{"directory_sources":links,"rows":[]})["rows"].append(row)
            rows.append((ccn,state,row,links))
    finally:book.close()
    summary=summarize(rows,known)
    output.mkdir(mode=0o700);(output/"shards").mkdir(mode=0o700)
    m={"format_version":1,"source":{"name":"CMS QCOR EMTALA 2567s","source_sha256":SOURCE_SHA,"source_capture":SOURCE_CAPTURE,"publisher_release":None,"fields":FIELDS,"source_url":URL},"summary":summary,"directories":hospital.directory_meta(hospital.DIRECTORIES),"shards":{}}
    for bucket,records in sorted(packs.items()):
        raw=encode({"format_version":1,"source_sha256":SOURCE_SHA,"bucket":bucket,"records":records})
        require(0<len(raw)<=16*1024*1024,"shard bound")
        (output/"shards"/(bucket+".json")).write_bytes(raw)
        m["shards"][bucket]={"bytes":len(raw),"sha256":digest(raw),"rows":sum(len(x["rows"]) for x in records.values()),"provider_keys":len(records)}
    (output/"manifest.json").write_bytes(encode(m))
    return verify(output,known)

def verify(output,known=None):
    known=known or known_hospital()
    require(output.is_dir() and not output.is_symlink() and {x.name for x in output.iterdir()}=={"manifest.json","shards"},"candidate paths")
    raw=(output/"manifest.json").read_bytes();m=decode(raw)
    expected_source={"name":"CMS QCOR EMTALA 2567s","source_sha256":SOURCE_SHA,"source_capture":SOURCE_CAPTURE,"publisher_release":None,"fields":FIELDS,"source_url":URL}
    require(set(m)=={"format_version","source","summary","directories","shards"} and m["format_version"]==1 and m["source"]==expected_source and m["directories"]==hospital.directory_meta(hospital.DIRECTORIES),"manifest")
    rows=[];size=0
    sd=output/"shards"
    require(sd.is_dir() and not sd.is_symlink() and {p.name for p in sd.iterdir()}=={k+".json" for k in m["shards"]},"shard file membership")
    for b,pin in m["shards"].items():
        require(re.fullmatch(r"[A-Z]{2}-[0-7]",b) is not None,"bucket")
        p=sd/(b+".json");require(p.is_file() and not p.is_symlink() and set(pin)=={"bytes","sha256","rows","provider_keys"} and p.stat().st_size==pin["bytes"] and 0<pin["bytes"]<=16*1024*1024,"shard file")
        data=p.read_bytes();size+=len(data);require(digest(data)==pin["sha256"],"shard checksum")
        sh=decode(data);require(set(sh)=={"format_version","source_sha256","bucket","records"} and sh["format_version"]==1 and sh["source_sha256"]==SOURCE_SHA and sh["bucket"]==b and len(sh["records"])==pin["provider_keys"],"shard metadata")
        n=0
        for ccn,item in sh["records"].items():
            state=b[:2]
            require(hospital.bucket(ccn,state)==b and set(item)=={"directory_sources","rows"} and type(item["rows"]) is list and item["rows"],"provider record")
            for row in item["rows"]:rows.append((ccn,state,row,item["directory_sources"]));n+=1
        require(n==pin["rows"],"shard row count")
    summary=summarize(rows,known);require(summary==m["summary"] and size<=32*1024*1024,"candidate reconciliation")
    return {"status":"PASS","manifest_sha256":digest(raw),"source_sha256":SOURCE_SHA,"shards":len(m["shards"]),"bytes":size,**summary,"public_app_deployed":False,"azure_writes":0}

def main():
    p=argparse.ArgumentParser(description=__doc__);mode=p.add_mutually_exclusive_group(required=True);mode.add_argument("--build",type=Path);mode.add_argument("--verify",type=Path);p.add_argument("--receipt",type=Path);a=p.parse_args()
    try:
        if a.build:
            require(a.receipt is not None and not a.receipt.exists(),"new receipt")
            probe.URL=URL
            with tempfile.TemporaryDirectory(prefix="emtala-structured-") as temp:
                path=Path(temp)/"emtala.xlsx"
                meta=probe.download(path)
                require(meta["sha256"]==SOURCE_SHA,"publisher workbook digest changed")
                receipt=build(path,a.build)
            receipt.update({"retrieved_at":datetime.now(timezone.utc).isoformat(),"publisher_downloads":1})
            with a.receipt.open("xb") as out:out.write(encode(receipt))
            print("EMTALA_RECORD_CANDIDATE",encode(receipt).decode(),flush=True)
        else:
            require(a.receipt is None,"verification no receipt")
            print("EMTALA_RECORD_RECHECK",encode(verify(a.verify)).decode(),flush=True)
    except ValueError as e:
        reason=str(e);allowed={"publisher workbook digest changed","unqualified structured source vocabulary","exact source header","source worksheet","source provider key","exact source row count and ordinals","qualified public vocabulary","source row shape","source ordinal","event date","candidate reconciliation","exact missing survey type count"}
        p.exit(1,"EMTALA record qualification stopped: "+(reason if reason in allowed else "source contract")+". No source values emitted.\n")
    except Exception:
        p.exit(1,"EMTALA record qualification stopped; no source values emitted.\n")

if __name__=="__main__":main()
