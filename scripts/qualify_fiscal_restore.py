"""Restore the exact public #679 archive for read-only candidate qualification."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from build_combined import require, sha

ROOT = Path(__file__).resolve().parents[1]
BASE = "47237054c35733bf25edb3c3480700cd849dd57f"
RUN = "49357994831"
ARCHIVE = "ed902ff3f09b2cfc47717c184d7f9fe06d88118478549ce4c5704eb075c2f4d3"
FILES = "aa15af8b58a4dd560f19bb3e3960d34c2c55813d3f229acdd1ef8c6f4479be83"
OVERLAYS = {
    "product/product.js": "56a249ffcd31a0feb483939134b1b0a26fcaadc71817c22f7431e015dc5f4fdd",
    "product/index.html": "010dc63135873dce1525bf73ef4e5e773ded5b9680a92c45b8d25f0e4956eb11",
}
SUITES = {
    "tests/verify_snf_expenses.mjs": "f63a46dc46c7f56ee7f0b4f6255367dbfd72462b24ba12f10c7e3748b09a1c99",
    "scripts/check_snf_expenses.py": "17878e046fde80a256b542f3501aff6b24930aa68089e238e1a8c0c36e2f4ec8",
    "tests/verify_original_citation_rows.mjs": "9f49d85657e2b7c27c6ec71f2775ca0998010a7628ebd958354fec73acd423b3",
    "scripts/check_original_citations.py": "1e996736aeeeca97d14d962afa7bc2940a74709b58ad087984a77f1d17bd8542",
    "tests/verify_reported_address_research.mjs": "f293a2bcfeac127afb1b7c56e673fcf34173d3eef7c28a22169a0e433a118216",
    "tests/verify_hospital_fiscal_detail.mjs": "90278135fcedca40d0f6c20e8df5f4766ad1c6498e1211bf04df1c874d87e3ad",
    "scripts/check_nursing_review.py": "750ede575755f13a221710e240d39305843a327d34adccb6485023e87b1872b4",
    "scripts/check_hospital_property.py": "fc087d43a9ad632842056ec8774d0e72d59d72f28cfb5e81c0eb7be87209d454",
    "scripts/test_greenfield_product.py": "eebbb837756d4b5e8ad65ad19eb2757c0a90d77ef7f33735f79702ca74987891",
    "tests/verify_exact_historical_report_query.mjs": "97d9bd62c28522446caadae9991a274c8d16c80383a2918b1f7c997b07da429e",
}


def inventory(root):
    return {str(p.relative_to(root)): sha(p) for p in root.rglob("*") if p.is_file()}


def restore(archive, root):
    require(sha(archive) == ARCHIVE, "public Pages archive")
    with tarfile.open(archive, "r:") as tf:
        require(all(m.isfile() or m.isdir() for m in tf), "unexpected tar entry")
        tf.extractall(root, filter="data")
    old = inventory(root)
    require(len(old) == 3765 and sha256(json.dumps(old, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == FILES,
            "public inventory")
    marker = json.loads((root/"regulatory-delivery.json").read_bytes())
    require(marker["source_commit"] == BASE and marker["workflow_run"] == RUN, "release identity")
    for path, digest in {**OVERLAYS, **SUITES}.items():
        require(sha(ROOT/path) == digest, "candidate pin " + path)
    for path in OVERLAYS:
        (root/path).write_bytes((ROOT/path).read_bytes())
    require(inventory(root) == old | OVERLAYS, "only intended product changes")


def main():
    out = Path(os.environ["RUNNER_TEMP"])
    with tempfile.TemporaryDirectory(dir=out) as temp:
        root = Path(temp)
        restore(out/"portfolio-sealed/artifact.tar", root)
        subprocess.run(["node", "tests/verify_reported_address_research.mjs", str(root)], cwd=ROOT, check=True)
        subprocess.run(["node", "tests/verify_hospital_fiscal_detail.mjs", str(root)], cwd=ROOT, check=True)
        subprocess.run(["node", "tests/verify_exact_historical_report_query.mjs", str(root/"product/product.js"),
                        str(root/"web/hcris-capacity/hospital.json")], cwd=ROOT, check=True)
        subprocess.run([sys.executable, "-m", "scripts.check_hospital_property", "--runtime", str(root),
                        "--out", str(out/"hospital-fiscal-evidence")], cwd=ROOT, check=True)
        subprocess.run([sys.executable, "-m", "scripts.check_nursing_review", "--runtime", str(root),
                        "--out", str(out/"nursing-review")], cwd=ROOT, check=True)
        test = root/"scripts/test_greenfield_product.py"
        test.parent.mkdir()
        test.write_bytes((ROOT/"scripts/test_greenfield_product.py").read_bytes())
        subprocess.run([sys.executable, str(test)], cwd=root, check=True)
        proof = dict(status="PASS", baseline=BASE, run=RUN, archive=ARCHIVE, inventory=FILES,
                     files=3765, overlays=OVERLAYS, suites=SUITES, public_promotion=False)
        (out/"portfolio-restored-receipt.json").write_text(json.dumps(proof, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
