"""Independently verify exact FacilitySignal public water-history projection.
Inputs: exact reviewed policy, protected count-only review (no raw data), and optional sealed public Pages artifact.
"""
import argparse, collections, datetime, hashlib, io, json, pathlib, re, tarfile, zipfile
POLICY_SHA="fd48ee6abaa80752289e1a17afa3dc0a554ca465ed85f6441e00afd23032dbee"
COUNTS_SHA="3cadbfaf3a0be6e2b5080d0db4d58e75976f4860cc798a1dfd04cf9cf31313a8"
BASE="120834f729c2aafc58f529b3129912b4aa0218dc"
RUN="49629024395"
PREFIX="web/water-history/"

def sha(x): return hashlib.sha256(x).hexdigest()
def require(value,reason):
    if not value: raise ValueError(reason)
def enc(body):
    return (json.dumps(body, sort_keys=True, separators=(",", ":"))+"\n").encode()

def reconstruct(policy, receipt):
    require(receipt["public_promotion"] is False and receipt["monthly"]==policy["FS-184"]["months"], "protected readback scope")
    require(receipt["compared_fields"]==["source_row", *policy["FS-184"]["fields"][1:]], "reviewed fields")
    c=receipt["counts"]
    require(set(c["legionella_by_onset"])<=set(c["water_by_onset"]) and set(c["legionella_by_area"])<=set(c["area"]) and set(c["clinical_by_onset"])<=set(c["legionella_by_onset"]), "aggregate axes disagree")
    onset=[[year,water,c["legionella_by_onset"].get(year,0),c["clinical_by_onset"].get(year,0)] for year,water in sorted(c["water_by_onset"].items())]
    areas=[[area,water,c["legionella_by_area"].get(area,0)] for area,water in sorted(c["area"].items())]
    classes=[list(x) for x in sorted(c["etiology_status"].items())]
    require(all(w>=l>=s>=0 for _,w,l,s in onset) and all(w>=l>=0 for _,w,l in areas),"subset counts")
    require([sum(r[i] for r in onset) for i in (1,2,3)]==[3106,937,374], "onset totals")
    require([sum(r[i] for r in areas) for i in (1,2)]==[3106,937] and sum(x[1] for x in classes)==937,"independent exposure/classification totals")
    require(sum(c["clinical_settings"].values())==379, "overlapping venue count is not union")
    body=enc({"onset":onset,"area":areas,"classification":classes})
    require(len(body)==policy["FS-195"]["bytes"] and sha(body)==policy["FS-195"]["sha256"],"exact public CDC aggregate")
    return body

def validate_month(body, month, policy):
    pin=policy["FS-184"]["months"][month]
    require(len(body)==pin["bytes"] and sha(body)==pin["sha256"] and not pin["held"],f"pin mismatch: {month}")
    doc=json.loads(body)
    require(set(doc)=={"version","source","dataset","month","columns","rows"} and doc["version"]==1 and doc["source"]=="FS-184" and doc["dataset"]==policy["FS-184"]["dataset"] and doc["month"]==month and doc["columns"]==policy["FS-184"]["fields"],"city projection shape")
    require(len(doc["rows"])==pin["rows"],"city row count")
    rows=doc["rows"]
    require(all(isinstance(r,list) and len(r)==8 and isinstance(r[0],str) and r[0] and isinstance(r[1],str) and re.match(r"^\d{4}-\d{2}-\d{2}T",r[1]) and r[1][:7]==month for r in rows),"city row grain or month")
    ids={r[0] for r in rows}
    require(len(ids)==len(rows),"duplicate ID within monthly edition")
    for r in rows:
        datetime.date.fromisoformat(r[1][:10])
    return {"rows":len(rows),"days":len({r[1][:10] for r in rows}),"status":dict(collections.Counter(str(r[7]) for r in rows)),"null_borough":sum(r[2] is None for r in rows)}

def verify_archive(archive, expected_sha, policy, projection):
    if expected_sha is not None:
        with archive.open("rb") as f: require(hashlib.file_digest(f,"sha256").hexdigest()==expected_sha,"public ZIP digest")
    with zipfile.ZipFile(archive) as z:
        require(z.namelist()==["artifact.tar"],"unexpected Pages ZIP member")
        with z.open("artifact.tar") as stream, tarfile.open(fileobj=stream,mode="r|") as t:
            actual={}; identities=set();marker=None;names=set()
            allowed={f"{PREFIX}{key}.json" for key in policy["FS-184"]["months"]}|{f"{PREFIX}reports.json"}
            for member in t:
                p=member.name.removeprefix("./")
                if p in ("","."): continue
                require(not p.startswith("/") and ".." not in pathlib.PurePosixPath(p).parts and p not in names and (member.isfile() or member.isdir()),"noncanonical Pages tar entry")
                names.add(p)
                if member.isdir(): continue
                if p=="regulatory-delivery.json":
                    marker=json.loads(t.extractfile(member).read()); continue
                if p.startswith(PREFIX) or p.startswith("product/water-history/"):
                    require(p in allowed,"unadmitted water edition in bundle")
                    raw=t.extractfile(member).read(); key=p.removeprefix(PREFIX).removesuffix(".json")
                    if key=="reports":
                        require(raw==projection,"CDC sealed payload differs")
                        actual[key]={"sha256":sha(raw)}
                    else: actual[key]=validate_month(raw,key,policy)
                    identities.add(p)
            require(identities==allowed,"missing water members")
            require(marker and marker["source_commit"]==BASE and str(marker["workflow_run"])==RUN,"wrong delivery marker")
            return {"coverage":actual,"water_members":len(identities),"marker":marker["runtime_manifest_sha256"]}

def main():
    p=argparse.ArgumentParser();p.add_argument("policy",type=pathlib.Path);p.add_argument("counts",type=pathlib.Path);p.add_argument("--archive",type=pathlib.Path);p.add_argument("--archive-sha");p.add_argument("--reconstructed",type=pathlib.Path)
    args=p.parse_args(); pp=args.policy.read_bytes(); rr=args.counts.read_bytes()
    require(sha(pp)==POLICY_SHA and sha(rr)==COUNTS_SHA,"input evidence digest")
    policy,counts=json.loads(pp),json.loads(rr)
    body=reconstruct(policy,counts)
    totals=sum(x["rows"] for x in policy["FS-184"]["months"].values()); require(totals==224713,"historical scope")
    if args.reconstructed: args.reconstructed.write_bytes(body)
    summary={"reconstructed_sha256":sha(body),"cdc_reports":[3106,937,374],"venue_labels":379,"readback_historical_rows":totals}
    if args.archive: summary["sealed_public_artifact"]=verify_archive(args.archive,args.archive_sha,policy,body)
    print(json.dumps(summary,sort_keys=True))
if __name__=="__main__": main()
