"""Offline PR-only UI contract. Fictitious amounts, no artifacts or delivery access."""
import hashlib
import json
import os
from pathlib import Path
import random
import shutil
from tempfile import TemporaryDirectory
from unittest.mock import patch

from build_combined import require
from scripts import check_snf_public_runtime as test
from scripts import snf_public_admission as snf


def main():
    require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request" and
            not os.environ.get("AZURE_STORAGE_KEY"), "unprivileged PR test only")
    pin, capacity = snf.policy()
    reports = sorted(capacity["records"], key=lambda r:r["report_key"])
    random.Random(42).shuffle(reports)
    # Only test values in a temporary copy. Never attach captures, files or reports.
    rows = [dict(**{k:x[k] for k in snf.delivery.q.KEYS}, contract_labor_usd=100+i%10 if i<10003 else None)
            for i,x in enumerate(reports)]
    pack = dict(form="snf",version=1,scope=snf.delivery.q.SCOPE,records=sorted(rows,key=lambda r:r["report_key"]))
    raw = (json.dumps(pack, sort_keys=True, separators=(",",":"))+"\n").encode()
    digest = hashlib.sha256(raw).hexdigest()
    require(digest != snf.delivery.SHA, "fixture must not pass release pin")
    fixture = dict(pin, projection_sha256=digest, projection_bytes=len(raw))
    with TemporaryDirectory() as stage:
        path = Path(stage)
        tree = path / "test-only"
        tree.mkdir()
        (tree / "web").mkdir()
        target = tree / snf.PATH
        target.parent.mkdir()
        target.write_bytes(raw)
        for item in (snf.ROOT / "web").iterdir():
            (tree / "web" / item.name).symlink_to(item, target_is_directory=item.is_dir())
        shutil.copytree(snf.ROOT / "product", tree / "product")
        js = tree / "product/product.js"
        src = js.read_text()
        require(src.count(snf.delivery.SHA) == 1, "one test pin")
        js.write_text(src.replace(snf.delivery.SHA,digest))
        with test.site(tree) as base, patch.object(test.checks, "SHA", digest), \
             patch.object(snf,"validate_public_bytes", lambda b:snf.delivery.q.validate_delivery_bytes(b,capacity,fixture)):
            cases = test.oracle(base)
            with test.sync_playwright() as pw, pw.chromium.launch(headless=True) as browser:
                for width in (390,1440):
                    for q in ("", "?utm_source=chatgpt.com"):
                        test.inspect(browser, width, base, path, cases, q)
    print("Synthetic rendering and CSV contract passed. No actual monetary values used.")


if __name__ == "__main__":
    main()
