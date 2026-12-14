"""One private immutable accounting projection, no publisher or public data path."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from scripts import hospital_period_financials as hp
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import read_small
from scripts.regulatory_blob_delivery import PREFIX, decode

require=hp.require
POLICY="4e1194fe1d2a1cd172a882c674defdc0bf32a6ee8f2a2f8b9ddb9b712b829005"
FILES=["hospital-property-periods.json","hospital-fy2024-private-accounting.json"]
WORKFLOW="JeremyHennessy/FacilitySignal/.github/workflows/hospital-periods.yml@refs/heads/main"


def trusted(env):
    run,commit=archive.run_key(env)
    require(env.get("GITHUB_EVENT_NAME")=="push" and env.get("GITHUB_WORKFLOW_REF")==WORKFLOW
            and env.get("GITHUB_JOB") in ("deliver","readback") and env.get("GITHUB_RUN_ATTEMPT")=="1",
            "trusted source workflow only")
    return run,commit


def scope():
    u=decode((hp.h.ROOT/"research/hospital_property_cost_semantics_20261129.json").read_bytes())
    approved=u["private_fiscal_projection_20261214"]
    require(sha256(hp.encode(approved)).hexdigest()==POLICY and approved["fields"]==hp.metadata()
            and approved["private_parts"]==[list(hp.PROPERTY),list(hp.OTHER)]
            and approved["public_serving"] is approved["customer_delivery"] is False,"private scope")
    return hp.authority()


class Store(archive.Azure):
    writable=False

    def bind(self,digest):
        require(re.fullmatch("[0-9a-f]{64}",digest) and not hasattr(self,"base"),"single projection digest")
        self.base=PREFIX+"/"+digest
        self.payload=self.base+"/files"
        self.obj,self.reserved=[self.payload+"/"+f for f in FILES]
        self.complete=self.base+"/complete.json"
        self.digest=digest

    def blob(self,name):
        require(name in (self.obj,self.reserved,self.complete),"private hospital scope")
        return self.container.get_blob_client(name)

    def list(self,prefix):
        require(prefix==self.payload,"accounting inventory only")
        for p in self.container.list_blobs(name_starts_with=prefix+"/",include=["metadata"]):
            yield dict(name=p.name,bytes=p.size,etag=str(p.etag),
                       folder=str((p.metadata or {}).get("hdi_isfolder","")).lower()=="true")

    def create(self,name,stream,size,kind):
        require(self.writable and name in (self.obj,self.reserved,self.complete),"delivery boundary")
        return super().create(name,stream,size,kind)

    def delete_probe(self,*args):
        raise ValueError("no deletions")


def inspect(store,context):
    store.private()
    parts,pins,heads=[],[],{}
    for name,path in zip(FILES,(store.obj,store.reserved),strict=True):
        before=store.head(path)
        require(0<before["bytes"]<8_000_000,"projection size")
        data=bytearray()
        for chunk in store.chunks(path,before["etag"]):
            data.extend(chunk)
            require(len(data)<=before["bytes"],"readback size")
        require(len(data)==before["bytes"],"part readback")
        parts.append(bytes(data))
        pins.append(archive.bytes_record(name,data))
        heads[path]=before["etag"]
    full=hp.reassemble(*parts)
    require(sha256(full).hexdigest()==store.digest,"readback digest")
    counts=hp.validate(full,*context)
    verify_inventory(store,store.payload,pins,heads)
    store.private()
    return dict(format_version=1,domain="FACILITYSIGNAL_PRIVATE_HOSPITAL_PERIOD_ACCOUNTING",status="COMPLETE",
                payload_prefix=store.payload,files=pins,payload_etags=[heads[store.obj],heads[store.reserved]],projection_bytes=len(full),
                policy_sha256=POLICY,source_sha256=hp.h.SOURCE,cohort_sha256=hp.CAPACITY,puf_sha256=hp.PUF,
                covered_inputs=hp.CERT,counts=counts,public_serving=False,monetary_scale_qualified=False)


def verify(store,context,receipt=None):
    store.private()
    old,digest,head=read_small(store,store.complete,receipt)
    checked=inspect(store,context)
    require(re.fullmatch("bootstrap-[0-9]+-1",old["run"]) and re.fullmatch("[0-9a-f]{40}",old["commit"])
            and old==dict(checked,run=old["run"],commit=old["commit"])
            and sha256(archive.encode(old)).hexdigest()==digest and store.head(store.complete)==head,
            "completion proof")
    return dict(status="PASS",projection_sha256=store.digest,receipt_sha256=digest,
                projection_bytes=checked["projection_bytes"],parts=checked["files"],policy_sha256=POLICY,
                source_sha256=hp.h.SOURCE,counts=checked["counts"],public_serving=False,public_rows=0,
                monetary_scale_qualified=False,origin_run=old["run"],origin_commit=old["commit"],
                publisher_downloads=0)


def publish(store,context,raw,run,commit):
    hp.validate(raw,*context)
    store.bind(sha256(raw).hexdigest())
    store.private()
    writes=0
    if not store.exists(store.complete):
        for path,part in zip((store.obj,store.reserved),hp.split(raw),strict=True):
            if not store.exists(path):
                store.private()
                archive.put_bytes(store,path,part)
                writes+=1
        checked=inspect(store,context)
        archive.put_bytes(store,store.complete,archive.encode(dict(checked,run=run,commit=commit)))
        writes+=1
    return verify(store,context),writes


def main(env):
    run,commit=trusted(env)
    context=scope()
    tmp=Path(env["RUNNER_TEMP"]).resolve()
    require(tmp.is_dir() and not tmp.is_relative_to(hp.h.ROOT),"isolated workspace")
    os.umask(0o077)
    job=env["GITHUB_JOB"]
    if job=="deliver":
        with TemporaryDirectory(dir=tmp) as d, closing(hp.restore.inv.ReadOnlyAzure(env)) as reader:
            raw=hp.materialize(reader,Path(d))
        with closing(Store(env)) as store:
            store.writable=True
            proof,writes=publish(store,context,raw,run,commit)
        with Path(env["GITHUB_OUTPUT"]).open("a") as out:
            print("receipt="+proof["receipt_sha256"],file=out)
            print("projection="+proof["projection_sha256"],file=out)
    else:
        require(re.fullmatch("[0-9a-f]{64}",env["EXPECTED_RECEIPT"]),"missing receipt")
        with closing(Store(env)) as store:
            store.bind(env["EXPECTED_PROJECTION"])
            proof,writes=verify(store,context,env["EXPECTED_RECEIPT"]),0
    summary=dict(proof,verified_by=job,verification_run=run,verification_commit=commit,new_objects=writes)
    with (tmp/(job+"-hospital-accounting-aggregate.json")).open("xb") as f:
        f.write(archive.encode(summary))


if __name__=="__main__":
    try:
        main(os.environ)
    except Exception as e:
        # Never put source values, provider identifiers, paths or HTTP details in logs.
        import traceback
        frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(e.__traceback__)
                if Path(x.filename).name in ("hospital_period_financials.py","deliver_hospital_periods.py")]
        raise SystemExit("Private hospital projection stopped "+type(e).__name__+" "+str(frames)) from None
    print("PRIVATE_HOSPITAL_PERIOD_CHECK_PASSED")
