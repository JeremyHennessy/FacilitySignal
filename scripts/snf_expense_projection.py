"""Ten reported amounts for the exact 2540-10 cohort, excluding subscripted centers.

Only the counts and digest go to the independent review. This is read-only and
is not permission to serve any data or to publish the private projection.
"""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path

from build_combined import require,sha
from scripts import deliver_snf_fiscal_infrastructure as delivery

s=delivery.snf
RULE="research/snf_expense_projection_20261214.json"
PIN="8378a16cfeec544ffa81229a82c54e79b70368e9d572183642c5963a965b26d7"
PRIVATE="32e1df3da6c224a161905fe8ff33406de8bdd2ccf9143c587b2f729c79df094e"
RECEIPT="96b1dcbadeb37d9b8b05a0d5edfc0e791aa69fd53f7377ec5d45edf5d06b96c2"
WORKFLOW="JeremyHennessy/FacilitySignal/.github/workflows/snf-expense-projection.yml@refs/heads/main"
SELECT=(2,5,8,11,14,15,16,17,18,19)
LABELS=("Buildings and fixtures","Movable equipment","Plant operation, maintenance and repairs",
        "Laundry and linen","Housekeeping","Salary expense","Other expense","Total trial balance expense",
        "Total costs","Gross patient charges")


def header():
    return dict(version=1,form="CMS-2540-10",year=2024,cohort=s.cross.SNF_CAPACITY_SHA,source=s.ARCHIVE,
                labels=list(LABELS),coordinates=[list((s.A+s.C)[i][1]) for i in SELECT],
                subscript_exclusions=list(s.LINES[:5]),unit="as_filed",keys=list(s.KEYS))


def scope():
    path=s.ROOT/RULE
    require(sha(path)==PIN,"scope")
    rule=json.loads(path.read_bytes())
    a,b=rule["proofs"]
    require(a==dict(b,verified_by="deliver",new_objects=2) and b["verified_by"]=="readback"
            and b["new_objects"]==b["publisher_downloads"]==b["public_rows"]==0
            and b["projection_sha256"]==PRIVATE and b["receipt_sha256"]==RECEIPT
            and b["status"]=="PASS" and b["public_serving"] is b["monetary_scale_qualified"] is False
            and b["origin_run"]==b["verification_run"]=="bootstrap-49382324865-1"
            and b["origin_commit"]==b["verification_commit"]=="c77717cfadb8ebe2f7803e2af90cde2d9186de9f"
            and b["policy_sha256"]==s.PIN and b["counts"]["reports"]==13408 and rule["header"]==header()
            and rule["public_admission"] is False,"source qualification")
    require(b["counts"]["trial_balance"]["trial_balance"]=={"equal":13408} and
            not any(x.get("disagrees") for x in b["counts"]["trial_balance"].values()),"accounting evidence")
    return b


class Reader(delivery.Store):
    def create(self,*args,**kwargs):
        raise ValueError("read only")


def read(store):
    proof=scope()
    cohort=s.authority()
    store.bind(PRIVATE)
    checked=delivery.verify(store,cohort,RECEIPT)
    require(all(v==proof[k] for k,v in checked.items()),"source changed")
    before=store.head(store.obj)
    require(before["bytes"]==proof["projection_bytes"],"size")
    raw=bytearray()
    for part in store.chunks(store.obj,before["etag"]):
        raw.extend(part)
        require(len(raw)<=before["bytes"],"size limit")
    require(store.head(store.obj)==before and sha256(raw).hexdigest()==PRIVATE,"Expense projection drift")
    delivery.read_small(store,store.complete,RECEIPT)
    store.private()
    return bytes(raw)


def select(amounts,mask):
    require(len(amounts)==20 and type(mask) is int and 0<=mask<32,"report level subscripts")
    require(all(type(n) is int for n in amounts[15:18]) and amounts[15]+amounts[16]==amounts[17],
            "whole report trial balance")
    for i in range(5):
        a,b,c=amounts[i*3:i*3+3]
        if not mask&(1<<i) and None not in (a,b,c):
            require(a+b==c,"center reconciliation")
    return [None if j<5 and mask&(1<<j) else amounts[i] for j,i in enumerate(SELECT)]


def summarize(records,cohort):
    states={k:Counter() for k in LABELS}
    for (identity,values,mask),r in zip(records,cohort,strict=True):
        require(identity==[r[k] for k in s.KEYS] and type(mask) is int and 0<=mask<32 and
                type(values) is list and len(values)==10,"matched report")
        for j,(name,v) in enumerate(zip(LABELS,values,strict=True)):
            require(v is None or type(v) is int and abs(v)<=9007199254740991,"integer")
            if j<5 and mask&(1<<j):
                require(v is None,"subscript should be withheld")
                key="subscripts"
            else:
                key="absent" if v is None else "negative" if v<0 else "zero" if v==0 else "positive"
            states[name][key]+=1
        require(all(type(v) is int for v in values[5:8]) and values[5]+values[6]==values[7],"totals")
    return dict(reports=len(records),states=states,reported=sum(
        v[k] for v in states.values() for k in ("positive","negative","zero")))


def evaluate(raw):
    proof=scope()
    cohort=s.authority()
    require(sha256(raw).hexdigest()==PRIVATE and s.validate(raw,cohort)==proof["counts"],"private content")
    records=[[identity,select(values,mask),mask] for identity,values,mask in json.loads(raw)["records"]]
    summary=summarize(records,cohort)
    data=s.encode(dict(header(),records=records))
    require(summarize(json.loads(data)["records"],cohort)==summary,"round trip")
    return data,dict(summary,bytes=len(data),sha256=sha256(data).hexdigest())


def main(env):
    run,commit=delivery.archive.run_key(env)
    require(env.get("GITHUB_EVENT_NAME")=="push" and env.get("GITHUB_WORKFLOW_REF")==WORKFLOW
            and env.get("GITHUB_JOB")=="evaluate" and env.get("GITHUB_RUN_ATTEMPT")=="1","trusted source")
    tmp=Path(env["RUNNER_TEMP"]).resolve()
    require(tmp.is_dir() and not tmp.is_relative_to(s.ROOT),"private temporary directory")
    os.umask(0o077)
    with closing(Reader(env)) as store:
        raw=read(store)
    _,proof=evaluate(raw)
    with (tmp/"snf-expense-aggregate.json").open("xb") as out:
        out.write(delivery.archive.encode(dict(proof,run=run,commit=commit,public_admission=False,
                 status="PASS",receipt_sha256=RECEIPT,azure_writes=0,publisher_downloads=0,public_rows=0)))


if __name__=="__main__":
    try:
        main(os.environ)
    except Exception as err:
        import traceback
        frames=[f.lineno for f in traceback.extract_tb(err.__traceback__) if Path(f.filename).name==Path(__file__).name]
        raise SystemExit("Private projected expense review stopped "+type(err).__name__+" "+str(frames)) from None
    print("SNF_EXPENSE_AGGREGATE_VERIFIED")
