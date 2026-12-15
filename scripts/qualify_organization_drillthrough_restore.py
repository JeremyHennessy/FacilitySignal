"""Read-only qualification of organization drill-through on unchanged admitted public sources."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import tarfile
from scripts.qualify_distribution_date_restore import TEST, PUBLIC_WATER, WIDTHS

TEST_SHA="f9fc33372f31213af416ae8e832fc35991e99440dad9e78f4b294ad66fefb84d"
ROOT=Path(__file__).resolve().parents[1]
BASE="120834f729c2aafc58f529b3129912b4aa0218dc"
RUN="49629024395"
TAR="dba62adf17214ccb4ca17f6f49afe6e4974658eb012ccce1d1f49d54068fef43"
MANIFEST="3d82861869ca500b1156cca1d507303ada09b660da27324108524ac2777058a1"
INVENTORY="58ca069ee22c71f449ae2c942fdc9c6a89163468ef6a7df71d4e252076ee45e6"
MARKER="48cdb2c860093968fbff31199392b532a0e4dfeb56f171d8ca057aec2ab7e942"
COUNT=3782
def require(condition, context):
    if not condition:
        raise RuntimeError(context)


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def inventory(root):
    return {p.relative_to(root).as_posix():file_sha(p) for p in root.rglob("*") if p.is_file()}


def restore(archive, root):
    require(file_sha(archive)==TAR,"exact guarded #721 tar")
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


ASSETS = {
    "product/index.html": "fef62580222ffeaab45b5704541d4e0d8b94c5d587f59f61256d5b10ca659b43",
    "product/product.js": "fa58f3c09b10e0d2de6e0005e3fc687689951b5d4fdbf5b1d9ed0a87cb22ccf5",
}
APP = Path("scripts/test_greenfield_product.py")
APP_BLOB = "81f6821bf13e47d46729aa8c69a832a7e51ba604"


def overlay(runtime, before, checkout=ROOT):
    require(set(ASSETS) <= before.keys(), "two existing product assets only")
    app = (checkout / APP).read_bytes()
    app_blob = hashlib.sha1(("blob " + str(len(app)) + "\0").encode() + app).hexdigest()
    require(app_blob == APP_BLOB and file_sha(checkout / TEST) == TEST_SHA,
            "exact reviewed source-facing test bytes")
    for name, digest in ASSETS.items():
        source = checkout / name
        require(file_sha(source) == digest, "exact reconciled asset " + name)
        (runtime / name).write_bytes(source.read_bytes())
    after = inventory(runtime)
    require(after == before | ASSETS and
            {name for name in before if before[name] != after[name]} == set(ASSETS),
            "all public source, legacy, and delivery files byte-identical")
    test = runtime / APP
    require(not test.exists(), "no test overlay on an existing runtime file")
    test.parent.mkdir(exist_ok=True)
    test.write_bytes(app)
    return test


def main():
    out = Path(os.environ["RUNNER_TEMP"])
    water_dir = out / "distribution-date-evidence"
    with tempfile.TemporaryDirectory(dir=out) as directory:
        runtime = Path(directory)
        before = restore(out / "portfolio-sealed" / "artifact.tar", runtime)
        app = overlay(runtime, before)
        subprocess.run([sys.executable, str(app)], cwd=runtime, check=True)
        subprocess.run([sys.executable, "-m", "scripts.check_water_evidence",
                        "--runtime", str(runtime), "--out", str(water_dir)], cwd=ROOT, check=True)
        app_dir = out / "greenfield-product-evidence"
        app_report, water_report = app_dir / "report.json", water_dir / "water-review.json"
        qa, water = (json.loads(report.read_bytes()) for report in (app_report, water_report))
        require(qa["status"] == water["status"] == "PASS" and qa["widths"] == water["widths"] == WIDTHS
                and len(qa["regulatory_checks"]) == 91 and water["ordinary_utm_warm"] is True
                and water["water_sha256"] == PUBLIC_WATER and water["summary"]["distribution"] == 18152,
                "seven widths, exact statutory source evidence, and existing NYC date filter")
        captures = {}
        for width in (390, 1440):
            img = app_dir / f"{width}-organization-member-exact-family.png"
            captures[str(width)] = file_sha(img)
        water_captures = {str(w): file_sha(water_dir / f"{w}-water-supply-reported-date.png") for w in WIDTHS}
        receipt = dict(status="PASS", base=BASE, run=RUN, archive=TAR, inventory=INVENTORY,
                       files=COUNT, unchanged=COUNT-len(ASSETS), overlays=ASSETS, app_test=APP_BLOB,
                       water=PUBLIC_WATER, app_report_sha256=file_sha(app_report),
                       water_report_sha256=file_sha(water_report), captures=captures,
                       water_captures=water_captures, public_promotion=False)
        (out / "organization-drillthrough-restored-receipt.json").write_text(
            json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
