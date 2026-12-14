"""Restore the exact public #681 archive for read-only candidate qualification."""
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
BASE = "b17a1c2ce8e0f9c3e1ba5e61c11aca8bc53d6fc4"
RUN = "49388721498"
ARCHIVE = "328ac7657e6dd9c619b17554454438d3cc94f782873aeaf69782f91193ab3320"
FILES = "bafdbe28e5ab8cb8a9a30fc2ee665ce5f6166ca1a40b9625214ff58d8e901a4a"
OVERLAYS = {
    "product/product.css": "76f6799e84f35b7af6b77f04e5c1cf0803f7d1a687957840cea672a8434df0fc",
    "product/product.js": "61d2a088713c6b0f1e3c5f69806df2712ef599f44683ec639f490cc0136f5de1",
    "product/index.html": "68d43ffec2f6c9f48eb3b6d3a7e5de8e639a72de1a25c20a36ccb409d333afa6",
}
SUITES = {
    "scripts/check_water_evidence.py": "7b5500da0d69965dac4c2c7e50ad3a3a1b69956d237fdb76cf44afaeb77a4922",
    "scripts/verify_property_topics.py": "986c126643413cb20d037631afe16d3f75583b0c938a0a0faee158f94071e8fe",
    "research/verify-hospital-water-guidance-20261214.mjs": "90df7eac5066268afccea10e6dd8e05b6458c034135e3a7db2834be2a51dd4f3",
    "tests/verify_snf_expenses.mjs": "f63a46dc46c7f56ee7f0b4f6255367dbfd72462b24ba12f10c7e3748b09a1c99",
    "scripts/check_snf_expenses.py": "17878e046fde80a256b542f3501aff6b24930aa68089e238e1a8c0c36e2f4ec8",
    "tests/verify_original_citation_rows.mjs": "9f49d85657e2b7c27c6ec71f2775ca0998010a7628ebd958354fec73acd423b3",
    "scripts/check_original_citations.py": "1e996736aeeeca97d14d962afa7bc2940a74709b58ad087984a77f1d17bd8542",
    "tests/verify_reported_address_research.mjs": "f293a2bcfeac127afb1b7c56e673fcf34173d3eef7c28a22169a0e433a118216",
    "tests/verify_hospital_fiscal_detail.mjs": "90278135fcedca40d0f6c20e8df5f4766ad1c6498e1211bf04df1c874d87e3ad",
    "scripts/check_nursing_review.py": "750ede575755f13a221710e240d39305843a327d34adccb6485023e87b1872b4",
    "scripts/check_hospital_property.py": "fc087d43a9ad632842056ec8774d0e72d59d72f28cfb5e81c0eb7be87209d454",
    "scripts/test_greenfield_product.py": "626dad2d5f6d2aa9c2d593903e9a41d2fac8fe99519f6ac7d947726f26b7e406",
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
    require(len(old) == 3766 and sha256(json.dumps(old, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == FILES,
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
        subprocess.run(["node", "research/verify-hospital-water-guidance-20261214.mjs",str(root)],cwd=ROOT,check=True)
        subprocess.run([sys.executable, "-m", "scripts.verify_property_topics", str(root)],cwd=ROOT,check=True)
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
                     files=3766, overlays=OVERLAYS, suites=SUITES, public_promotion=False)
        (out/"portfolio-restored-receipt.json").write_text(json.dumps(proof, sort_keys=True)+"\n")


if __name__ == "__main__":
    main()
