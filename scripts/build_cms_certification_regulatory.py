"""Qualify minimal structured certification/status fields from the pinned national archive.

Source-scoped public POS identifiers only; no names, street addresses, contact
fields, individual owners, or physical-property merges. Historical status is
not a conclusion about present-day operations or compliance.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile

from scripts import nursing_regulatory_history as history
from scripts import build_cms_qcor_hospital_regulatory as common
from identity_status_recovery import SCOPES, match_state, agreement, zip5
from iqies_status_evidence import parsed_date

ROOT=Path(__file__).resolve().parents[1]
PERIOD="2026-07-01/2026-09-30"
SOURCES={
    "qies":("8c83318826efc7de996811c22b67f5422ad639581e94830817645d5c0585bf7c",13598),
    "iqies":("50b3fd74d88e08d2eaaf60e11a9230175acae0045b9fe9f803b91be8b8359dd2",100334),
    "clia":("b7b7dce68abec2ad69b6c3378ff14e0b1c4e12f5dda433d12db2cf8eb4c5b1bf",686058),
}
DIRECTORIES={
    **common.DIRECTORIES,
    "nursing":("2026-10-28",14686,"36363899e56c97433686ce8617a7d4b557b272a155e8a8eba1822c6f7a36e3ce"),
    "dialysis":("2026-10-28",7471,"e8343f678ec1780ac49047f162754657f60eaa3f61b1d4f48ea4b55d39d4008a"),
    "home-health":("2026-10-21",12409,"3b244338ff11e39258aa0620a4b3a6f1813c6b8569f0290380f06493e0344d3d"),
    "hospice":("2026-11-20",6470,"3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4"),
}
FIELDS=["source_ordinal","reported_state","provider_type_code","subtype_code","certification_date_text","termination_date_text","registry_status_code",
        "iqies_termination_code","iqies_termination_value_state","iqies_federal_status_id","iqies_survey_compliance_value_state","iqies_termination_date","iqies_termination_date_state"]
PAIR_FIELDS=["directory_source","directory_state","association_state","address_text_agrees","city_text_agrees","zip5_agrees"]
SCOPE=("Historical CMS Q3 2026 public Provider of Services registry observations. Registry IDs are source-specific. "
       "Only exact same-state, same-type CCN candidates are reported for existing directory categories; "
       "CLIA laboratory identifiers remain separate. Raw date text is not an interpreted date. "
       "iQIES derived termination states follow the previously qualified release-specific parser. "
       "No current certification, operational, compliance or physical-property conclusion.")
MAX_SHARD=16*1024*1024
MAX_TOTAL=240*1024*1024
require,encode,digest,decode=common.require,common.encode,common.digest,common.decode

def key_ok(v):
    return isinstance(v,str) and re.fullmatch(r"[A-Z0-9]{6,12}",v) is not None and any(c.isdigit() for c in v)

def bucket(registry,key):
    require(registry in SOURCES and key_ok(key),"registry key domain")
    return registry+"-"+str(sum(map(ord,key))%128).zfill(3)

def token(v):
    if not v or v.casefold() in ("not available","not applicable","null","none","n/a","na"):return None
    return v if re.fullmatch(r"[A-Za-z0-9]{1,12}",v) else None

def date_text(v):
    if not v:return None
    if v.casefold() in ("not available","not applicable","null","none","n/a","na"):return v
    return v if len(v)<=35 and re.fullmatch(r"[0-9TtZz:/ .+\-]+",v) else None

def source_pins(root=ROOT):
    lock=decode((root/"research/snapshot_release_20261125.json").read_bytes())
    rows={x["key"]:x for x in lock["sources"] if x["family"]=="registry"}
    require(set(rows)==set(SOURCES),"registry source set")
    out={}
    for k,(h,n) in SOURCES.items():
        x=rows[k];meta=x["metadata"]
        require(x["sha256"]==h and x["stored_rows"]==n and x["release"]==PERIOD and meta["license"]=="https://www.usa.gov/government-works","registry source pin")
        out[k]={"name":meta["title"],"source_sha256":h,"source_rows":n,"period":PERIOD,"fields":FIELDS,
                "publisher_version_api":meta["api"],"license":meta["license"]}
    return out

def directory_pins():
    return common.directory_meta(DIRECTORIES)

def load_directory(root=ROOT):
    out={}
    for s,(release,count,h) in DIRECTORIES.items():
        raw=(root/"web/public-directory"/(s+".json")).read_bytes()
        require(digest(raw)==h,"directory checksum")
        d=decode(raw)
        require(d["source"]==s and d["release"]==release and d["row_count"]==count==len(d["records"]),"directory identity")
        for x in d["records"]:
            k=(s,x["ccn"])
            require(k not in out and re.fullmatch(r"[A-Z0-9]{6}",x["ccn"]) and re.fullmatch(r"[A-Z]{2}",x["state"]),"directory key")
            out[k]=x["state"]
    require(len(out)==48004,"directory count")
    return out

def safe_state(v):
    return v if re.fullmatch(r"[A-Z]{2}",v) else None

def check_item(registry,key,item,directory):
    require(key_ok(key) and set(item)=={"record","directory_candidates"},"source record contract")
    row=item["record"];pairs=item["directory_candidates"]
    require(type(row) is list and len(row)==len(FIELDS) and type(row[0]) is int and row[0]>=1,"row shape")
    require(row[1] is None or re.fullmatch(r"[A-Z]{2}",row[1]),"source state domain")
    require(all(x is None or isinstance(x,str) and token(x)==x for x in (row[2],row[3],row[6],row[7],row[9])),"structured code domain")
    require(all(x is None or isinstance(x,str) and date_text(x)==x for x in (row[4],row[5])),"date text domain")
    if registry=="iqies":
        require(row[8] in ("recognized","blank","unknown") and (row[7] is not None)==(row[8]=="recognized") and row[10] in ("reported_yes","reported_no","blank","unknown") and row[12] in ("reported","blank","unknown","not_available","ambiguous") and (row[11] is not None)==(row[12]=="reported"),"iQIES status domain")
        require(row[11] is None or re.fullmatch(r"\d{4}-\d{2}-\d{2}",row[11]),"iQIES date domain")
        if row[5] is not None:
            require(parsed_date(row[5],SOURCES["iqies"][0])==(row[11],row[12]),"iQIES date reconciliation")
    else:require(all(x is None for x in row[7:]),"non-iQIES status grain")
    require(type(pairs) is list and len({p[0] for p in pairs})==len(pairs),"candidate grain")
    for p in pairs:
        require(type(p) is list and len(p)==len(PAIR_FIELDS) and p[0] in SCOPES and SCOPES[p[0]][0]==registry and directory.get((p[0],key))==p[1] and p[2]=="same_state" and row[1]==p[1] and row[2] is not None and row[2].isdigit() and str(int(row[2]))==SCOPES[p[0]][1] and all(x is None or type(x) is int and x in (0,1) for x in p[3:]),"directory candidate semantics")
    return row,pairs

def expected_pairs(registry,key,row,directory):
    # At most seven source families; no scan of national directory per row.
    return sorted(s for s,(r,t) in SCOPES.items() if r==registry and row[2] is not None and row[2].isdigit() and str(int(row[2]))==t and row[1] is not None and directory.get((s,key))==row[1])

def project(db,directory):
    pins=source_pins();packs=defaultdict(dict);suppressed=Counter();counts=Counter()
    actual={(s,k):st for s,k,st in db.execute("SELECT dataset,ccn,state FROM facilities")}
    require(actual==directory,"archive directory parity")
    require(db.execute("SELECT count(*) FROM facility_registry_candidate").fetchone()[0]==47169,"archive candidate count")
    links=defaultdict(list)
    for s,ccn,r,n,assoc,a,c,z,fs,rs,typ,fa,ra,fc,rc,fz,rz in db.execute("""SELECT p.dataset,p.ccn,p.registry,p.row_number,p.candidate_state,p.address_text_agrees,p.city_text_agrees,p.zip5_agrees,f.state,c.state,c.provider_type,f.address,c.address,f.city,c.city,f.zip,c.zip
        FROM facility_registry_candidate p JOIN facilities f ON f.dataset=p.dataset AND f.ccn=p.ccn
        JOIN certification_records c ON c.registry=p.registry AND c.row_number=p.row_number WHERE p.ccn=c.provider_id"""):
        require(SCOPES[s][0]==r and assoc==match_state(fs,rs,typ,SCOPES[s][1])=="same_state" and (a,c,z)==(agreement(fa,ra),agreement(fc,rc),agreement(zip5(fz),zip5(rz))),"archive candidate parity")
        links[(r,n)].append([s,fs,assoc,a,c,z]);counts["pairs"]+=1
    require(counts["pairs"]==47169,"complete candidate parity")
    for registry,(h,n) in SOURCES.items():
        meta=db.execute("SELECT period,source_sha256,row_count,column_mapping FROM certification_releases WHERE registry=?",(registry,)).fetchone()
        require(meta and meta[:3]==(PERIOD,h,n),"archive registry metadata")
        cols=json.loads(meta[3]);require(cols.get("provider_id") and cols.get("state"),"archive field mapping")
        pins[registry]["field_mapping"]={k:cols.get(k) for k in ("provider_id","state","provider_type","subtype","certification_date","termination_date","status")}
        def safe(v,fn,field):
            value=fn(v)
            if v and value is None:suppressed[registry+":"+field]+=1
            return value
        seen=set()
        for v in db.execute("""SELECT c.row_number,c.provider_id,c.state,c.provider_type,c.subtype,c.certification_date,c.termination_date,c.status,
            i.termination_code,i.termination_value_state,i.federal_status_id,i.survey_compliance_value_state,i.termination_date,i.termination_date_state
            FROM certification_records c LEFT JOIN iqies_status_observations i ON i.registry=c.registry AND i.row_number=c.row_number WHERE c.registry=?""",(registry,)):
            ordinal,key,state,typ,sub,cert,term,status,*extra=v
            require(key_ok(key) and key not in seen,"registry source identifier domain");seen.add(key)
            row=[ordinal,safe(state,safe_state,"state"),safe(typ,token,"provider_type"),safe(sub,token,"subtype"),safe(cert,date_text,"certification_date"),safe(term,date_text,"termination_date"),safe(status,token,"status"),*extra]
            if registry=="iqies":row[9]=safe(row[9] or "",token,"iqies_federal_status_id")
            item={"record":row,"directory_candidates":sorted(links.get((registry,ordinal),[]))}
            check_item(registry,key,item,directory)
            require(sorted(p[0] for p in item["directory_candidates"])==expected_pairs(registry,key,row,directory),"complete source candidate association")
            packs[bucket(registry,key)][key]=item;counts[registry]+=1
        require(counts[registry]==n and len(seen)==n,"registry source count")
    return dict(packs),pins,dict(sorted(suppressed.items()))

def write_candidate(output,packs,pins,suppressed):
    require(not output.exists() and not output.is_symlink(),"new candidate output")
    output.mkdir(mode=0o700);(output/"shards").mkdir(mode=0o700)
    m={"format_version":1,"scope":SCOPE,"sources":pins,"directories":directory_pins(),"pair_fields":PAIR_FIELDS,"suppressed_field_values":suppressed,"shards":{}}
    for name,records in sorted(packs.items()):
        r=name.split("-")[0]
        raw=encode({"format_version":1,"registry":r,"source_sha256":SOURCES[r][0],"bucket":name,"records":records})
        require(0<len(raw)<=MAX_SHARD,"shard byte cap")
        (output/"shards"/(name+".json")).write_bytes(raw)
        m["shards"][name]={"bytes":len(raw),"sha256":digest(raw),"records":len(records)}
    (output/"manifest.json").write_bytes(encode(m))

def verify_candidate(output,directory):
    require(output.is_dir() and not output.is_symlink() and {x.name for x in output.iterdir()}=={"manifest.json","shards"},"output paths")
    mp=output/"manifest.json";sd=output/"shards";raw=mp.read_bytes();m=decode(raw)
    require(mp.is_file() and not mp.is_symlink() and len(raw)<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"manifest paths")
    require(set(m)=={"format_version","scope","sources","directories","pair_fields","suppressed_field_values","shards"} and m["format_version"]==1 and m["scope"]==SCOPE and m["directories"]==directory_pins() and m["pair_fields"]==PAIR_FIELDS,"manifest contract")
    expected=source_pins()
    require(set(m["sources"])==set(expected),"source set")
    for r,p in expected.items():
        x=m["sources"][r]
        require({k:v for k,v in x.items() if k!="field_mapping"}==p,"source metadata")
        require(set(x["field_mapping"])=={"provider_id","state","provider_type","subtype","certification_date","termination_date","status"} and all(v is None or isinstance(v,str) and re.fullmatch(r"[A-Za-z0-9_]{1,64}",v) for v in x["field_mapping"].values()),"field map")
    require(isinstance(m["suppressed_field_values"],dict) and all(re.fullmatch(r"(?:qies|iqies|clia):(?:state|provider_type|subtype|certification_date|termination_date|status|iqies_federal_status_id)",k) and type(v) is int and 0<v<=SOURCES[k.split(":")[0]][1] for k,v in m["suppressed_field_values"].items()),"suppression report")
    require({p.name for p in sd.iterdir()}=={k+".json" for k in m["shards"]},"file set")
    seen=defaultdict(set);ords=defaultdict(set);pairs=Counter();status=Counter();total=0
    for name,pin in m["shards"].items():
        require(re.fullmatch(r"(?:qies|iqies|clia)-(?:0[0-9]{2}|1[01][0-9]|12[0-7])",name),"bucket name")
        path=sd/(name+".json")
        require(path.is_file() and not path.is_symlink() and set(pin)=={"bytes","sha256","records"} and type(pin["bytes"]) is int and 0<pin["bytes"]<=MAX_SHARD and path.stat().st_size==pin["bytes"],"shard size")
        b=path.read_bytes();total+=len(b);require(digest(b)==pin["sha256"],"shard checksum")
        j=decode(b);r=name.split("-")[0]
        require(set(j)=={"format_version","registry","source_sha256","bucket","records"} and j["format_version"]==1 and j["registry"]==r and j["source_sha256"]==SOURCES[r][0] and j["bucket"]==name and len(j["records"])==pin["records"],"shard contract")
        for k,item in j["records"].items():
            row,links=check_item(r,k,item,directory)
            require(bucket(r,k)==name and k not in seen[r] and row[0] not in ords[r],"source uniqueness");seen[r].add(k);ords[r].add(row[0])
            require(sorted(p[0] for p in links)==expected_pairs(r,k,row,directory),"candidate association completeness")
            for p in links:pairs[p[0]]+=1
            if r=="iqies":status[row[12]]+=1
    require(all(len(seen[r])==n and ords[r]==set(range(1,n+1)) for r,(_,n) in SOURCES.items()) and sum(pairs.values())==47169 and total<=MAX_TOTAL,"source population")
    require(status=={"reported":15803,"ambiguous":9765,"not_available":74766},"iQIES date state totals")
    return {"status":"PASS","manifest_sha256":digest(raw),"shards":len(m["shards"]),"bytes":total,"source_rows":sum(len(v) for v in seen.values()),
            "registry_counts":{r:len(v) for r,v in seen.items()},"directory_candidate_pairs":dict(pairs),"iqies_termination_date_states":dict(status),"suppressed_field_values":m["suppressed_field_values"],
            "publisher_downloads":0,"azure_writes":0,"public_app_deployed":False,"canonical_properties_confirmed":0}

def restore_build(output,receipt):
    require(not output.exists() and not receipt.exists() and not output.is_symlink() and not receipt.is_symlink() and not output.resolve().is_relative_to(ROOT) and not receipt.resolve().is_relative_to(ROOT),"output safety")
    directory=load_directory()
    history.archive.run_key(os.environ);os.umask(0o077);store=history.inventory.ReadOnlyAzure(os.environ)
    try:
        national=history.ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="cms-registry-candidate-") as tmp:
            base,_=history.ext.restore_national(store,national,Path(tmp)/"national")
            require(history.sha(base)==history.BASE_SHA,"national checksum")
            with closing(history.readonly(base)) as db:packs,pins,suppressed=project(db,directory)
            write_candidate(output,packs,pins,suppressed);del packs
            result=verify_candidate(output,directory)
            require(history.sha(base)==history.BASE_SHA,"national checksum after projection")
            history.ext.unchanged(store,national)
            result.update({"national_database_sha256":history.BASE_SHA,"national_receipt_sha256":national["receipt_sha256"]})
    finally:store.close()
    with receipt.open("xb") as out:out.write(encode(result))
    print("CMS_CERTIFICATION_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build-candidate",type=Path);mode.add_argument("--verify-candidate",type=Path);parser.add_argument("--receipt",type=Path);args=parser.parse_args()
    try:
        if args.build_candidate:
            require(args.receipt is not None,"receipt required");restore_build(args.build_candidate,args.receipt)
        else:print("CMS_CERTIFICATION_CANDIDATE_RECHECK",json.dumps(verify_candidate(args.verify_candidate,load_directory()),sort_keys=True),flush=True)
    except ValueError as e:
        known={"archive directory parity","archive candidate count","archive candidate parity","complete candidate parity","archive registry metadata","archive field mapping","registry source identifier domain","directory candidate semantics","complete source candidate association","iQIES status domain","iQIES date domain","iQIES date reconciliation","registry source count","source population","iQIES date state totals","field map","shard byte cap","manifest contract"}
        parser.exit(1,"CMS certification candidate failed: "+(str(e) if str(e) in known else "qualification contract")+". No source values emitted.\n")
    except Exception:parser.exit(1,"CMS certification candidate failed; no source values emitted.\n")

if __name__=="__main__":main()
