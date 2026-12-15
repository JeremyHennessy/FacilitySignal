"""Qualify the exact #717 date filters on the unchanged public #712 source edition."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from scripts.qualify_organization_mobile_restore import (
    BASE, ROOT, RUN, TAR, INVENTORY, COUNT, require, file_sha, inventory, restore,
)

CHANGES = {
    "product/client.css": "9afa9d35cdb1cf92f68707645d8841e043681c2376e8afe569053932aa7c99d5",
    "product/index.html": "d0cf1513e9952ab69f9adbb3d6e4a83b254d31f5af0ac07a4df9498f71a4d19e",
    "product/product.js": "2382b3747496f6ace57b43bcc0decf2e5141f4732cae3ab65cd5063a889810c2",
}
TEST = "scripts/check_water_evidence.py"
TEST_SHA = "d75571070dcaf48bfe25e078e738b9e97be3cca64d8a4a47f79f62cdc9a0096a"
PUBLIC_WATER = "2044e2a4d1ee3f8fb16d92f728cde8b181ab28859f40c80e11efae6903bdc6fc"
WIDTHS = [390, 768, 1024, 1440, 1920, 2560, 3440]


def overlay(runtime, before, checkout=ROOT):
    require(set(CHANGES) <= before.keys(), "replace existing public assets only")
    require(file_sha(checkout / TEST) == TEST_SHA, "exact admitted-edition browser checks")
    for name, expected in CHANGES.items():
        source = checkout / name
        require(file_sha(source) == expected, "exact combined candidate asset: " + name)
        (runtime / name).write_bytes(source.read_bytes())
    after = inventory(runtime)
    require(after == before | CHANGES and
            {name for name in before if before[name] != after[name]} == set(CHANGES),
            "only three application overlays; no source file changed")


def main():
    out = Path(os.environ["RUNNER_TEMP"])
    evidence = out / "distribution-date-evidence"
    with tempfile.TemporaryDirectory(dir=out) as folder:
        runtime = Path(folder)
        before = restore(out / "portfolio-sealed" / "artifact.tar", runtime)
        overlay(runtime, before)
        subprocess.run([sys.executable, "-m", "scripts.check_water_evidence",
                        "--runtime", str(runtime), "--out", str(evidence)],
                       cwd=ROOT, check=True)
        report = evidence / "water-review.json"
        data = json.loads(report.read_bytes())
        require(data["status"] == "PASS" and data["mode"] == "prepared" and
                data["widths"] == WIDTHS and data["ordinary_utm_warm"] is True and
                data["water_sha256"] == PUBLIC_WATER and
                data["summary"]["distribution"] == 18152,
                "all seven widths, two entry paths, exact real public distribution edition")
        captures = {
            str(width): file_sha(evidence / f"{width}-water-supply-reported-date.png")
            for width in WIDTHS
        }
        receipt = dict(status="PASS", base=BASE, run=RUN, archive=TAR,
                       inventory=INVENTORY, files=COUNT, unchanged=COUNT-len(CHANGES),
                       overlays=CHANGES, browser_checks_sha256=TEST_SHA, water=PUBLIC_WATER,
                       report_sha256=file_sha(report), date_captures=captures,
                       public_promotion=False)
        (evidence / "distribution-date-restore-receipt.json").write_text(
            json.dumps(receipt, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
