"""Build the first hospital general-information native factual candidate from verified private Blob.

No publisher download, source rewrite, direct serving, telephone literal, risk score,
or public promotion. The public candidate contains exact institutional source values,
not individual survey responses. Existing source holds and missing states are retained.
"""
import argparse
from collections import defaultdict
import hashlib,json,os
from pathlib import Path
import re,tempfile
import azure_national_archive as a
from build_combined import require,sha
from scripts import archive_cms_hospital_general as h, regulatory_blob_delivery as delivery

ROOT=Path(__file__).resolve().parents[1]
PROOF=ROOT/"research/cms_hospital_completeness_register_20261202.json"
PUBLIC_ORDINALS=tuple(i for i in range(1,39) if i!=8)
SCOPE="CMS Hospital General Information, source edition 2026-11-12; source-reported institutional information and official aggregate quality context only. Not real-time operation, a property match, individual patient experience, infrastructure risk or compliance. Footnote codes are literal until the edition crosswalk is qualified. Missing values remain distinct. Telephone literals and presence are not in candidate files."
MAX_SHARD=4*1024*1024

def proof():
    p=delivery.decode(PROOF.read_bytes())["hospital_general_archive"]
    require(p["key"]==h.KEY and p["source_sha256"]==h.DIGEST and p["status"]=="COMPLETE" and p["public_promotion"] is False and p["sha256_readback"] is True and p["independent_sqlite_reconciliation"] is True and p["exact_receipt_equality"] is True and p["source_rows"]==p["observations"]==p["exact_directory_source_keys"]==h.COUNT and p["unmatched_source_keys"]==0 and p["source_columns"]==38 and p["exact_literal_columns"]==37 and p["restricted_presence_columns"]==1 and p["phone_nonblank"]==h.COUNT and p["publisher_downloads_readback"]==0,"independent archive pin")
    return p

def metadata(fields):
    return {"source_id":"FS-006","catalog_id":"xubh-q36u","source_key":h.KEY,"source_sha256":h.DIGEST,"release":h.RELEASE,"directory_sha256":h.DIRECTORY_SHA,
            "source_url":"https://data.cms.gov/provider-data/dataset/xubh-q36u",
            "methodology_url":"https://data.cms.gov/provider-data/topics/hospitals/overall-hospital-quality-star-rating",
            "footnote_url":"https://data.cms.gov/provider-data/dataset/y9us-9xdf",
            "measure_dates_url":"https://data.cms.gov/provider-data/dataset/4j6d-yzce",
            "fields":[{k:fields[i-1][k] for k in ("ordinal","field","meaning","unit","kind")} for i in PUBLIC_ORDINALS],
            "source_use_scope":SCOPE}

def project(rows):
    groups=defaultdict(list)
    for o,c,s,v,p in rows:
        require(type(p) is bool and p and len(v)==38 and v[7] is None,"archive phone restriction")
        groups[s].append([o,c,s,[v[i-1] for i in PUBLIC_ORDINALS]])
    return dict(groups)

def reconstruct(groups):
    out=[]
    for state,rows in groups.items():
        require(re.fullmatch(r"[A-Z]{2}",state) is not None and isinstance(rows,list) and rows,"state shard")
        for row in rows:
            require(type(row) is list and len(row)==4 and type(row[0]) is int and isinstance(row[1],str) and row[2]==state and type(row[3]) is list and len(row[3])==37 and all(isinstance(x,str) for x in row[3]),"row contract")
            v=row[3][:];v.insert(7,None)
            out.append((row[0],row[1],row[2],v,True))
    return sorted(out,key=lambda x:x[0])

def reconcile(groups,fields,directory,p):
    rows=reconstruct(groups)
    summary=h.summarize(rows,fields,directory)
    for k in ("source_columns","exact_literal_columns","restricted_presence_columns","exact_directory_source_keys","unmatched_source_keys","projected_rows_sha256","official_rating_literal_counts"):
        require(summary[k]==p[k],"source literal / provider parity")
    require(summary["stored_rows"]==p["source_rows"] and summary["telephone_literals_retained"]==summary["patient_records_retained"]==summary["confirmed_property_links"]==0,"scope")
    return {"source_rows":len(rows),"public_fields":37,"withheld_fields":["Telephone Number"],"source_literal_parity":True,"exact_directory_source_keys":p["exact_directory_source_keys"],"unmatched_source_keys":0,"official_rating_literal_counts":summary["official_rating_literal_counts"],"projected_rows_sha256":summary["projected_rows_sha256"],"footnotes":"literal codes; edition crosswalk not yet integrated","measurement_periods":"source edition; individual measure periods not established","public_promotion":False}

def write_pack(root,groups,fields,summary):
    require(not root.exists() and not root.is_symlink(),"fresh candidate")
    root.mkdir(mode=0o700);(root/"shards").mkdir(mode=0o700)
    m={"format_version":1,"source":metadata(fields),"scope":SCOPE,"summary":summary,"shards":{}}
    for state,rows in sorted(groups.items()):
        require(re.fullmatch(r"[A-Z]{2}",state) is not None,"state shard name")
        b=a.encode({"format_version":1,"source_sha256":h.DIGEST,"state":state,"rows":rows})
        require(0<len(b)<=MAX_SHARD,"shard bound")
        path=root/"shards"/(state+".json");path.write_bytes(b)
        m["shards"][state]={"bytes":len(b),"sha256":sha(path),"rows":len(rows)}
    (root/"manifest.json").write_bytes(a.encode(m))

def verify_pack(root,fields,directory,p):
    mp=root/"manifest.json";sd=root/"shards"
    require(root.is_dir() and not root.is_symlink() and {x.name for x in root.iterdir()}=={"manifest.json","shards"} and mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024 and sd.is_dir() and not sd.is_symlink(),"pack paths")
    m=delivery.decode(mp.read_bytes())
    require(set(m)=={"format_version","source","scope","summary","shards"} and m["format_version"]==1 and m["source"]==metadata(fields) and m["scope"]==SCOPE and type(m["shards"]) is dict and {x.name for x in sd.iterdir()}=={s+".json" for s in m["shards"]},"manifest contract")
    groups={};total=0
    for state,pin in m["shards"].items():
        require(re.fullmatch(r"[A-Z]{2}",state) is not None and set(pin)=={"bytes","sha256","rows"} and type(pin["bytes"]) is int and 0<pin["bytes"]<=MAX_SHARD,"shard pin")
        path=sd/(state+".json")
        require(path.is_file() and not path.is_symlink() and path.stat().st_size==pin["bytes"] and sha(path)==pin["sha256"],"shard bytes")
        data=delivery.decode(path.read_bytes())
        require(set(data)=={"format_version","source_sha256","state","rows"} and data["format_version"]==1 and data["source_sha256"]==h.DIGEST and data["state"]==state and len(data["rows"])==pin["rows"],"shard contents")
        groups[state]=data["rows"];total+=pin["bytes"]
    summary=reconcile(groups,fields,directory,p)
    require(summary==m["summary"] and total<=64*1024*1024,"candidate summary")
    return {"status":"PASS","manifest_sha256":sha(mp),"source_sha256":h.DIGEST,"source_rows":summary["source_rows"],"shards":len(groups),"shard_bytes":total,"summary":summary,"publisher_downloads":0,"azure_writes":0,"public_app_deployed":False}

def main():
    parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path)
    parser.add_argument("--receipt",type=Path);args=parser.parse_args();stage="preflight"
    try:
        p=proof();_,fields=h.pins();directory=json.loads((ROOT/h.DIRECTORY).read_bytes())
        if args.verify:
            require(args.receipt is None,"verify only")
            print("CMS_HOSPITAL_GENERAL_CANDIDATE_RECHECK",json.dumps(verify_pack(args.verify,fields,directory,p),sort_keys=True),flush=True);return
        require(args.receipt and not args.receipt.exists() and not args.build.exists() and not args.receipt.resolve().is_relative_to(ROOT) and not args.build.resolve().is_relative_to(ROOT),"isolated output")
        a.run_key(os.environ);os.umask(0o077);store=h.storage.SourceAzure(os.environ)
        try:
            national=h.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="hospital-general-native-candidate-") as d:
                root=Path(d);stage="private_archive_readback";rec=h.restore(store,national,root)
                require(all(rec[k]==p[k] for k in ("key","source_sha256","base_receipt_sha256","files","status","sha256_readback","public_promotion")) and rec["summary"]["projected_rows_sha256"]==p["projected_rows_sha256"],"exact receipt pins")
                stage="literal_candidate";groups=project(h.read_db(root/"restored.sqlite3",fields));summary=reconcile(groups,fields,directory,p)
                write_pack(args.build,groups,fields,summary);result=verify_pack(args.build,fields,directory,p)
                h.ext.unchanged(store,national)
        finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("CMS_HOSPITAL_GENERAL_CANDIDATE_BUILD",json.dumps(result,sort_keys=True),flush=True)
    except Exception:
        parser.exit(1,"Hospital General native factual candidate stopped at "+stage+"; no private values emitted.\n")

if __name__=="__main__":main()
