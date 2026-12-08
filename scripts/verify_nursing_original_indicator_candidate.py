"""Independent readback by source ordinal; never publishes the candidate."""
import argparse
import csv
import hashlib
import io
import json
import re
from datetime import date, datetime
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/"web/cms-nursing-regulatory"
BASE_PIN="509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948"
ARCHIVE_PIN="b456ceebba420790142cd833988bbf93e17b7610791a2ba3af6217b6d2b6df28"
CANDIDATE_PIN="6f0d681136bbc2c68b5f4faeb14621ac8bddc30fb0589daecd43cfca8751c774"
CUT=date(2026,10,28)
MEMBERS={
 "health_citations":("r5ix-sfxw_2026-10-01_NH_HealthCitations_Oct2026.csv","15185c61678f9bcc663076de666d5054a0ca34249c97206cf9e0e3f4ae922473",418682),
 "fire_citations":("ifjz-ge4w_2026-10-01_NH_FireSafetyCitations_Oct2026.csv","54a18c6409013e2bdcac2da315ddc4557430a993fd324abecd34d7d071c70cb7",200387)}
FIELDS=("Inspection Cycle","Standard Deficiency","Complaint Deficiency","Infection Control Inspection Deficiency","Citation under IDR","Citation under IIDR")
W={
 "deficient, provider has date of correction":"source_reports_date_of_correction",
 "deficient, provider has plan of correction":"source_reports_plan",
 "past non-compliance":"source_reports_past_noncompliance"}

def demand(v,message):
    if not v: raise ValueError(message)

def digest(b):return hashlib.sha256(b).hexdigest()

def verify_candidate_manifest(raw):
    # The October companion is immutable; structural validation alone is not a byte pin.
    demand(digest(raw)==CANDIDATE_PIN,"candidate manifest changed")
    return json.loads(raw)

def raw_rows(archive, member, pin, count):
    with archive.open(member) as f:
        demand(hashlib.file_digest(f,"sha256").hexdigest()==pin,"source member changed")
    out=[None]
    with io.TextIOWrapper(archive.open(member),encoding="utf-8-sig",newline="") as f:
        for r in csv.DictReader(f,strict=True):
            out.append(r)
    demand(len(out)==count+1,"row number changed")
    return out

def verify_row(literal,row,reported,ccn,state):
    demand(type(literal) is list and len(literal)==7,"candidate row layout")
    demand(row["CMS Certification Number (CCN)"].strip().upper()==ccn and
           row["State"].strip().upper()==state,"original provider mismatch")
    demand(literal[1:]==[row[k] for k in FIELDS] and literal[1] in ("1","2","3") and
           set(literal[2:])<={"Y","N"},"original source literal mismatch")
    # Reconstruct the currently shown row directly, independently of the
    # producer's historical row hash or order. Check every chosen raw ordinal.
    when=row["Survey Date"].strip()
    try: day=date.fromisoformat(when).isoformat()
    except ValueError: day=datetime.strptime(when,"%m/%d/%Y").date().isoformat()
    raw_correct=row["Deficiency Corrected"].strip()
    words=" ".join(raw_correct.casefold().split())
    raw_date=row["Correction Date"].strip()
    parsed=None
    if not raw_date: context="blank"
    elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}",raw_date): context="non_iso_uninterpreted"
    else:
        try:
            parsed=date.fromisoformat(raw_date)
            context="after_release" if parsed>CUT else "on_or_before_release"
        except ValueError: context="invalid_iso"
    direct=[day,row["Survey Type"].strip(),row["Deficiency Prefix"].strip()+row["Deficiency Tag Number"].strip(),
            row["Deficiency Category"].strip(),row["Deficiency Description"].strip(),row["Scope Severity Code"].strip(),
            raw_correct or None,W.get(words,"unmapped" if words else "blank"),raw_date if parsed is not None else None,context]
    demand(direct==reported,"source ordinal does not match this canonical row")

def readback(archive_path,candidate):
    with archive_path.open("rb") as f:
        demand(hashlib.file_digest(f,"sha256").hexdigest()==ARCHIVE_PIN,"original ZIP changed")
    old_raw=(BASE/"manifest.json").read_bytes()
    demand(digest(old_raw)==BASE_PIN,"base pack changed")
    old=json.loads(old_raw)
    mraw=(candidate/"manifest.json").read_bytes(); m=verify_candidate_manifest(mraw)
    directory=(ROOT/"web/public-directory/nursing.json").read_bytes()
    demand(digest(directory)==m.get("directory_sha256")==old["directory_sha256"],"directory changed")
    states={r["ccn"]:r["state"] for r in json.loads(directory)["records"]}
    demand(m.get("base_pack_sha256")==BASE_PIN and m.get("original_fields")==["source_ordinal",*FIELDS]
           and m.get("edition")=="2026-10-28" and m.get("published") is False,"candidate scope changed")
    shards=m["shards"]
    demand(set(shards)==set(old["shards"]) and {p.name for p in (candidate/"shards").iterdir()}==
           {n+".json" for n in shards},"candidate inventory changed")
    report={}
    with ZipFile(archive_path) as zsource:
        for family,(member,pin,count) in MEMBERS.items():
            raw=raw_rows(zsource,member,pin,count)
            used=bytearray(count+1); seen=0
            for bucket,x in sorted(shards.items()):
                original=(BASE/"shards"/f"{bucket}.json").read_bytes()
                demand(digest(original)==old["shards"][bucket]["sha256"],"base shard changed")
                path=candidate/"shards"/f"{bucket}.json"; record=path.read_bytes()
                demand(not path.is_symlink() and len(record)==x["bytes"] and digest(record)==x["sha256"],"candidate shard changed")
                v=json.loads(record); a=v["records"]; b=json.loads(original)["records"]
                demand(v["bucket"]==bucket and v["edition"]==m["edition"] and set(a)==set(b) and
                       len(a)==x["providers"],"candidate provider membership mismatch")
                chunk=0
                for ccn, pack in a.items():
                    demand(set(pack)==set(MEMBERS) and len(pack[family])==len(b[ccn][family]),"candidate row count mismatch")
                    canonical=set()
                    for candidate_row, original_row in zip(pack[family],b[ccn][family]):
                        ordinal=candidate_row[0]
                        demand(type(ordinal) is int and 1<=ordinal<=count and not used[ordinal],"duplicate or invalid source ordinal")
                        demand(tuple(original_row) not in canonical,"base rows equal; independent ordinal match ambiguous")
                        canonical.add(tuple(original_row))
                        verify_row(candidate_row,raw[ordinal],original_row,ccn,states[ccn])
                        used[ordinal]=1; seen+=1; chunk+=1
                demand(chunk==x["rows"][family],"candidate bucket total mismatch")
            demand(seen==sum(used)==count,"incomplete verified row coverage")
            report[family]={"verified_rows":seen,"verified_cells_including_ordinal":seen*7}
    return {"status":"INDEPENDENT_READBACK_PASSED_OFFLINE_NOT_ADMITTED","shards":len(shards),
            "manifest_sha256":digest(mraw),"families":report,"new_public_admission":0,"azure_writes":0}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive",type=Path);p.add_argument("candidate",type=Path)
    a=p.parse_args();print(json.dumps(readback(a.archive,a.candidate),indent=2,sort_keys=True))
