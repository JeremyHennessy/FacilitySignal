"""One exact CMS-2540-10 projection in the existing private regulatory archive."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import require
from scripts import snf_fiscal_infrastructure as snf
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import read_small
from scripts.deliver_hospital_periods import Store as PairStore
from scripts.regulatory_blob_delivery import PREFIX

FILE="snf-fy2024-private-trial-balance.json"
WORKFLOW="JeremyHennessy/FacilitySignal/.github/workflows/snf-fiscal-infrastructure.yml@refs/heads/main"


def trusted(env):
    run,commit=archive.run_key(env)
    require(env.get("GITHUB_EVENT_NAME")=="push" and env.get("GITHUB_WORKFLOW_REF")==WORKFLOW
            and env.get("GITHUB_JOB") in ("deliver","readback") and env.get("GITHUB_RUN_ATTEMPT")=="1",
            "trusted main workflow")
    return run,commit


class Store(PairStore):
    def bind(self,digest):
        require(re.fullmatch("[0-9a-f]{64}",digest) and not hasattr(self,"base"),"one projection")
        self.digest=digest
        self.base=PREFIX+"/"+digest
        self.payload=self.base+"/files"
        self.obj=self.reserved=self.payload+"/"+FILE
        self.complete=self.base+"/complete.json"


def inspect(store,cohort):
    store.private()
    before=store.head(store.obj)
    require(0<before["bytes"]<6_000_000,"financial byte bound")
    raw=bytearray()
    for part in store.chunks(store.obj,before["etag"]):
        raw.extend(part)
        require(len(raw)<=before["bytes"],"oversized read")
    record=archive.bytes_record(FILE,raw)
    require(len(raw)==before["bytes"] and record["sha256"]==store.digest,"financial readback")
    counts=snf.validate(raw,cohort)
    verify_inventory(store,store.payload,[record],{store.obj:before["etag"]})
    store.private()
    return dict(format_version=1,domain="FACILITYSIGNAL_PRIVATE_SNF_TRIAL_BALANCE",status="COMPLETE",
                payload_prefix=store.payload,files=[record],payload_etag=before["etag"],policy_sha256=snf.PIN,
                counts=counts,public_serving=False,monetary_scale_qualified=False)


def verify(store,cohort,receipt=None):
    store.private()
    old,digest,head=read_small(store,store.complete,receipt)
    checked=inspect(store,cohort)
    require(re.fullmatch("bootstrap-[0-9]+-1",old["run"]) and re.fullmatch("[0-9a-f]{40}",old["commit"])
            and old==dict(checked,run=old["run"],commit=old["commit"])
            and sha256(archive.encode(old)).hexdigest()==digest and store.head(store.complete)==head,
            "completion proof")
    return dict(status="PASS",projection_sha256=store.digest,receipt_sha256=digest,
                projection_bytes=checked["files"][0]["bytes"],policy_sha256=snf.PIN,
                source_sha256=snf.ARCHIVE,counts=checked["counts"],public_serving=False,public_rows=0,
                monetary_scale_qualified=False,origin_run=old["run"],origin_commit=old["commit"],
                publisher_downloads=0)


def publish(store,cohort,raw,run,commit):
    snf.validate(raw,cohort)
    require(0<len(raw)<6_000_000,"projection byte bound")
    store.bind(sha256(raw).hexdigest())
    store.private()
    writes=0
    if not store.exists(store.complete):
        if not store.exists(store.obj):
            archive.put_bytes(store,store.obj,raw)
            writes+=1
        checked=inspect(store,cohort)
        archive.put_bytes(store,store.complete,archive.encode(dict(checked,run=run,commit=commit)))
        writes+=1
    return verify(store,cohort),writes


def main(env):
    run,commit=trusted(env)
    cohort=snf.authority()
    tmp=Path(env["RUNNER_TEMP"]).resolve()
    require(tmp.is_dir() and not tmp.is_relative_to(snf.ROOT),"isolated workspace")
    os.umask(0o077)
    job=env["GITHUB_JOB"]
    if job=="deliver":
        with TemporaryDirectory(dir=tmp) as d,closing(snf.cross.inventory.ReadOnlyAzure(env)) as reader:
            raw=snf.materialize(reader,Path(d),cohort)
        with closing(Store(env)) as store:
            store.writable=True
            proof,writes=publish(store,cohort,raw,run,commit)
        with Path(env["GITHUB_OUTPUT"]).open("a") as out:
            print("receipt="+proof["receipt_sha256"],file=out)
            print("projection="+proof["projection_sha256"],file=out)
    else:
        require(re.fullmatch("[0-9a-f]{64}",env["EXPECTED_RECEIPT"]),"missing receipt")
        with closing(Store(env)) as store:
            store.bind(env["EXPECTED_PROJECTION"])
            proof,writes=verify(store,cohort,env["EXPECTED_RECEIPT"]),0
    summary=dict(proof,verified_by=job,verification_run=run,verification_commit=commit,new_objects=writes)
    with (tmp/(job+"-snf-fiscal-aggregate.json")).open("xb") as f:
        f.write(archive.encode(summary))


if __name__=="__main__":
    try:
        main(os.environ)
    except Exception as e:
        import traceback
        frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(e.__traceback__)
                if Path(x.filename).name in ("snf_fiscal_infrastructure.py","deliver_snf_fiscal_infrastructure.py",
                                             "qualify_hcris_measure_crosswalk.py","build_combined.py")]
        raise SystemExit("Private SNF projection stopped "+type(e).__name__+" "+str(frames)) from None
    print("PRIVATE_SNF_FISCAL_CHECK_PASSED")
