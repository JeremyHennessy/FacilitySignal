"""Refresh EPA aggregate and institutional projections from one verified raw edition.

Explicit predecessor versions and create-only archive. Reuse an independently
recoverable candidate if the raw source and directory pins are identical.
"""
import argparse,hashlib,json,os,tempfile
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path
import azure_national_archive as archive
from build_combined import require,sha,readonly,check_integrity
from scripts import archive_epa_frs_healthcare as frs_aggregate
from scripts import archive_epa_frs_institutional as frs
from scripts import archive_epa_program_coverage as bulk
from scripts import archive_epa_institutional_programs as programs
from scripts import archive_environment_state as env
from scripts import audit_azure_archive_inventory as inv
from scripts import azure_source_archive as storage,azure_verified_extension as ext
from scripts.weekly_archive_monitor import metadata_change_evidence

PINS={
    "frs":(frs_aggregate.KEY,"ba245b37de34bce4d6b2ca9a42e3342c928f330b436addd40d69436e43815f30",
           frs.KEY,"4032a0df5e24104f17c753cea1deaadd3088c6de93b92de669712551544e780e"),
    "rcra":(bulk.SCOPES["rcra"]["key"],"faba1c79e5c21486adfd7f9e046c3891ec2b86070d27f5517e1f620b4d6cad59",
            programs.KEYS["rcra"],"437bd6abb6f1a3893671bbd10ad62b40a4335642f1e65a720a97443dcd33bcc6"),
    "npdes":(bulk.SCOPES["npdes"]["key"],"a1d9d9b9ba2a43c6bc61a0dfe1079b04e4a9a43919d5a539a4a53f9fcd35b03e",
             programs.KEYS["npdes"],"164fb8cc0d3b771cfe6e10bc716141381079614525eb1c9840b816fe2fdc3335"),
}
FIELDS=("etag","last_modified","bytes")

def head(kind):
    return frs.head() if kind=="frs" else programs.head(bulk.SCOPES[kind])

def stable(before,meta,after):
    require(before==after and bool(before.get("etag") or before.get("last_modified")) and
            all(before[k]==meta[k] for k in ("etag","last_modified")) and before["bytes"] in (None,meta["bytes"]),
            "EPA refresh edition changed")

def pin(store,national,ledger,key,digest):
    hits=[x for x in ledger["receipts"] if x["key"]==key and x["source_sha256"]==digest]
    require(len(hits)==1,"EPA refresh predecessor pin")
    rec,_,_=ext.read_small(store,storage.prefix_for(key,digest)+"/complete.json")
    inv.source_matches(rec,hits[0],national)
    return rec

def identity(kind,raw,pins):
    if kind=="frs":
        return {"raw_sha256":raw,"directory_pins":pins,"projector_version":1,
                "scope":"source_native_registry_with_exact_institutional_candidates"}
    return {"program":kind,"raw_sha256":raw,"directory_pins":pins,"date_fields":programs.DATE_FIELDS[kind],"projector_version":1}

def parity(a,c):
    require(set(a["selected_members"])==set(c["source_rows"])==set(c["members"]),"EPA refresh selected table scope")
    for name,v in a["selected_members"].items():
        member=c["members"][name]
        rows=c["source_rows"][name]
        require(v["rows"]["screened"]==rows.get("screened",rows.get("input")) and
                v["uncompressed_bytes"]==member["bytes"] and v["zip_crc32"]==member["crc32"],
                "EPA refresh same-edition member parity")
    require(a["source_rows_screened"]==sum(x["rows"]["screened"] for x in a["selected_members"].values()),
            "EPA refresh source-row parity")
    require(a["site_or_system_rows_retained"]==0 and c["confirmed_property_links"]==c["confirmed_current_compliance"]==0,
            "EPA refresh projection boundary")

def build_candidate(kind,raw,index,dispositions,out):
    if kind=="frs":
        tables,screen=frs.scan(raw,index)
        return {**frs.project(tables,out),**screen,"directory_dispositions":dispositions}
    tables,screen=programs.scan(kind,raw,index)
    s={**programs.project(kind,tables,out),**screen,"directory_dispositions":dispositions}
    for table,n in s["selected_child_source_rows"].items():
        require(n==screen["source_rows"][table]["selected_program_source_rows"],"EPA refresh child count parity")
    return s

def archive_projection(store,national,key,meta,path,summary,prior=None):
    if prior is None:
        audit={"publisher":meta,"summary":summary,"projection_sha256":sha(path),
               "projection_bytes":path.stat().st_size,"reuse_review":"pending","public_promotion":False}
        prior=storage.publish(store,key,meta,path,audit,path.parent,national)
        created=True
    else:
        require(prior["summary"]==summary,"EPA refresh existing projection summary")
        created=False
    return prior,created

def recover(store,national,rec,root,kind,aggregate):
    root.mkdir(mode=0o700)
    for f in rec["files"]:
        ext.fetch_verified(store,rec["payload_prefix"]+"/"+f["path"],f,root/f["path"])
    path=root/"projection.sqlite3";audit=json.loads((root/"audit.json").read_text());s=rec["summary"]
    require(audit["publisher"]==rec["publisher"] and audit["summary"]==s and audit["projection_sha256"]==sha(path),
            "EPA refresh restored receipt")
    if aggregate:
        with closing(readonly(path)) as db:
            check_integrity(db);rows=db.execute("SELECT id,summary_json FROM aggregate_evidence").fetchall()
            require(len(rows)==1 and rows[0][0]==1 and json.loads(rows[0][1])==s,"EPA refresh aggregate restore")
        detail={"restored_aggregate_rows":1,"source_rows_screened":s["source_rows_screened"]}
    else:
        if kind=="frs":frs.recover(path,s)
        else:programs.recover(kind,path,s)
        detail={"restored_rows":s["stored_rows"],"restored_candidate_pairs":s["candidate_pair_rows"]}
    ext.unchanged(store,national)
    return {"status":"PASS","checksum_files":2,"sqlite_integrity":"passed","public_promotion":False,**detail}

def run(store,national,root,kind,ledger):
    inv.totals(ledger)
    ak,ah,ck,ch=PINS[kind]
    olda=pin(store,national,ledger,ak,ah);oldc=pin(store,national,ledger,ck,ch)
    old=[olda["publisher"],oldc["publisher"]["raw_source"]]
    url=frs_aggregate.URL if kind=="frs" else bulk.SCOPES[kind]["url"]
    require(all(x["url"]==url for x in old),"EPA refresh source URL")
    before=head(kind);evidence=[metadata_change_evidence(x,before,FIELDS) for x in old]
    if not any(x["state"]=="new_version_review" for x in evidence):
        ext.unchanged(store,national)
        return {"status":"NO_ACQUISITION","source":kind,"metadata_evidence":evidence,"publisher_downloads":0,"public_promotion":False}
    raw=root/"source.zip"
    meta=frs_aggregate.download(raw) if kind=="frs" else bulk.download(bulk.SCOPES[kind],raw)
    stable(before,meta,head(kind));require(sha(raw)==meta["sha256"],"EPA refresh raw digest")
    index,dp,dispositions=frs.load_directory();cid=identity(kind,meta["sha256"],dp)
    digest=hashlib.sha256(json.dumps(cid,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    # The same immutable candidate already exists for the November 28/29
    # edition in most lanes. Do not rescan it merely to create a duplicate.
    ca=storage.existing(store,ak,meta["sha256"]);cc=storage.existing(store,ck,digest)
    ap=root/"aggregate";cp=root/"institutional";ap.mkdir();cp.mkdir()
    adb=ap/"projection.sqlite3";cdb=cp/"projection.sqlite3"
    if ca:a=ca["summary"]
    else:
        scratch=root/"transient-key-index.sqlite3"
        a=frs_aggregate.qualify(raw,scratch) if kind=="frs" else bulk.qualify(kind,raw)
        if scratch.exists():scratch.unlink()
        env.write_aggregate(adb,a)
    if cc:
        require(cc["publisher"]["identity"]==cid,"EPA refresh candidate identity")
        c=cc["summary"]
    else:c=build_candidate(kind,raw,index,dispositions,cdb)
    parity(a,c)
    stable(before,meta,head(kind));require(sha(raw)==meta["sha256"],"EPA refresh source mutated");raw.unlink()
    cpub={"kind":"epa_frs_selected_registry_projection" if kind=="frs" else "epa_program_institutional_historical_projection",
          "sha256":digest,"identity":cid,"raw_source":meta,
          "documentation":frs_aggregate.DOC if kind=="frs" else bulk.SCOPES[kind]["doc"],
          "retrieved_at":datetime.now(timezone.utc).isoformat()}
    result=[]
    for key,pub,path,s,oldrec,aggregate in ((ak,meta,adb,a,ca,True),(ck,cpub,cdb,c,cc,False)):
        rec,created=archive_projection(store,national,key,pub,path,s,oldrec)
        restored=recover(store,national,rec,path.parent/"restored",kind,aggregate)
        result.append({"archive_created":created,"receipt":rec,"independent_restore":restored})
    return {"status":"PASS","source":kind,"metadata_evidence":evidence,"publisher_downloads":1,
            "raw_source_sha256":meta["sha256"],"same_edition_projection_parity":True,"results":result,"public_promotion":False}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",choices=PINS,required=True);p.add_argument("--receipt",type=Path,required=True);a=p.parse_args()
    require(not a.receipt.exists(),"EPA refresh receipt exists");os.umask(0o077)
    archive.run_key(os.environ);store=storage.SourceAzure(os.environ)
    try:
        national=ext.national_manifest(store)
        with tempfile.TemporaryDirectory(prefix="epa-shared-edition-") as d:
            result=run(store,national,Path(d),a.source,json.loads(inv.LEDGER.read_text()))
        with a.receipt.open("xb") as f:f.write(archive.encode(result))
        print("FACILITYSIGNAL_EPA_SHARED_EDITION_REFRESH",json.dumps(result,sort_keys=True),flush=True)
    except Exception as e:
        status=getattr(e,"code",None)
        print("FACILITYSIGNAL_EPA_SHARED_EDITION_FAILED",json.dumps({"source":a.source,"type":type(e).__name__,
            "http_status":status,"detail":str(e) if isinstance(e,ValueError) and str(e).startswith("EPA refresh ") else None}),flush=True)
        raise SystemExit(2 if status in {401,403,429} else 1) from None
    finally:store.close()
if __name__=="__main__":main()
