"""Build and independently verify two restricted-field-safe CMS factual candidates.

Restore the exact existing private source editions. Never emit ASC NPI or CMS
update narrative values. No publisher access, archive writes, or public promotion.
Candidate publication remains separately gated by immutable delivery and live QA.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime
import hashlib
import heapq
import json
import os
from pathlib import Path
import re
import sqlite3
import tempfile
from urllib.parse import urlsplit

import azure_national_archive as a
from build_combined import require, sha
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts import qualify_cms_hospital_held_fields as held
from scripts import regulatory_blob_delivery as delivery
from scripts.build_cms_hospital_reference_hcahps_candidate import Shard, encode_shard

ROOT = Path(__file__).resolve().parents[1]
PROFILE_PIN = ROOT / "research/cms_hospital_held_field_profile_receipts_20261203.json"
FAMILIES = {"asc":(held.ASC, "NPI"), "updates":(held.UPDATES, "Data Last Updated Details")}
MAX_SHARD = 8 * 1024 * 1024
MAX_TOTAL = 64 * 1024 * 1024
SCOPE = ("Exact public-source factual projection from independently verified private CMS archive. "
         "Restricted source field excluded; no inference of NPI, organization, property, hospital "
         "identity, current compliance or individual patient evidence. Publisher update entries "
         "are source metadata, not facility events. No public promotion.")

def proof(family):
    which, withheld = FAMILIES[family]
    p = held.pins()[which]
    evidence = json.loads(PROFILE_PIN.read_bytes())
    require(evidence["format_version"] == 1 and evidence["status"] == "PASS"
            and evidence["source_run"] == 47101393284
            and evidence["artifact_zip_sha256_independently_verified"] is True,
            "held profile proof")
    e = evidence["profiles"][which]
    require(e["status"] == "PASS" and e["hold_lifted"] is False
            and e["public_promotion"] is False and e["azure_writes"] == 0
            and e["publisher_downloads"] == 0 and e["source_sha256"] == p["source"]
            and e["projection_sha256"] == p["db"] and e["literal_sha256"] == p["literal"]
            and e["profile"]["rows"] == p["rows"], "exact source profile lineage")
    if family == "asc":
        require(e["profile"]["npi_states"]["valid_checksum_single"] == p["rows"]
                and e["profile"]["association_states"] == p["association_states"],
                "ASC held identifier and association evidence")
    else:
        require(e["profile"]["shape_markers"] == {k:0 for k in sorted(held.PATTERNS)},
                "update narrative structural screening")
    fields = h.scope(which)[2]
    require(fields.count(withheld) == 1 and h.phone_index(which) is None,
            "explicit source field allowlist")
    return p

def public_fields(family):
    which, withheld = FAMILIES[family]
    return [x for x in h.inventory(which) if x["field"] != withheld]

def metadata(family, p):
    which, withheld = FAMILIES[family]
    _, ident, fields, _, grain = h.scope(which)
    return {"dataset_id":ident, "source_sha256":p["source"], "edition":h.RELEASE,
            "source_url":"https://data.cms.gov/provider-data/dataset/"+ident,
            "grain":grain, "fields":[{k:f[k] for k in ("ordinal","field","grain","type","unit","definition_basis","measurement_period","missingness","dictionary")} for f in public_fields(family)],
            "withheld_fields":[withheld],
            "withheld_reason":"Private source NPI; organization/site identity not qualified" if family=="asc" else "Free-text publisher narrative remains held; structural screening is not publication qualification"}

def date_literal(value):
    # Preserve the literal; recognize only calendar/date-time shapes, no inferred periods.
    formats = ("%d-%b-%y","%d-%b-%Y","%Y-%m-%d","%m/%d/%Y","%m/%d/%y",
               "%Y-%m-%dT%H:%M:%S","%Y-%m-%d %H:%M:%S","%m/%d/%Y %H:%M:%S",
               "%m/%d/%Y %I:%M:%S %p","%B %d, %Y","%b %d, %Y",
               "%Y-%m-%dT%H:%M:%S%z","%Y-%m-%dT%H:%M:%S.%f%z","%Y-%m-%dT%H:%M:%S.%f")
    if not 0 < len(value) <= 64:
        return False
    for fmt in formats:
        try:
            datetime.strptime(value.strip(),fmt)
            return True
        except ValueError:
            pass
    return False

def update_guard(values):
    location, filename, date = values
    if location.strip():
        p = urlsplit(location)
        require(p.scheme in ("http","https") and p.hostname=="data.cms.gov"
                and p.port in (None,80,443) and not p.username and not p.password
                and not p.query and not p.fragment and p.path.startswith("/provider-data")
                and re.fullmatch(r"[A-Za-z0-9._~/%-]+",p.path) is not None
                and ".." not in p.path, "update_location_contract")
    require(0 < len(filename) <= 240 and filename.strip()
            and all(c.isalnum() or c in " ._()-&,/[]+" for c in filename)
            and ".." not in filename and not any(re.search(pattern,filename) for pattern in held.PATTERNS.values()),
            "update_filename_contract")
    require(date_literal(date), "update_date_contract")

def expand(family, values):
    which, withheld = FAMILIES[family]
    fields = h.scope(which)[2]
    require(len(values) == len(fields)-1 and all(type(v) is str and len(v)<=4096
            and all(c.isprintable() or c in "\t\r\n" for c in v) for v in values), "public literal schema")
    if family == "updates":
        update_guard(values)
    ix = fields.index(withheld)
    return values[:ix]+[""]+values[ix:]

def routing(family, values):
    which, _ = FAMILIES[family]
    v = expand(family, values)
    ccn, state, status = h.association(which, v, set())
    if family == "updates":
        require(status == "not_provider_grain", "update grain")
        return "all", (ccn,state,status)
    require(status in ("asc_directory_not_qualified","unqualified_reported_key"),"ASC source association")
    reported = v[h.scope(which)[2].index("State")].strip().upper()
    return ("unmatched-"+reported if re.fullmatch(r"[A-Z]{2}",reported) else "unmatched-unqualified"),(ccn,state,status)

def project_row(family, row):
    which, withheld = FAMILIES[family]
    v = h.validate_row(which,row,set())
    ix = h.scope(which)[2].index(withheld)
    vals = v[:ix]+v[ix+1:]
    if family == "asc":
        # Never allow the private NPI to reappear in another projected field.
        private = v[ix].strip()
        require(not private or all(private not in value for value in vals),"held_identifier_duplicate")
    group, association = routing(family, vals)
    require(association == tuple(row[3:]),"exact private/public association parity")
    return row[0],vals,group

class PublicReconciliation:
    def __init__(self,family):
        self.family=family
        self.fields=[f["field"] for f in public_fields(family)]
        self.n=0
        self.digest=hashlib.sha256()
        self.associations=Counter()
        self.states=[Counter() for _ in self.fields]
        self.keys=set()
    def add(self, ordinal, values):
        self.n += 1
        require(ordinal == self.n,"exact public ordinal sequence")
        group,(ccn,state,status)=routing(self.family,values)
        self.digest.update((h.canonical([ordinal,values])+"\n").encode("ascii"))
        self.associations[status]+=1
        if ccn is not None:self.keys.add((ccn,state))
        for c,k,v in zip(self.states,self.fields,values):
            c[h.numeric_state(k,v)]+=1
        return group
    def result(self,p):
        require(self.n==p["rows"] and dict(self.associations)==p["association_states"]
                and len(self.keys)==p["reported_provider_keys"], "source population and association reconciliation")
        return {"rows":self.n,"public_fields":len(self.fields),"public_projection_sha256":self.digest.hexdigest(),
                "association_states":dict(self.associations),"distinct_reported_provider_keys":len(self.keys),
                "field_value_states":{f:dict(c) for f,c in zip(self.fields,self.states)}}

def reverse(family, shard, group):
    dictionary, rows = shard["dictionary"],shard["rows"]
    require(type(dictionary) is list and all(type(v) is str for v in dictionary)
            and len(set(dictionary))==len(dictionary) and type(rows) is list and rows, "compact dictionary")
    n=len(public_fields(family));used=set();prior=0
    for row in rows:
        require(type(row) is list and len(row)==n+1 and type(row[0]) is int and row[0]>prior
                and all(type(i) is int and 0<=i<len(dictionary) for i in row[1:]), "compact public row")
        prior=row[0];used.update(row[1:])
        v=[dictionary[i] for i in row[1:]]
        require(routing(family,v)[0]==group,"public shard group")
        yield row[0],v
    require(len(used)==len(dictionary),"unused literal")

def verify_pack(family, root, p):
    which,_=FAMILIES[family]
    require(root.is_dir() and not root.is_symlink() and {v.name for v in root.iterdir()}=={"manifest.json","shards"},"pack boundary")
    mp=root/"manifest.json";sd=root/"shards"
    require(mp.is_file() and not mp.is_symlink() and 0<mp.stat().st_size<=1024*1024
            and sd.is_dir() and not sd.is_symlink(),"manifest path")
    m=delivery.decode(mp.read_bytes())
    require(set(m)=={"format_version","scope","sources","shards","summary"} and m["format_version"]==1
            and m["scope"]==SCOPE and m["sources"]=={which:metadata(family,p)}
            and set(m["summary"])=={which} and type(m["shards"]) is dict
            and {v.name for v in sd.iterdir()}=={v+".json" for v in m["shards"]},"manifest contract")
    streams=[];total=0
    for name,item in sorted(m["shards"].items()):
        require(set(item)=={"bytes","sha256","rows","dataset","group"} and item["dataset"]==which
                and name==which+"-"+item["group"] and re.fullmatch(r"catalog-(?:asc-quality-facility|data-updates)-(?:all|unmatched-(?:[A-Z]{2}|unqualified))",name)
                and type(item["bytes"]) is int and 0<item["bytes"]<=MAX_SHARD,"shard metadata")
        path=sd/(name+".json")
        require(path.is_file() and not path.is_symlink() and path.stat().st_size==item["bytes"] and sha(path)==item["sha256"],"shard digest")
        d=delivery.decode(path.read_bytes())
        require(set(d)=={"format_version","dataset","group","source_sha256","dictionary","rows"}
                and d["format_version"]==1 and d["dataset"]==which and d["group"]==item["group"]
                and d["source_sha256"]==p["source"] and len(d["rows"])==item["rows"],"shard contract")
        streams.append(reverse(family,d,item["group"]));total+=item["bytes"]
    require(streams and total<=MAX_TOTAL,"total projection bound")
    recon=PublicReconciliation(family)
    for ordinal,v in heapq.merge(*streams,key=lambda x:x[0]):recon.add(ordinal,v)
    result=recon.result(p)
    require(m["summary"]=={which:result},"public literal digest parity")
    return {"status":"PASS","dataset":which,"source_sha256":p["source"],"private_literal_sha256":p["literal"],
            "manifest_sha256":sha(mp),"public_projection_sha256":result["public_projection_sha256"],
            "source_rows":p["rows"],"source_fields":p["columns"],"public_fields":result["public_fields"],
            "withheld_fields":metadata(family,p)["withheld_fields"],"shards":len(m["shards"]),"shard_bytes":total,
            "summary":result,"publisher_downloads":0,"azure_writes":0,"public_promotion":False}

def build(family,store,national,out,p):
    which,_=FAMILIES[family]
    require(not out.exists() and not out.is_symlink(),"fresh isolated projection")
    out.mkdir(mode=0o700);(out/"shards").mkdir(mode=0o700)
    m={"format_version":1,"scope":SCOPE,"sources":{which:metadata(family,p)},"shards":{},"summary":{}}
    with tempfile.TemporaryDirectory(prefix="cms-held-factual-") as td:
        root=Path(td)
        rec=h.restore(store,national,which,p["source"],root,set())
        require(rec["summary"]["projected_rows_sha256"]==p["literal"]
                and {f["path"]:f["sha256"] for f in rec["files"]}=={"projection.sqlite3":p["db"],"audit.json":p["audit"]},"exact private restore")
        recon=PublicReconciliation(family);groups={}
        with closing(sqlite3.connect((root/"restored.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
            for row in h.table_read(db):
                ordinal,values,group=project_row(family,row)
                require(recon.add(ordinal,values)==group,"group reconciliation")
                groups.setdefault(group,Shard()).add(ordinal,values)
        require(sha(root/"restored.sqlite3")==p["db"],"private archive unchanged")
        m["summary"][which]=recon.result(p)
        for group,shard in sorted(groups.items()):
            name=which+"-"+group;path=out/"shards"/(name+".json")
            raw=encode_shard(shard.data(which,group,p["source"]))
            require(0<len(raw)<=MAX_SHARD,"shard bound")
            path.write_bytes(raw)
            m["shards"][name]={"bytes":len(raw),"sha256":sha(path),"rows":len(shard.rows),"dataset":which,"group":group}
    (out/"manifest.json").write_bytes(a.encode(m))
    result=verify_pack(family,out,p)
    require(result["public_projection_sha256"]==m["summary"][which]["public_projection_sha256"],"archive-to-candidate digest")
    return result

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--family",choices=tuple(FAMILIES),required=True)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--build",type=Path);g.add_argument("--verify",type=Path)
    p.add_argument("--receipt",type=Path,required=True);args=p.parse_args()
    try:
        require(not args.receipt.exists() and not args.receipt.resolve().is_relative_to(ROOT),"fresh external receipt")
        pin=proof(args.family)
        if args.verify:
            result=verify_pack(args.family,args.verify,pin)
        else:
            require(not args.build.resolve().is_relative_to(ROOT),"isolated candidate output")
            a.run_key(os.environ);os.umask(0o077);store=h.storage.SourceAzure(os.environ)
            try:
                store.private();national=h.storage.national_manifest(store)
                result=build(args.family,store,national,args.build,pin)
                h.ext.unchanged(store,national)
            finally:store.close()
        with args.receipt.open("xb") as f:f.write(a.encode(result))
        print("CMS_HELD_FACTUAL_CANDIDATE",json.dumps(result,sort_keys=True),flush=True)
    except Exception as error:
        import traceback
        locations=[{"function":f.name,"line":f.lineno,"file":Path(f.filename).name} for f in traceback.extract_tb(error.__traceback__)[-8:]]
        p.exit(1,"CMS held factual candidate stopped; "+json.dumps({"type":type(error).__name__,"locations":locations},sort_keys=True)+"; no source values emitted.\n")

if __name__=="__main__":main()
