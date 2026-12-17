"""Restore only the sealed public #754 bundle and qualify the exact #756 overlay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "4d87680fa3f7854b365bd5f15ce890d905ab0fd0868e0263039b221c36728a58"
BASE = "b3fcd151f320076b6debbe14dfc9ea9dba56f209"
RUN = "49971564296"
ASSETS = {
    "product/index.html": "49acaf0d775629d4f0b267b617e6c760e87982d1",
    "product/product.js": "5bb5b5ed690884c37ad5830d9c9167d7919e6689dbca9e60a80c698e427887d4",
}
WIDTHS = [390, 768, 1024, 1440, 1920, 2560, 3440]


def ready(artifact, root, candidate=ROOT):
    with artifact.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("Wrong exact #754 public Pages tar")
    with tarfile.open(artifact) as tar:
        if any(not (m.isfile() or m.isdir()) for m in tar.getmembers()):
            raise ValueError("Non-regular entry in public artifact")
        tar.extractall(root, filter="data")
    p = json.loads((root / "regulatory-delivery.json").read_bytes())
    if (p["source_commit"], p["workflow_run"]) != (BASE, RUN):
        raise ValueError("Wrong source commit or run")
    if len([f for f in root.rglob("*") if f.is_file()]) != 3783:
        raise ValueError("Wrong public artifact file population")
    for path, expected in ASSETS.items():
        body = (candidate / path).read_bytes()
        got = (hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest()
               if path.endswith(".html") else hashlib.sha256(body).hexdigest())
        if got != expected:
            raise ValueError(f"Wrong reviewed candidate asset: {path}")
        (root / path).write_bytes(body)
    scripts = root / "scripts"
    scripts.mkdir()
    for name in ("test_greenfield_product.py", "hha_browser_fixture.py"):
        shutil.copyfile(candidate / "scripts" / name, scripts / name)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("artifact", type=Path)
    args = cli.parse_args()
    out = Path(os.environ["RUNNER_TEMP"])
    with tempfile.TemporaryDirectory(dir=out) as directory:
        root = Path(directory)
        ready(args.artifact, root)
        subprocess.run([sys.executable, str(root / "scripts/test_greenfield_product.py")],
                       cwd=root, check=True)
    report = (out / "greenfield-product-evidence/report.json").read_bytes()
    value = json.loads(report)
    if (value["mode"], value["widths"], value["status"]) != ("candidate", WIDTHS, "PASS"):
        raise ValueError("Seven-width restored candidate browser gate did not pass")
    for width in (390, 1440):
        if not list((out / "greenfield-product-evidence").glob(f"{width}-icf-reduced-exact-observation.png")):
            raise ValueError(f"Missing exact ICF-IID observation capture at {width}px")
    receipt = {"status": "PASS", "base": BASE, "run": RUN, "public_tar_sha256": ARCHIVE,
               "candidate_assets": ASSETS, "browser_report_sha256": hashlib.sha256(report).hexdigest(),
               "widths": WIDTHS, "production_changed": False}
    (out / "portfolio-restored-receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")


if __name__ == "__main__":
    main()
