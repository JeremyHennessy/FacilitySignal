"""Refresh Minnesota aggregates and private institutional candidates from ONE edition.

Run only on changed publisher metadata; an unchanged transport header is not
a content digest. Existing archived bytes/receipts never overwritten.
"""
import argparse,hashlib,io,json,os,re,tempfile,zipfile
from contextlib import closing,contextmanager
from datetime import datetime,timezone
from pathlib import Path

import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import archive_state_equipment_directory as source
from scripts import archive_mn_institutional_equipment as institutional
from scripts import archive_epa_frs_institutional as frs
from scripts import archive_environment_state as env
from scripts import audit_azure_archive_inventory as inv
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts.weekly_archive_monitor import metadata_change_evidence

FIELDS=("etag","last_modified","bytes")
PINS={
    "mn-boiler":("a9b6054c1b19e65931135cb3a72a8c3e6829ba36e7cfa10a070040cb6e0b6b49",
                 "09e9c4929103c3d7ef886afc7e418b3f1d87e0d38b76dd67a5ef328def39f6e9"),
    "mn-elevator":("81014bada07b0ebcf841b83a571d1cbdaf33d74beea859a748b9bd5b81b21aff",
                   "a2370372edea7b31d7aa53913330da130d3e3e4ebd54b737cf2a1911668b09ab"),
}
def choose(old,now):
    evidence=[metadata_change_evidence(x,now,FIELDS) for x in old]
    return any(x["state"]=="new_version_review" for x in evidence),evidence

def stable(before,actual,after,url):
    require(actual["url"]==actual["final_url"]==url,"MN refresh source identity")
    require(before==after and bool(before.get("etag") or before.get("last_modified")),
            "MN refresh source validators")
    require(all(before[k]==actual[k] for k in ("etag","last_modified")) and
            before.get("bytes") in (None,actual["bytes"]),"MN refresh edition changed")

@contextmanager
def csv_source(kind,path):
    scope=source.SCOPES[kind]
    if scope["zip"]:
        with zipfile.ZipFile(path) as z:
            ms=[m for m in z.infolist() if not m.is_dir()]
            require(len(ms)==1 and 0<ms[0].file_size<=source.MAX_BYTES and
                    re.fullmatch(r"BPV_SNAP_[0-9]{2}_[0-9]{2}_[0-9]{4}\.csv",Path(ms[0].filename).name,re.I)
                    and not ms[0].flag_bits&1,"MN refresh ZIP member contract")
            m=ms[0]
            with z.open(m) as raw,io.TextIOWrapper(raw,encoding="cp1252",errors="strict",newline="") as f:
                yield f,{"name":Path(m.filename).name,"crc32":format(m.CRC,"08x"),"bytes":m.file_size}
    else:
        with path.open(encoding="cp1252",errors="strict",newline="") as f:yield f,None

def build(kind,path,root,index):
    scope=source.SCOPES[kind]
    agg=root/"aggregate";cand=root/"institutional"
    agg.mkdir();cand.mkdir()
    with csv_source(kind,path) as (f,member):
        a=source.mn_project(f,scope)
    if member:a["member"]=member
    with csv_source(kind,path) as (f,member2):
        rows,pairs,screen=institutional.scan(kind,f,index)
    require(member==member2 and a["source_rows_screened"]==screen["input_rows"] and
            a["field_nonblank_counts"]==screen["source_nonblank_field_counts"] and
            a["date_value_states"]==screen["source_date_states"],"MN refresh same-edition projection parity")
    if member:screen["member"]=member
    ap=agg/"projection.sqlite3";cp=cand/"projection.sqlite3"
    env.write_aggregate(ap,a)
    c={**institutional.project(kind,rows,pairs,cp),**screen}
    return ((ap,a),(cp,c))

def pinned(store,national,ledger,kind):
    keys=(source.SCOPES[kind]["key"],institutional.KEYS[kind])
    results=[]
    for key,digest in zip(keys,PINS[kind]):
        pins=[p for p in ledger["receipts"] if p["key"]==key and p["source_sha256"]==digest]
        require(len(pins)==1,"MN refresh predecessor pin")
        rec,_,_=ext.read_small(store,storage.prefix_for(key,digest)+"/complete.json")
        inv.source_matches(rec,pins[0],national)
        results.append(rec)
    return results

def publish_recover(store,national,key,meta,path,summary,kind):
    prior=storage.existing(store,key,meta["sha256"]);created=prior is None
    if prior:
        require(prior["summary"]==summary,"MN refresh prior summary mismatch")
        if key==institutional.KEYS[kind]:
            require(prior["publisher"]["identity"]==meta["identity"],"MN refresh prior identity mismatch")
    else:
        audit={"publisher":meta,"summary":summary,"projection_sha256":sha(path),
               "projection_bytes":path.stat().st_size,"reuse_review":"pending","public_promotion":False}
        prior=storage.publish(store,key,meta,path,audit,path.parent,national)
    target=path.parent/"restored";target.mkdir(mode=0o700)
    for f in prior["files"]:
        ext.fetch_verified(store,prior["payload_prefix"]+"/"+f["path"],f,target/f["path"])
    dbpath=target/"projection.sqlite3"
    audit=json.loads((target/"audit.json").read_text())
    require(audit["publisher"]==prior["publisher"] and audit["summary"]==summary and
            audit["projection_sha256"]==sha(dbpath),"MN refresh independent receipt")
    if key==institutional.KEYS[kind]:
        n=institutional.recover(kind,dbpath,summary)
        restore={"restored_rows":n,"restored_candidate_pairs":summary["candidate_pair_rows"]}
    else:
        with closing(readonly(dbpath)) as db:
            check_integrity(db)
            rows=db.execute("SELECT id,summary_json FROM aggregate_evidence").fetchall()
            require(len(rows)==1 and rows[0][0]==1 and json.loads(rows[0][1])==summary,
                    "MN refresh aggregate recovery")
        restore={"restored_aggregate_rows":1,"source_rows_screened":summary["source_rows_screened"]}
    ext.unchanged(store,national)
    return {"archive_created":created,"receipt":prior,"independent_restore":{"status":"PASS",
            "checksum_files":2,"sqlite_integrity":"passed","public_promotion":False,**restore}}

def run(store,national,root,kind,ledger):
    inv.totals(ledger)
    old=pinned(store,national,ledger,kind)
    scope=source.SCOPES[kind];url=scope["url"]
    previous=[old[0]["publisher"],old[1]["publisher"]["source"]]
    require(all(x["url"]==url for x in previous),"MN refresh predecessor URL")
    before=source.head(url);needed,evidence=choose(previous,before)
    if not needed:
        ext.unchanged(store,national)
        return {"status":"NO_ACQUISITION","source":kind,"publisher_downloads":0,
                "metadata_evidence":evidence,"public_promotion":False}
    raw=root/"source.download";meta=source.download(url,raw)
    stable(before,meta,source.head(url),url)
    require(sha(raw)==meta["sha256"],"MN refresh raw digest")
    index,pins,_=frs.load_directory()
    index={k:tuple(v) for k,v in index.items() if k[3]=="MN"}
    projections=build(kind,raw,root,index)
    stable(before,meta,source.head(url),url)
    require(sha(raw)==meta["sha256"],"MN refresh raw mutated")
    raw.unlink()
    identity={"source":kind,"raw_sha256":meta["sha256"],"directory_pins":pins,"projector_version":1}
    digest=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    candidate={"kind":"minnesota_institutional_equipment_projection","identity":identity,"sha256":digest,
               "source":meta,"retrieved_at":datetime.now(timezone.utc).isoformat()}
    result=[]
    for key,pub,(path,summary) in zip((scope["key"],institutional.KEYS[kind]),(meta,candidate),projections):
        result.append(publish_recover(store,national,key,pub,path,summary,kind))
    ext.unchanged(store,national)
    return {"status":"PASS","source":kind,"publisher_downloads":1,"raw_source_sha256":meta["sha256"],
            "metadata_evidence":evidence,"same_edition_projection_parity":True,"results":result,
            "public_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",choices=PINS,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"MN refresh output exists")
    os.umask(0o077);archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="mn-edition-refresh-") as d:
            result=run(store,national,Path(d),a.source,json.loads(inv.LEDGER.read_text()))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_MN_SHARED_EDITION_REFRESH",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        print("FACILITYSIGNAL_MN_SHARED_EDITION_FAILED",json.dumps({"source":a.source,"type":type(e).__name__,
              "http_status":getattr(e,"code",None),"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("MN refresh ") else None}),flush=True)
        raise SystemExit(1) from None
    finally:store.close()
if __name__=="__main__":main()
