"""Read-only candidate #724 check on an exact sealed public Pages bundle."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import subprocess
import sys
import tarfile
import tempfile

from scripts.qualify_organization_drillthrough_restore import file_sha, inventory, require
from scripts.qualify_distribution_date_restore import PUBLIC_WATER, WIDTHS

ROOT = Path(__file__).resolve().parents[1]
BASE = "dae40d1b64cdb26ceba327e2ef06592a234629ab"
RUN = "49647494143"
TAR = "ee157a549ce46c42ad107f75411f5e8ea8a36f8d4c527b7334c1cbc893b57883"
INVENTORY = "d23bb6ea0c4dab722b6ccda5abc6b8bc2bcc3344a8e2423e26b93c57536ef8f2"
MARKER = "9a941049fe9834a589f060e56c35d8fb310ac1a6ef6452ef8b6a73b13167742b"
MANIFEST = "46412e2f32e43484eb15af1b74b8a52e98c2999ee68de6f5fd1e181f087c6008"
COUNT = 3782
CHECK = "ae2b5f7fed2bdcac321d4b1aa3b854e0238e544bdf6fdbcbfb935b1f56307267"
ASSETS = {
    "product/index.html": "d6ece2aff48b15a67ea6ece91e4d1b7f8578c3046bc009ec41ab064d83c7312a",
    "product/product.js": "0f514e2b81a3c6a0cfef4a5f0925db875c8e2d373759b2c29314445cc727a251",
}


def restore_overlay(archive, workspace, checkout=ROOT):
    require(file_sha(archive)==TAR, "exact sealed Pages tar")
    with tarfile.open(archive, "r:") as bundle:
        members = bundle.getmembers()
        require(all(entry.isfile() or entry.isdir() for entry in members), "only regular data entries")
        names = [PurePosixPath(entry.name) for entry in members if entry.isfile()]
        require(len(names)==COUNT==len(set(names)), "unique public file entries")
        bundle.extractall(workspace, filter="data")
    before = inventory(workspace)
    encoded = json.dumps(before,sort_keys=True,separators=(",",":")).encode()
    require(len(before)==COUNT and hashlib.sha256(encoded).hexdigest()==INVENTORY, "sealed inventory")
    marker=workspace/"regulatory-delivery.json"
    require(file_sha(marker)==MARKER, "sealed marker")
    subject=json.loads(marker.read_bytes())
    require((subject["source_commit"],subject["workflow_run"],subject["runtime_manifest_sha256"])==
            (BASE,RUN,MANIFEST), "exact public base")
    require(file_sha(checkout/"scripts/check_water_evidence.py")==CHECK, "reviewed water test bytes")
    for name,digest in ASSETS.items():
        require(name in before and before[name]!=digest and file_sha(checkout/name)==digest, "exact candidate asset "+name)
        (workspace/name).write_bytes((checkout/name).read_bytes())
    require(inventory(workspace)==before|ASSETS, "no differences beyond the two candidate assets")
    return before


def main():
    require(os.environ.get("GITHUB_EVENT_NAME")=="pull_request" and not os.environ.get("AZURE_STORAGE_KEY"),
            "unprivileged PR qualification")
    out=Path(os.environ["RUNNER_TEMP"])
    evidence=out/"archive-provenance-evidence"
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        workspace=Path(tmp)
        restore_overlay(out/"portfolio-sealed/artifact.tar",workspace)
        subprocess.run([sys.executable,"-m","scripts.check_water_evidence","--runtime",str(workspace),
                        "--out",str(evidence)],cwd=ROOT,check=True)
    report=evidence/"water-review.json"
    result=json.loads(report.read_bytes())
    require(result["status"]=="PASS" and result["mode"]=="prepared" and result["widths"]==WIDTHS and result["ordinary_utm_warm"] is True
            and result["water_sha256"]==PUBLIC_WATER and result["summary"]["distribution"]==18152, "seven browsers and existing September scope")
    shots={str(w):file_sha(evidence/f"{w}-water-historical-supply.png") for w in WIDTHS}
    receipt=dict(status="PASS",public_promotion=False,base=BASE,run=RUN,tar_sha256=TAR,inventory_sha256=INVENTORY,
                 unchanged_files=COUNT-len(ASSETS),overlays=ASSETS,test_sha256=CHECK,browser_report_sha256=file_sha(report),
                 archive_captures=shots)
    (out/"archive-provenance-restored-receipt.json").write_text(json.dumps(receipt,sort_keys=True)+"\n")


if __name__=="__main__":
    main()
