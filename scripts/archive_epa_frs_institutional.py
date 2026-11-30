"""Private FRS source-native institutional projection and explicit cross-source candidates.

Only source rows with corroborated public institutional name/address/city/state/ZIP
and reported healthcare NAICS 621-623. No raw address/name, coordinates, personal
contact fields, equipment, program identifiers or current compliance claims stored.
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
import urllib.request
import zipfile
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
from datetime import datetime, timezone
import azure_national_archive as archive
from build_combined import require, sha, readonly, check_integrity
from scripts import azure_source_archive as storage, azure_verified_extension as ext
from scripts import archive_epa_frs_healthcare as frs

ROOT=Path(__file__).resolve().parents[1]
KEY="epa-frs-institutional-corroboration"
PACKS={
    "dialysis":("27c5c03e90451e90b703e61beb9c316951a60c02",7471),
    "hospital":("b0f0c73946064b5cb754912f685d2fcf975fb02b",5435),
    "long-term-hospital":("4e7e88646adba0076bb6c46e1bd9bfedfa280e48",311),
    "nursing":("35274944fb33e1a617b6e029e8c1a837f3ad97ad",14686),
    "rehabilitation":("009eca9c0400521f8547bc542fa51cadb85be317",1222),
}
STATES=set("AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY DC AS GU MP PR VI".split())
EXCLUDED=re.compile(r"\b(?:military|air force|army|naval|navy|joint base|correctional|detention|prison|shelter|confidential|protected location|safe house|domestic violence)\b",re.I)
FAC_FIELDS={"REGISTRY_ID","FAC_NAME","FAC_STREET","FAC_CITY","FAC_STATE","FAC_ZIP"}
HEALTH={"621","622","623"}
MAX_CANDIDATES=100000

def normalize(s):
    return " ".join(s.split()).casefold() if isinstance(s,str) else ""

def identity(name,address,city,state,postal):
    if not all(isinstance(v,str) and 0<len(v)<=300 and not any(ord(c)<32 for c in v)
               for v in (name,address,city,state,postal)):
        return None
    if EXCLUDED.search(name+" "+address):return None
    state=state.strip().upper();postal=postal.strip()
    if state not in STATES or not re.fullmatch(r"[0-9]{5}(?:-?[0-9]{4})?",postal):
        return None
    if not re.match(r"^\s*\d+\s+\S",address):return None
    key=(normalize(name),normalize(address),normalize(city),state,postal[:5])
    return key if all(key) else None

def load_directory():
    by_identity=defaultdict(list);pins={};counts=Counter();seen=set()
    for dataset,(blob,n) in PACKS.items():
        raw=(ROOT/"web/public-directory"/(dataset+".json")).read_bytes()
        require(hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()==blob,"FRS directory pin")
        doc=json.loads(raw)
        require(doc["source"]==dataset and doc["row_count"]==len(doc["records"])==n,"FRS directory scope")
        pins[dataset]={"git_blob":blob,"sha256":hashlib.sha256(raw).hexdigest(),"release":doc["release"],"source_rows":n}
        for r in doc["records"]:
            key=(dataset,r["state"],r["ccn"])
            require(key not in seen,"FRS directory duplicate provider key")
            seen.add(key)
            ident=identity(*(r[k] for k in ("name","address","city","state","zip")))
            if ident is None:counts["excluded_ineligible_identity"]+=1;continue
            require(re.fullmatch(r"[A-Za-z0-9]{6}",r["ccn"]) is not None,"FRS provider identifier shape")
            by_identity[ident].append(key);counts["eligible"]+=1
    require(sum(counts.values())==len(seen)==sum(v[1] for v in PACKS.values()),"FRS input reconciliation")
    return by_identity,pins,dict(counts)

def head():
    req=urllib.request.Request(frs.URL,method="HEAD",headers={"User-Agent":"FacilitySignal institutional data research/1.0","Accept-Encoding":"identity"})
    with urllib.request.build_opener(frs.Redirect()).open(req,timeout=60) as r:
        require(r.geturl()==frs.URL and r.headers.get("Content-Encoding","identity").lower()=="identity","FRS transport scope")
        v={"etag":r.headers.get("ETag"),"last_modified":r.headers.get("Last-Modified"),"bytes":int(r.headers["Content-Length"]) if r.headers.get("Content-Length") else None}
        require(bool(v["etag"] or v["last_modified"]),"FRS missing source validators")
        return v

def stable(before,actual,after):
    require(before==after and all(actual[k]==before[k] for k in ("etag","last_modified")),"FRS source version changed")
    require(before["bytes"] is None or before["bytes"]==actual["bytes"],"FRS transfer length changed")

def stream(z,m,required):
    f,r=frs.reader(z,m,required)
    try:yield from frs.rows(r)
    finally:f.close()

def scan(path,by_identity):
    counters={k:Counter() for k in frs.REQUIRED}
    candidates={};matched_sectors=defaultdict(set);programs=Counter()
    with zipfile.ZipFile(path) as z:
        ms=frs.members(z)
        name="FRS_FACILITIES.csv";c=counters[name]
        for row in stream(z,ms[name],FAC_FIELDS):
            c["input"]+=1
            ident=identity(*(row[k] for k in ("FAC_NAME","FAC_STREET","FAC_CITY","FAC_STATE","FAC_ZIP")))
            if ident is None or ident not in by_identity:c["no_eligible_exact_identity"]+=1;continue
            key=frs.registry_id(row["REGISTRY_ID"])
            if key is None:c["invalid_matched_registry_id"]+=1;continue
            require(key not in candidates,"FRS duplicate matching registry identity")
            candidates[key]=(ident[3],tuple(sorted(by_identity[ident])))
            c["exact_identity_candidate"]+=1
            require(len(candidates)<=MAX_CANDIDATES,"FRS candidate bound")
        name="FRS_NAICS_CODES.csv";c=counters[name]
        for row in stream(z,ms[name],frs.REQUIRED[name]):
            c["input"]+=1;key=frs.registry_id(row["REGISTRY_ID"]);v=row["NAICS_CODE"].strip()
            if key not in candidates:c["outside_matched_registry"]+=1;continue
            if not re.fullmatch(r"[0-9]{6}",v) or v[:3] not in HEALTH:
                c["no_qualifying_healthcare_code"]+=1;continue
            matched_sectors[key].add(v);c["matched_healthcare_code"]+=1
        name="FRS_PROGRAM_LINKS.csv";c=counters[name]
        for row in stream(z,ms[name],frs.REQUIRED[name]):
            c["input"]+=1;key=frs.registry_id(row["REGISTRY_ID"])
            if key not in matched_sectors:c["outside_eligible_registry"]+=1;continue
            code=frs.code(row["PGM_SYS_ACRNM"])
            if code is None:c["unrecognized_program_acronym"]+=1;continue
            programs[(key,code)]+=1;c["reported_program_link_row"]+=1
        for name,c in counters.items():
            require(c["input"]>0 and c["input"]==sum(v for k,v in c.items() if k!="input"),"FRS source disposition reconciliation")
        members={n:{"bytes":m.file_size,"crc32":format(m.CRC,"08x")} for n,m in ms.items()}
    require(candidates and matched_sectors,"FRS no qualified institutional candidates")
    registry=[(k,candidates[k][0]) for k in sorted(matched_sectors)]
    pairs=[(k,*p) for k in sorted(matched_sectors) for p in candidates[k][1]]
    naics=[(k,v) for k in sorted(matched_sectors) for v in sorted(matched_sectors[k])]
    link_counts=[(k,p,n) for (k,p),n in sorted(programs.items())]
    return (registry,pairs,naics,link_counts),{"source_rows":{k:dict(v) for k,v in counters.items()},
        "members":members,"name_address_candidates_before_healthcare_code":len(candidates),
        "excluded_without_healthcare_code":len(candidates)-len(matched_sectors)}

def summarize(tables):
    registry,pairs,naics,links=tables
    keys={r[0] for r in registry};pkeys={(r[1],r[2],r[3]) for r in pairs}
    require(len(keys)==len(registry)>0 and len(pairs)==len(set(pairs)) and
            len(naics)==len(set(naics)) and len({(k,p) for k,p,n in links})==len(links),"FRS projection uniqueness")
    states=dict(registry)
    require(all(frs.registry_id(k)==k and st in STATES for k,st in registry),"FRS registry domain")
    require({r[0] for r in pairs}=={r[0] for r in naics}==keys and
            all(k in keys and d in PACKS and st==states[k] and re.fullmatch(r"[A-Za-z0-9]{6}",ccn)
                for k,d,st,ccn in pairs),"FRS candidate domain")
    require(all(re.fullmatch(r"[0-9]{6}",v) and v[:3] in HEALTH for k,v in naics),"FRS industry domain")
    require(all(k in keys and frs.code(p)==p and type(n) is int and n>0 for k,p,n in links),"FRS program domain")
    per_registry=Counter(p[0] for p in pairs);per_provider=Counter(p[1:] for p in pairs)
    unique=sum(per_registry[p[0]]==1 and per_provider[p[1:]]==1 for p in pairs)
    return {"stored_rows":len(registry),"candidate_pair_rows":len(pairs),"distinct_provider_keys":len(pkeys),
            "one_to_one_candidate_pairs":unique,"ambiguous_candidate_pairs":len(pairs)-unique,
            "reported_naics_associations":len(naics),"registry_program_acronym_pairs":len(links),
            "reported_program_link_source_rows":sum(n for k,p,n in links),
            "by_provider_family":dict(Counter(p[1] for p in pairs)),
            "confirmed_property_links":0,"confirmed_current_compliance":0,
            "retained_names_addresses_contacts_coordinates":0,"retained_program_identifiers":0,
            "public_promotion":False,"scope":"Exact name, street, city, state and ZIP5 source-text corroboration; whitespace/case normalization only; healthcare NAICS 621-623. Registry rows are source-native records, pairs are candidates. No building, ownership, present compliance, equipment or active permit inferred."}

def project(tables,out):
    require(not out.exists(),"FRS projection exists")
    summary=summarize(tables)
    with closing(sqlite3.connect(out)) as db:
        db.executescript("""
        CREATE TABLE registry(registry_id TEXT PRIMARY KEY,reported_state TEXT NOT NULL);
        CREATE TABLE provider_candidates(registry_id TEXT,dataset TEXT,provider_state TEXT,ccn TEXT,PRIMARY KEY(registry_id,dataset,provider_state,ccn));
        CREATE TABLE naics(registry_id TEXT,reported_code TEXT,PRIMARY KEY(registry_id,reported_code));
        CREATE TABLE program_counts(registry_id TEXT,program_acronym TEXT,reported_rows INTEGER NOT NULL,PRIMARY KEY(registry_id,program_acronym));
        """)
        for sql,rows in zip(("INSERT INTO registry VALUES (?,?)","INSERT INTO provider_candidates VALUES (?,?,?,?)","INSERT INTO naics VALUES (?,?)","INSERT INTO program_counts VALUES (?,?,?)"),tables):
            db.executemany(sql,rows)
        db.commit();check_integrity(db)
    return summary

def recover(path,summary):
    with closing(readonly(path)) as db:
        check_integrity(db)
        names={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        require(names=={"registry","provider_candidates","naics","program_counts"},"FRS restored schema")
        tables=[db.execute("SELECT * FROM "+n+" ORDER BY 1,2").fetchall() for n in ("registry","provider_candidates","naics","program_counts")]
        require(summarize(tables)=={k:summary[k] for k in summarize(tables)},"FRS restored summary parity")

def run(store,national,root):
    by_identity,pins,counts=load_directory()
    path=root/"source.zip";before=head();raw=frs.download(path);after=head();stable(before,raw,after)
    tables,screen=scan(path,by_identity)
    require(sha(path)==raw["sha256"],"FRS source bytes changed");path.unlink()
    identity_pin={"raw_sha256":raw["sha256"],"directory_pins":pins,"projector_version":1,
                  "scope":"source_native_registry_with_exact_institutional_candidates"}
    digest=hashlib.sha256(json.dumps(identity_pin,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    source={"kind":"epa_frs_selected_registry_projection","sha256":digest,"identity":identity_pin,"raw_source":raw,
            "documentation":frs.DOC,"retrieved_at":datetime.now(timezone.utc).isoformat()}
    out=root/"projection.sqlite3";summary={**project(tables,out),**screen,"directory_dispositions":counts}
    rec=storage.existing(store,KEY,digest)
    if rec:require(rec["summary"]==summary and rec["publisher"]["identity"]==identity_pin,"FRS receipt drift")
    else:
        audit={"publisher":source,"summary":summary,"projection_sha256":sha(out),"projection_bytes":out.stat().st_size,
               "reuse_review":"pending","public_promotion":False}
        rec=storage.publish(store,KEY,source,out,audit,root,national)
    restored=root/"restored";restored.mkdir(mode=0o700)
    for item in rec["files"]:ext.fetch_verified(store,rec["payload_prefix"]+"/"+item["path"],item,restored/item["path"])
    audit=json.loads((restored/"audit.json").read_text())
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==rec["summary"] and
            audit["projection_sha256"]==sha(restored/"projection.sqlite3"),"FRS recovered receipt")
    recover(restored/"projection.sqlite3",summary);ext.unchanged(store,national)
    return {"receipt":rec,"independent_restore":{"status":"PASS","restored_registry_rows":summary["stored_rows"],
            "restored_candidate_pairs":summary["candidate_pair_rows"],"checksum_files":2,"sqlite_integrity":"passed","public_promotion":False}}

def main():
    p=argparse.ArgumentParser();p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"FRS receipt exists");archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="frs-institutional-") as d:result=run(store,national,Path(d))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_FRS_INSTITUTIONAL_VERIFIED",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_FRS_INSTITUTIONAL_FAILED",json.dumps({"type":type(e).__name__,"http_status":getattr(e,"code",None),
               "detail":str(e) if isinstance(e,ValueError) and str(e).startswith("FRS ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
