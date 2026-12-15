"""Qualify #714 by overlaying only its three assets onto the sealed #712 Pages build."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT=Path(__file__).resolve().parents[1]
BASE="337fc0d2e738c87b66ad43991cf330a7c0ddf27f"
RUN="49557111565"
TAR="15b9c491caac6978721ab94e9cdcfb15ba0e3b0ef6b0c9ee7e8d4325966dd8f6"
MANIFEST="d13d1a28d5ce5e938666257a0c6a06c40cdee56fc98e554f6819c82aa69ae1a4"
INVENTORY="55cdf6900dc39251da303bcb8af7f89915c4062f5a12e7d1947fe9cb279df7cd"
MARKER="dfed60d580da053bb41f9e8780679fd4721b43b68685b0ba5d0a338ba6e38a05"
COUNT=3770
CHANGES={
    "product/index.html":"2e39f5c71640de3ef958b19d20a1abe8de80ca352fa44c6ad23288929eca7c7b",
    "product/client.css":"9afa9d35cdb1cf92f68707645d8841e043681c2376e8afe569053932aa7c99d5",
    "product/product.js":"c2f8c4088dcb0e3837f4088945b08dca5402dbba101eadc8763355b9bbb2a1d7",
}
TEST=Path("scripts/test_greenfield_product.py")
TEST_BLOB="ff4ebbf3eddd3c5b7c4574f8c74907003320312b"


def require(condition, context):
    if not condition:
        raise RuntimeError(context)


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def inventory(root):
    return {p.relative_to(root).as_posix():file_sha(p) for p in root.rglob("*") if p.is_file()}


def restore(archive, root):
    require(file_sha(archive)==TAR,"exact guarded #712 tar")
    with tarfile.open(archive,"r:") as packed:
        require(all(m.isfile() or m.isdir() for m in packed),"regular public tar entries only")
        packed.extractall(root,filter="data")
    before=inventory(root)
    encoded=json.dumps(before,sort_keys=True,separators=(",",":")).encode()
    require(len(before)==COUNT and hashlib.sha256(encoded).hexdigest()==INVENTORY,"sealed public inventory")
    marker=root/"regulatory-delivery.json"
    require(before["regulatory-delivery.json"]==MARKER,"sealed delivery marker")
    data=json.loads(marker.read_bytes())
    require((data["source_commit"],data["workflow_run"],data["runtime_manifest_sha256"])==(BASE,RUN,MANIFEST),"locked release identity")
    return before


def overlay(root,before,checkout=ROOT):
    require(set(CHANGES)<=before.keys(),"overlay must replace existing assets")
    for name,digest in CHANGES.items():
        source=checkout/name
        require(file_sha(source)==digest,"exact mobile candidate "+name)
        (root/name).write_bytes(source.read_bytes())
    after=inventory(root)
    require(after==before|CHANGES and {n for n in before if before[n]!=after[n]}==set(CHANGES),"only exact mobile assets changed")
    body=(checkout/TEST).read_bytes()
    git_blob=hashlib.sha1(("blob "+str(len(body))+"\0").encode()+body).hexdigest()
    require(git_blob==TEST_BLOB,"exact seven-width browser test")
    test=root/TEST
    test.parent.mkdir(exist_ok=True)
    require(not test.exists(),"test must not replace a runtime file")
    test.write_bytes(body)
    return test


def main():
    out=Path(os.environ["RUNNER_TEMP"])
    with tempfile.TemporaryDirectory(dir=out) as folder:
        root=Path(folder)
        before=restore(out/"portfolio-sealed/artifact.tar",root)
        test=overlay(root,before)
        subprocess.run([sys.executable,str(test)],cwd=root,check=True)
        report=out/"greenfield-product-evidence"/"report.json"
        data=json.loads(report.read_bytes())
        require(data["status"]=="PASS" and data["widths"]==[390,768,1024,1440,1920,2560,3440],
                "all seven candidate widths")
        sample=report.with_name("390-organization-regulatory-summary-mobile.png")
        require(sample.is_file(),"actual mobile regulatory summary capture")
        proof=dict(status="PASS",base=BASE,run=RUN,archive=TAR,inventory=INVENTORY,
                   files=COUNT,unchanged=COUNT-len(CHANGES),overlays=CHANGES, test_blob=TEST_BLOB,
                   report_sha256=file_sha(report),mobile_capture_sha256=file_sha(sample),
                   public_promotion=False)
        (out/"portfolio-restored-receipt.json").write_text(json.dumps(proof,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
