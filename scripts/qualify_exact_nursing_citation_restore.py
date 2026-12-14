"""Exact public Pages restore entry point for the nursing citation-link candidate.

The default is archive/overlay preflight ONLY. The explicit --run-browser mode
runs the existing full Playwright test in the restored public runtime. This
script never deploys, fetches credentials, or fetches another archive.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BASE = "eee04f860db5bf385b8f6dc904c9cea84d56ae26"
RUN = "49323793967"
TAR = "3a2e6046b46987ffb07a0b2a1b1c9a653bcc0cf1c7fc425f95ac0790840fe651"
MARKER = "53194f246f08d4f72e32ab6829668c1813bff733a13dca7c851f91f541641ac2"
MANIFEST = "89d99d059b7440369fadfbba8c0bc72ba001e1de5b374c11ad2b8cf6ee6ef328"
TAR_SIZE = 717690880
PAYLOAD = 714763583
FILES = 3763
BASE_ASSETS = {
    "product/product.js": "45ff9df90d71aca6a69e5bfd8580a2e2f88056a2dac891dec12534db91af3fcc",
    "product/index.html": "db63121840134031ee19ba79e3278a1c210072126a38fa92978c1e2bb5f5accf",
    "product/product.css": "aa856c3a096cb356dbc2640ad2cf4362f5f8d8d8d1f25f31a8c30a8802eee512",
    "product/client.css": "bdac91da2e1457f36ea904a0eac0b5496e556c9a09c8a2d9d1cb7e5245a50b40",
    "web/cms-nursing-regulatory/manifest.json": "509b708992019d429e4006c91a63e8e535715d1020a72a686b65cbcecdb2d948",
    "web/cms-nursing-regulatory/shards/AZ-7.json": "3440c283b03e11729ff975831dd6a2853eb31effa249336da74235f66e87fcfb",
    "web/cms-snf-fy2024/contract-personnel.json": "ce2d72f7e76a7a5d6543deeed4c440816d90d898b4b835a31691c1c851b49016",
    "regulatory-delivery.json": MARKER,
}
OVERLAYS = {
    "product/product.js": "122952d21ef9b01cf1a1e5fbfa27b1540838a91677dacdf4ef05112de32a827e",
    "product/index.html": "963795aa627fcbf0da9fdc254552af1f946f29112b01598df8241da99aeb2246",
}
TEST = "d3f2b763aa6775ff7b5b4f071a631d34559ecc69"
NODE_TEST = "beecf05c384afc6df208575b461325ddb3a4813d"
WIDTHS = (390, 768, 1024, 1440, 1920, 2560, 3440)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git_blob(body):
    return hashlib.sha1(f"blob {len(body)}\0".encode() + body).hexdigest()


def restore(archive, runtime):
    require(archive.stat().st_size == TAR_SIZE and digest(archive) == TAR, "exact #678 Pages archive")
    seen = set()
    with tarfile.open(archive, "r:") as tar:
        keep = []
        for member in tar:
            name = member.name.removeprefix("./")
            if name in ("", ".") and member.isdir():
                continue
            path = PurePosixPath(name)
            require(not path.is_absolute() and ".." not in path.parts and name not in seen
                    and (member.isreg() or member.isdir()), "safe unique public artifact member")
            seen.add(name)
            require(not name.startswith(("web/hcris-financial", "product/hcris-financial", "scripts/")),
                    "no private financial or test path in Pages archive")
            if member.isreg():
                keep.append((name, member))
        require(len(keep) == FILES and sum(m.size for _, m in keep) == PAYLOAD, "public archive population")
        for name, member in keep:
            target = runtime / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as source, target.open("xb") as dest:
                shutil.copyfileobj(source, dest)
    require(all(digest(runtime / k) == v for k, v in BASE_ASSETS.items()), "exact original runtime assets")
    marker = json.loads((runtime / "regulatory-delivery.json").read_bytes())
    require(marker["source_commit"] == BASE and marker["workflow_run"] == RUN
            and marker["runtime_manifest_sha256"] == MANIFEST
            and marker["runtime_files_excluding_marker"] == FILES - 1, "exact Pages release identity")
    return {name: digest(runtime / name) for name, _ in keep}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--sealed", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--run-browser", action="store_true")
    args = p.parse_args()
    receipt = args.receipt.resolve()
    receipt.parent.mkdir(parents=True, exist_ok=True)
    report = {"status": "REFUSED", "baseline": BASE, "baseline_workflow": RUN,
              "tar_sha256": TAR, "runtime_manifest_sha256": MANIFEST, "public_promotion": False,
              "executed_full_browser": False}
    try:
        with tempfile.TemporaryDirectory(prefix="fs-exact-citation-") as td:
            runtime = Path(td)
            before = restore(args.sealed, runtime)
            for name, sha in OVERLAYS.items():
                content = (ROOT / name).read_bytes()
                require(hashlib.sha256(content).hexdigest() == sha, "exact candidate overlay " + name)
                (runtime / name).write_bytes(content)
            after = {str(k.relative_to(runtime)): digest(k) for k in runtime.rglob("*") if k.is_file()}
            require(set(before) == set(after) and {k for k in before if before[k] != after[k]} == set(OVERLAYS),
                    "only two intended public runtime files replaced")
            test = (ROOT / "scripts/test_greenfield_product.py").read_bytes()
            node = ROOT / "tests/verify_exact_nursing_finding_query.mjs"
            require(git_blob(test) == TEST and git_blob(node.read_bytes()) == NODE_TEST, "exact candidate tests")
            subprocess.run(["node", str(node), str(runtime / "product/product.js")], check=True)
            report.update(status="PREFLIGHT_PASS_BROWSER_NOT_RUN", files_verified=len(after),
                          overlay_sha256=OVERLAYS, python_test_git_blob=TEST, node_test_git_blob=NODE_TEST)
            if args.run_browser:
                report["status"] = "BROWSER_FAILED"
                test_dir = runtime / "scripts"
                test_dir.mkdir()
                (test_dir / "test_greenfield_product.py").write_bytes(test)
                out = receipt.parent / "citation-browser-evidence"
                out.mkdir()
                env = {**os.environ, "RUNNER_TEMP": str(out)}
                subprocess.run([sys.executable, str(test_dir / "test_greenfield_product.py")],
                               cwd=runtime, env=env, check=True)
                png = out / "greenfield-product-evidence"
                invalid = {str(w): digest(png / f"{w}-nursing-finding-ambiguous.png") for w in WIDTHS}
                report.update(status="PASS", executed_full_browser=True, refusal_frame_sha256=invalid)
    finally:
        receipt.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
