"""Separate guarded public decision for one institutional FS-039 count file."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path

from build_combined import require, sha
from scripts import nursing_role_counts as delivery
from scripts import hha_public_admission as hha
from scripts import snf_public_admission as snf

ROOT=delivery.roles.ROOT
POLICY="research/nursing_role_count_admission_20261214.json"
DECISION="fd18d9b6888587d915acd87121a58cf9b9d27c11d9989185f5e4855fe8af3e87"
RECEIPT="d60a539e3ae31e3aa7117f34ad5ab6b083b1d27a5fccb082262186bcf2df0cfa"
PATH="web/cms-nursing-roles/organization-counts.json"
ORIGIN="verified-cms-organization-role-counts"
FILE=dict(path=PATH,origin=ORIGIN,bytes=delivery.SIZE,sha256=delivery.DIGEST)
LINEAGE=dict(decision_sha256=DECISION,receipt_sha256=RECEIPT,projection_sha256=delivery.DIGEST,
             reported_provider_records=12052,role_rows=71270,roles=11,missing_providers=2634)


def policy(root=ROOT):
    delivery.scope()
    path=root/POLICY
    require(path.is_file() and not path.is_symlink() and sha(path)==DECISION,"role decision identity")
    rule=delivery.decode(path.read_bytes())
    require(rule["allowlist"]==delivery.FIELDS and rule["publisher_sha256"]==delivery.roles.old.PIN
            and rule["directory_sha256"]==delivery.roles.DIRECTORY and rule["path"]==PATH
            and rule["projection_sha256"]==delivery.DIGEST and rule["projection_bytes"]==delivery.SIZE
            and rule["release"]==delivery.roles.old.RELEASE and rule["processing_date"]==delivery.roles.PROCESSED
            and rule["guarded_public_counts"] is True and rule["raw_records_allowed"] is False
            and rule["names_allowed"] is False and rule["property_title"] is False,"role decision scope")
    a,b=rule["private_proofs"]
    require(a["verified_by"]=="deliver" and b["verified_by"]=="readback" and b["new_objects"]==0 and
            {k:v for k,v in a.items() if k not in ("verified_by","new_objects")}==
            {k:v for k,v in b.items() if k not in ("verified_by","new_objects")} and
            b["public_serving"] is False and b["receipt_sha256"]==RECEIPT and b["status"]=="PASS"
            and b["projection_sha256"]==delivery.DIGEST and b["counts"]["provider_keys"]==12052
            and b["counts"]["source_observations"]==71270 and b["counts"]["roles"]==11,
            "exact delivery and separate readback")
    return rule


def check_manifest(m,required=False):
    entries=[r for r in m["files"] if r["origin"]==ORIGIN or
             r["path"].startswith(("web/cms-nursing-roles/","product/cms-nursing-roles/"))
             or r["sha256"]==delivery.DIGEST]
    if not entries and "nursing_roles" not in m and not required:
        return False
    policy()
    require(snf.check_manifest(m,required=True) and entries==[FILE] and m.get("nursing_roles")==LINEAGE and
            m["release"]==hha.RELEASE and m["receipt_sha256"]==hha.RECEIPT and
            [r["sha256"] for r in m["files"] if r["path"]=="web/public-directory/nursing.json"]==[delivery.roles.DIRECTORY],
            "public count lineage or path")
    return True


class ReadOnlyCounts(delivery.RoleStore):
    def create(self,*args,**kwargs):
        raise ValueError("read-only promotion")


def retrieve(store):
    proof=delivery.verify(store)
    require(proof["receipt_sha256"]==RECEIPT,"wrong count receipt")
    before=store.head(delivery.OBJECT)
    require(before["bytes"]==delivery.SIZE,"count size")
    raw=bytearray()
    for chunk in store.chunks(delivery.OBJECT,before["etag"]):
        raw.extend(chunk)
        require(len(raw)<=delivery.SIZE,"oversize count payload")
    require(store.head(delivery.OBJECT)==before,"count object changed")
    delivery.validate(bytes(raw))
    delivery.read_small(store,delivery.COMPLETE,RECEIPT)
    store.private()
    return bytes(raw)


def append_projection(out,root,m):
    env=os.environ
    delivery.archive.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF")==
            "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") in ("push","workflow_dispatch")
            and env.get("GITHUB_JOB")=="prepare","guarded main preparation only")
    require(root.resolve()==ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
            and not (out/"web").is_symlink() and not (out/PATH).parent.exists() and not (root/PATH).parent.exists()
            and not (out/PATH).parent.is_symlink() and not check_manifest(m),"count delivery boundary")
    policy(root)
    require(sha(out/"web/public-directory/nursing.json")==delivery.roles.DIRECTORY,"directory identity")
    m["files"].append(dict(FILE))
    m["nursing_roles"]=dict(LINEAGE)
    check_manifest(m,required=True)
    with closing(ReadOnlyCounts(env)) as store:
        raw=retrieve(store)
    target=out/PATH
    target.parent.mkdir()
    with target.open("xb") as f:
        f.write(raw)
    require(sha(target)==delivery.DIGEST,"count payload changed")
    m["runtime_files"]+=1
    m["runtime_bytes"]+=len(raw)
