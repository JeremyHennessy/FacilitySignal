"""Read-only release of the qualified, compact October citation extension."""
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from build_combined import require, sha
from scripts import deliver_nursing_citation_fields as delivery
from scripts import hospital_detail_admission as fiscal
from scripts import nursing_citation_projection as projection

ROOT=projection.fields.ROOT
POLICY="research/nursing_citation_admission_20261214.json"
DECISION="48a7ec6a8027f3ec8089370046cf900f0129fb206c192db98c64352d2a6bcb12"
RECEIPT="81e4f2da74280baa0b722a091d617f6805f30423f05802135a87a7d4d4dc1527"
DIGEST="3b30625ec3516dda7679e9d8ea75b4e0e3e8bdb508c9912a0c3745ac269c66da"
ORIGIN="verified-nursing-original-citations"
DIRECTORY="web/cms-nursing-original/"
PATH=DIRECTORY+"citations.json"
FILE=dict(path=PATH,bytes=5734479,sha256=DIGEST,origin=ORIGIN)
LINEAGE=dict(decision_sha256=DECISION,receipt_sha256=RECEIPT,projection_sha256=DIGEST,
             base_sha256=projection.HEADER["base"],edition=projection.HEADER["edition"],
             health_rows=418682,fire_rows=200387,fields_per_family=24)


def policy(root=ROOT):
    path=root/POLICY
    require(path.is_file() and not path.is_symlink() and sha(path)==DECISION,"citation use decision")
    doc=json.loads(path.read_bytes())
    a,b=doc["aggregate_proofs"]
    require(a==dict(b,new_objects=3,verified_by="deliver") and b["verified_by"]=="readback"
            and b["origin_commit"]==b["verification_commit"]=="a96854a7183346e16825bc0f8304224e5394aa6c"
            and b["origin_run"]==b["verification_run"]=="bootstrap-49378535213-1"
            and b["status"]=="PASS" and b["files"]==delivery.FILES and b["receipt_sha256"]==RECEIPT
            and b["projection_sha256"]==delivery.DIGEST and b["national_database_sha256"]==delivery.history.BASE_SHA
            and b["public_serving"] is False and b["new_objects"]==b["public_rows"]==b["publisher_downloads"]==0,
            "trusted October proof")
    require(doc["metadata"]==projection.HEADER and doc["path"]==PATH and doc["sha256"]==DIGEST
            and doc["bytes"]==FILE["bytes"] and doc["private_files_allowed"] is False
            and doc["other_editions_allowed"] is False and doc["public_release_requires_guard"] is True,
            "citation scope")
    for family,item in doc["coverage"].items():
        ref=b["source_members"][family]
        require(item["fields"]==ref["fields"]==24 and item["rows"]==ref["rows"]
                and item["sha256"]==ref["sha256"]==projection.fields.MEMBERS[family][1],"October family")
    return doc


def validate(raw):
    require(len(raw)==FILE["bytes"] and sha256(raw).hexdigest()==DIGEST,"citation file changed")
    doc=json.loads(raw)
    rows=doc.pop("records")
    require(doc==policy()["metadata"] and len(rows)==14686 and
            [sum(len(v[i]) for v in rows.values()) for i in range(2)]==[418682,200387],"citation totals")


def check_manifest(m,required=False):
    prohibited={delivery.DIGEST,delivery.original.pins.CANDIDATE_PIN,*(p["sha256"] for p in delivery.FILES)}
    entries=[x for x in m["files"] if x["origin"]==ORIGIN or x["sha256"] in prohibited|{DIGEST}
             or x["path"].startswith((DIRECTORY,"product/cms-nursing-original/"))]
    if not entries and "nursing_original" not in m and not required:
        return False
    policy()
    require(entries==[FILE] and m.get("nursing_original")==LINEAGE and fiscal.check_manifest(m,required=True),
            "ineligible October scope")
    for path,digest in (("web/public-directory/nursing.json",projection.HEADER["directory"]),
                        ("web/cms-nursing-regulatory/manifest.json",projection.HEADER["base"])):
        require([x["sha256"] for x in m["files"] if x["path"]==path]==[digest],"associated edition")
    return True


class Reader(delivery.Store):
    def create(self,*args,**kwargs):
        raise ValueError("read only")


def retrieve(store,tmp,run,commit):
    doc=policy()
    store.bind()
    proof=delivery.verify(store,tmp,RECEIPT,run,commit)
    ref=doc["aggregate_proofs"][1]
    require(dict(proof,verified_by="readback",verification_run=ref["verification_run"],
                 verification_commit=ref["verification_commit"],new_objects=0)==ref,"private proof changed")
    with TemporaryDirectory(dir=tmp) as folder:
        root=Path(folder)
        parts=[]
        for f,path in zip(delivery.FILES,(store.obj,store.reserved),strict=True):
            before=store.head(path)
            require(before["bytes"]==f["bytes"],"October size")
            data=bytearray()
            for chunk in store.chunks(path,before["etag"]):
                data.extend(chunk)
                require(len(data)<=before["bytes"],"October byte limit")
            require(store.head(path)==before,"October readback drift")
            parts.append(data)
        require(delivery.unpack(parts,root)==ref["source_members"],"literal member readback")
        raw=projection.project(root)
        validate(raw)
        require(projection.reconcile(raw)==doc["coverage"],"original source row reproduction")
    delivery.read_small(store,store.complete,RECEIPT)
    store.private()
    return raw


def append_projection(out,root,m):
    env=os.environ
    run,commit=delivery.archive.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF")==
            "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") in ("push","workflow_dispatch") and env.get("GITHUB_JOB")=="prepare",
            "guarded main preparation")
    policy(root)
    dest=out/DIRECTORY
    tmp=Path(env["RUNNER_TEMP"]).resolve()
    require(root.resolve()==ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
            and not (out/"web").is_symlink() and not dest.exists() and not dest.is_symlink()
            and not (root/DIRECTORY).exists() and not check_manifest(m)
            and not tmp.is_relative_to(ROOT) and not tmp.is_relative_to(out.resolve()),"citation boundary")
    m["files"].append(dict(FILE))
    m["nursing_original"]=dict(LINEAGE)
    check_manifest(m,required=True)
    with closing(Reader(env)) as store:
        raw=retrieve(store,tmp,run,commit)
    dest.mkdir()
    with (out/PATH).open("xb") as f:
        f.write(raw)
    require(sha(out/PATH)==DIGEST,"citation output")
    m["runtime_files"]+=1
    m["runtime_bytes"]+=len(raw)
