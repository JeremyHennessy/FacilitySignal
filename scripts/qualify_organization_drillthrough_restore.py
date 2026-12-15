"""Read-only qualification of organization drill-through on unchanged admitted public sources."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from scripts.qualify_organization_mobile_restore import (
    BASE, ROOT, RUN, TAR, INVENTORY, COUNT, require, file_sha, inventory, restore,
)
from scripts.qualify_distribution_date_restore import TEST, TEST_SHA, PUBLIC_WATER, WIDTHS

ASSETS = {
    "product/index.html": "d643e54ca60faaa39cc94eb2c297b52de49b982cb28634653e835f16e2b4129f",
    "product/client.css": "9afa9d35cdb1cf92f68707645d8841e043681c2376e8afe569053932aa7c99d5",
    "product/product.js": "1ba2cd9cf4fc78dde6509d493299870b9b3531bcb76fdb021aa3557e9adcc44a",
}
APP = Path("scripts/test_greenfield_product.py")
APP_BLOB = "81f6821bf13e47d46729aa8c69a832a7e51ba604"


def overlay(runtime, before, checkout=ROOT):
    require(set(ASSETS) <= before.keys(), "three existing product assets only")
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
