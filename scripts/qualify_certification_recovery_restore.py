"""Restore only sealed public #756 and verify the exact #758 registry recovery."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = "de055d4ebf4ad8d179b06e3d71ae3577a4968719ffbf581dc18e76b3174b98b6"
BASE = "c0958263ce7055a020d2be81de1c5295cb0fcea7"
RUN = "49988484512"
ASSETS = {
    "product/index.html": "7ff7375b250904a1dae98e378cfc88170911fc84",
    "product/product.js": "5831545ccc0f1923879a4688128481fff7dee15d30203e8d5157b9b4206cd554",
}
WIDTHS = [390, 768, 1024, 1440, 1920, 2560, 3440]


def ready(artifact, root, candidate=ROOT):
    with artifact.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE:
            raise ValueError("Wrong exact #756 public Pages tar")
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
    for name, expected in {
        "test_greenfield_product.py": "2f5f9f1d2eaccded3654c1ccded1ae7befc721f1",
        "hha_browser_fixture.py": "da22c672e1b520b084f083914c81bc34b9c29f74",
    }.items():
        body = (candidate / "scripts" / name).read_bytes()
        if hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest() != expected:
            raise ValueError(f"Wrong reviewed candidate test dependency: {name}")
        (scripts / name).write_bytes(body)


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
        if not list((out / "greenfield-product-evidence").glob(f"{width}-clia-registry-dossier.png")):
            raise ValueError(f"Missing exact CLIA registry return capture at {width}px")
    if not any(x.get("width") == 390 for x in value["clia_checks"]):
        raise ValueError("Missing 390px exact CLIA check")
    receipt = {"status": "PASS", "base": BASE, "run": RUN, "public_tar_sha256": ARCHIVE,
               "candidate_assets": ASSETS, "browser_report_sha256": hashlib.sha256(report).hexdigest(),
               "widths": WIDTHS, "production_changed": False}
    (out / "portfolio-restored-receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")


if __name__ == "__main__":
    main()
