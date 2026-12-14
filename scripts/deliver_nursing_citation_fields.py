"""Immutable private October companion in the existing regulatory Azure container.

Only the narrow deterministic archive and its literal context may be stored.
No database, personal data, CSV, public app or national pointer is written.
"""
from contextlib import closing
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZipInfo, ZIP_STORED

import azure_national_archive as archive
from build_combined import require, sha
from scripts import restore_nursing_original_fields as original
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import read_small
from scripts.deliver_hospital_periods import Store as PairStore
from scripts.regulatory_blob_delivery import PREFIX

history=original.builder.projection.history
WORKFLOW="JeremyHennessy/FacilitySignal/.github/workflows/nursing-citation-fields.yml@refs/heads/main"


def names():
    path=original.pins.BASE/"manifest.json"
    require(sha(path)==original.pins.BASE_PIN,"changed base manifest")
    entries=sorted(json.loads(path.read_bytes())["shards"])
    require(len(entries)==415 and all(re.fullmatch("[a-zA-Z0-9_-]+",k) for k in entries),"shard keys")
    return ["manifest.json"]+["shards/"+k+".json" for k in entries]


def bundle(root):
    raw=BytesIO()
    with ZipFile(raw,"w",compression=ZIP_STORED,allowZip64=False) as z:
        for member in names():
            info=ZipInfo(member)
            info.create_system=3
            info.external_attr=0o600<<16
            z.writestr(info,(root/"companion"/member).read_bytes())
    return raw.getvalue(), (root/"context.json").read_bytes()


FILES=[dict(path="indicators.zip",bytes=21101957,sha256="6da8bdf379ebdd02908aef388de4251755465f0c084e12aae22d8b7fc49832f5"),
       dict(path="context.json",bytes=original.context.CONTEXT_SIDECAR_BYTES,sha256=original.context.CONTEXT_SIDECAR_PIN)]
DIGEST=sha256(archive.encode(FILES)).hexdigest()


def trusted(env):
    run,commit=archive.run_key(env)
    require(env.get("GITHUB_EVENT_NAME")=="push" and env.get("GITHUB_WORKFLOW_REF")==WORKFLOW
            and env.get("GITHUB_JOB") in ("deliver","readback") and env.get("GITHUB_RUN_ATTEMPT")=="1",
            "trusted October delivery only")
    return run,commit


def validate(parts):
    require([archive.bytes_record(f["path"],data) for f,data in zip(FILES,parts,strict=True)]==FILES,
            "October byte controls")


def unpack(parts,root):
    validate(parts)
    folder=root/"companion"
    folder.mkdir(mode=0o700)
    (folder/"shards").mkdir(mode=0o700)
    entries=names()
    with ZipFile(BytesIO(parts[0])) as z:
        require(z.namelist()==entries and all(i.compress_type==ZIP_STORED for i in z.infolist()),
                "exact original inventory")
        for member in entries:
            with (folder/member).open("xb") as out:
                out.write(z.read(member))
    with (root/"context.json").open("xb") as out:
        out.write(parts[1])
    return original.check(root)


class Store(PairStore):
    def bind(self):
        require(not hasattr(self,"payload"),"one October payload")
        self.base=PREFIX+"/"+DIGEST
        self.payload=self.base+"/files"
        self.obj,self.reserved=[self.payload+"/"+f["path"] for f in FILES]
        self.complete=self.base+"/complete.json"


def inspect(store,tmp):
    store.private()
    parts,heads=[],{}
    for f,path in zip(FILES,(store.obj,store.reserved),strict=True):
        before=store.head(path)
        require(before["bytes"]==f["bytes"],"remote part size")
        data=bytearray()
        for chunk in store.chunks(path,before["etag"]):
            data.extend(chunk)
            require(len(data)<=before["bytes"],"oversize part")
        require(store.head(path)==before,"part changed")
        parts.append(data)
        heads[path]=before["etag"]
    with TemporaryDirectory(dir=tmp) as d:
        members=unpack(parts,Path(d))
    verify_inventory(store,store.payload,FILES,heads)
    store.private()
    return dict(format_version=1,domain="FACILITYSIGNAL_PRIVATE_NURSING_OCTOBER_INDICATORS",
                status="COMPLETE",payload_prefix=store.payload,files=FILES,payload_etags=list(heads.values()),
                source_members=members,national_database_sha256=history.BASE_SHA,
                archive_sha256=original.pins.ARCHIVE_PIN,directory_sha256=original.context.DIRECTORY_PIN,
                base_sha256=original.pins.BASE_PIN,manifest_sha256=original.pins.CANDIDATE_PIN,
                public_serving=False,public_rows=0,publisher_downloads=0)


def verify(store,tmp,receipt,run,commit):
    store.private()
    old,digest,head=read_small(store,store.complete,receipt)
    checked=inspect(store,tmp)
    require(re.fullmatch("bootstrap-[0-9]+-1",old["run"]) and re.fullmatch("[0-9a-f]{40}",old["commit"])
            and old==dict(checked,run=old["run"],commit=old["commit"])
            and digest==sha256(archive.encode(old)).hexdigest() and store.head(store.complete)==head,
            "completion readback")
    return dict(status="PASS",receipt_sha256=digest,projection_sha256=DIGEST,files=FILES,
                origin_run=old["run"],origin_commit=old["commit"],verification_run=run,verification_commit=commit,
                national_database_sha256=history.BASE_SHA,manifest_sha256=original.pins.CANDIDATE_PIN,
                source_members=checked["source_members"],public_serving=False,public_rows=0,publisher_downloads=0)


def publish(store,tmp,parts,run,commit):
    validate(parts)
    writes=0
    store.private()
    if not store.exists(store.complete):
        for path,data,mime in zip((store.obj,store.reserved),parts,("application/zip","application/json"),strict=True):
            if not store.exists(path):
                store.private()
                store.create(path,BytesIO(data),len(data),mime)
                writes+=1
        proof=inspect(store,tmp)
        archive.put_bytes(store,store.complete,archive.encode(dict(proof,run=run,commit=commit)))
        writes+=1
    return verify(store,tmp,None,run,commit),writes


def materialize(env,tmp):
    with TemporaryDirectory(dir=tmp) as d, closing(history.inventory.ReadOnlyAzure(env)) as reader:
        national=history.ext.national_manifest(reader)
        require(national["receipt"]["database_sha256"]==history.BASE_SHA,"October national source")
        db,_=history.ext.restore_national(reader,national,Path(d)/"national")
        output=Path(d)/"derived"
        output.mkdir(mode=0o700)
        original.restore(db,output)
        data=bundle(output)
        validate(data)
        require(sha(db)==history.BASE_SHA,"national input changed")
        history.ext.unchanged(reader,national)
        return data


def main(env):
    run,commit=trusted(env)
    tmp=Path(env["RUNNER_TEMP"]).resolve()
    require(tmp.is_dir() and not tmp.is_relative_to(original.pins.ROOT),"isolated runner")
    os.umask(0o077)
    job=env["GITHUB_JOB"]
    if job=="deliver":
        parts=materialize(env,tmp)
        with closing(Store(env)) as store:
            store.bind()
            store.writable=True
            proof,writes=publish(store,tmp,parts,run,commit)
        with Path(env["GITHUB_OUTPUT"]).open("a") as out:
            print("receipt="+proof["receipt_sha256"],file=out)
    else:
        require(re.fullmatch("[0-9a-f]{64}",env["EXPECTED_RECEIPT"]),"missing receipt")
        with closing(Store(env)) as store:
            store.bind()
            proof,writes=verify(store,tmp,env["EXPECTED_RECEIPT"],run,commit),0
    with (tmp/(job+"-nursing-fields-aggregate.json")).open("xb") as out:
        out.write(archive.encode(dict(proof,verified_by=job,new_objects=writes)))


if __name__=="__main__":
    try:
        main(os.environ)
    except Exception as e:
        import traceback
        frames=[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(e.__traceback__)
                if Path(x.filename).name in ("restore_nursing_original_fields.py","deliver_nursing_citation_fields.py")]
        raise SystemExit("Private nursing delivery stopped "+type(e).__name__+" "+str(frames)) from None
    print("PRIVATE_NURSING_INDICATORS_CHECK_PASSED")
