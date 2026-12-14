"""Guarded admission for a separately verified component of the private report pack."""

from collections import Counter
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import re

from build_combined import require, sha
from scripts import deliver_hospital_periods as source
from scripts import nursing_role_admission as roles

hp=source.hp
ROOT=hp.h.ROOT
POLICY="research/hospital_property_admission_20261214.json"
DECISION="9662cde0d7dc3c52454d5b061a09a3fd58ab4054cf3b37ff5f5338e8aa936cd0"
RECEIPT="c6f1d349c42585b1077e7d9c11760764c56047db3eee98522bb95a6f4743706d"
PROJECTION="548cc21c249b1e13b66e102e4527ba49b5a80bf2aaaf4a3b8ca27ffd31441f99"
PATH="web/cms-hospital-fy2024/property-periods.json"
ORIGIN="verified-hospital-property-periods"
FILE=dict(path=PATH,origin=ORIGIN,bytes=1126159,sha256="b4aa66f4d1d3022a2edef36ef2c971ca6b5f042f04166fd405e9b59f3faf11d4")
RESERVED="68245e183c8c7fa3c65d1f80c41008d92ccd456a19450fed37566dee72022daa"
LINEAGE=dict(decision_sha256=DECISION,projection_sha256=FILE["sha256"],receipt_sha256=RECEIPT,
             reports=3561,provider_records=3508,measures=16,reported_amounts=43931)


def policy(root=ROOT):
    path=root/POLICY
    require(path.is_file() and not path.is_symlink() and sha(path)==DECISION,"property decision")
    d=hp.decode(path.read_bytes())
    require(d["fields"]==hp.property_header() and d["path"]==PATH and d["release_component"]==FILE and
            d["currency"]=="USD" and d["public_scope"]=="EXACT_PROPERTY_COMPONENT_ONLY" and
            d["reserved_component_admitted"] is False and d["decision_complete"] is True,
            "hospital public scope")
    a,b=d["proofs"]
    require(a["verified_by"]=="deliver" and b["verified_by"]=="readback" and b["new_objects"]==0 and
            {k:v for k,v in a.items() if k not in ("verified_by","new_objects")}==
            {k:v for k,v in b.items() if k not in ("verified_by","new_objects")} and
            b["receipt_sha256"]==RECEIPT and b["status"]=="PASS" and
            b["projection_sha256"]==PROJECTION and b["policy_sha256"]==source.POLICY and
            b["source_sha256"]==hp.h.SOURCE and b["counts"]["reports"]==3561 and
            b["parts"][0]==dict(path=source.FILES[0],bytes=FILE["bytes"],sha256=FILE["sha256"]) and
            b["parts"][1]["sha256"]==RESERVED and b["public_rows"]==0,"hospital receipt pins")
    return d


def validate(raw):
    require(len(raw)==FILE["bytes"] and sha256(raw).hexdigest()==FILE["sha256"],"hospital payload")
    d=policy()
    records,_=source.scope()
    data=hp.decode(raw)
    rows=data.pop("records")
    require(data==d["fields"] and len(rows)==len(records)==3561,"component schema")
    totals={name:Counter() for name in hp.PROPERTY}
    funds={name:Counter() for name in hp.G}
    for (keys,values,classes),r in zip(rows,records,strict=True):
        require(keys==[r[k] for k in hp.KEYS] and type(values) is list and type(classes) is list,
                "exact reporting period")
        for k,value in zip(hp.PROPERTY,values,strict=True):
            if value is None:
                totals[k]["absent"]+=1
            else:
                require(type(value) is str and re.fullmatch(r"[+-]?[0-9]+(?:\.0*)?",value)
                        and abs(Decimal(value))<=9007199254740991,"integer monetary domain")
                totals[k][hp.h.cells.value_state(value)]+=1
        for k,gate in zip(hp.G,classes,strict=True):
            require(gate in ("equal_one","equal_multiple","both_absent") and
                    (values[hp.PROPERTY.index(k)] is None)==(gate=="both_absent"),"asset parity")
            funds[k][gate]+=1
    proof=d["proofs"][1]["counts"]
    require(totals=={k:proof["states"][k] for k in hp.PROPERTY} and funds==proof["funds"] and
            sum(3561-v["absent"] for v in totals.values())==LINEAGE["reported_amounts"],
            "property coverage")
    return rows


def check_manifest(m,required=False):
    require(not any(x["sha256"] in (RESERVED,PROJECTION) or
                    Path(x["path"]).name==source.FILES[1] for x in m["files"]),"held component")
    entries=[x for x in m["files"] if x["origin"]==ORIGIN or x["sha256"]==FILE["sha256"]
             or x["path"].startswith(("web/cms-hospital-fy2024/","product/cms-hospital-fy2024/"))]
    if not entries and "hospital_property" not in m and not required:
        return False
    policy()
    require(entries==[FILE] and roles.check_manifest(m,required=True) and m.get("hospital_property")==LINEAGE
            and [x["sha256"] for x in m["files"] if x["path"]=="web/hcris-capacity/hospital.json"]==[hp.CAPACITY],
            "ineligible hospital release")
    return True


class ComponentReader(source.Store):
    def blob(self,name):
        require(name in (self.obj,self.complete),"only the admitted component and receipt")
        return super().blob(name)

    def create(self,*args):
        raise ValueError("read only")

    def list(self,*args):
        raise ValueError("no listing")


def retrieve(store):
    d=policy()
    store.bind(PROJECTION)
    store.private()
    rec,_,head=source.read_small(store,store.complete,RECEIPT)
    proof=d["proofs"][1]
    require(rec["domain"]=="FACILITYSIGNAL_PRIVATE_HOSPITAL_PERIOD_ACCOUNTING" and
            rec["status"]=="COMPLETE" and rec["policy_sha256"]==source.POLICY and
            rec["run"]==proof["origin_run"] and rec["commit"]==proof["origin_commit"] and
            rec["files"]==proof["parts"] and rec["counts"]==proof["counts"] and
            rec["payload_prefix"]==store.payload,"private lineage")
    before=store.head(store.obj)
    require(before=={"bytes":FILE["bytes"],"etag":rec["payload_etags"][0]},"hospital object")
    raw=bytearray()
    for chunk in store.chunks(store.obj,before["etag"]):
        raw.extend(chunk)
        require(len(raw)<=FILE["bytes"],"size limit")
    validate(bytes(raw))
    require(store.head(store.obj)==before and store.head(store.complete)==head,"hospital object changed")
    store.private()
    return bytes(raw)


def append_projection(out,root,m):
    env=os.environ
    source.archive.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF")==
            "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") in ("push","workflow_dispatch")
            and env.get("GITHUB_JOB")=="prepare","guarded preparation")
    policy(root)
    target=out/PATH
    require(root.resolve()==ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
            and not (out/"web").is_symlink() and not target.parent.exists() and not (root/PATH).parent.exists()
            and not target.parent.is_symlink() and not check_manifest(m),"hospital delivery boundary")
    require(sha(out/"web/hcris-capacity/hospital.json")==hp.CAPACITY,"fiscal cohort dependency")
    m["files"].append(dict(FILE))
    m["hospital_property"]=dict(LINEAGE)
    check_manifest(m,required=True)
    with closing(ComponentReader(env)) as store:
        raw=retrieve(store)
    target.parent.mkdir()
    with target.open("xb") as f:
        f.write(raw)
    require(sha(target)==FILE["sha256"],"hospital component changed")
    m["runtime_files"]+=1
    m["runtime_bytes"]+=len(raw)
