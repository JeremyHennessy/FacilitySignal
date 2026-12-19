"""Reconcile failed prepare's seal to the prior public artifact + failed checkout."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import tarfile
from zipfile import ZipFile


def digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


failed, accepted, checkout, *optional_runtime = map(Path, sys.argv[1:])
assert digest(failed) == "e24ca09a1c372bab9198ffd5c8f1e1fb3080f67fc312a9519b1646d005af9ccc"
assert digest(accepted) == "030147e45cca87e29433eb152a00f34afea6032ca6cd989256f8bebc62ed47aa"
with ZipFile(failed) as archive:
    seal = json.loads(archive.read("regulatory-pages-manifest.json"))
assert seal["status"] == "STAGED_BLOB_REGULATORY_CANDIDATE"
assert seal["public_promotion"] is False and seal["azure_writes"] == 0
expect = {item["path"]: item for item in seal["files"]}
assert len(expect) == len(seal["files"]) == seal["runtime_files"] == 3782
changed = {"product/index.html", "product/client.css", "product/product.js"}
seen, rebuilt, prior_only = set(), set(), set()
counts = Counter()
scope = lambda p: p.startswith(("web/cms-nursing-regulatory/", "web/public-directory/")) or p == "web/hcris-capacity/snf.json"

with ZipFile(accepted) as archive, archive.open("artifact.tar") as payload:
    with tarfile.open(fileobj=payload, mode="r|") as tar:
        for item in tar:
            if not item.isfile():
                continue
            path = item.name.removeprefix("./")
            assert path not in seen
            seen.add(path)
            prior = tar.extractfile(item)
            if path not in expect:
                prior_only.add(path)
                continue
            row = expect[path]
            if path in changed:
                assert row["origin"] == "approved-checkout" and item.size != row["bytes"]
                file = checkout / path
                assert file.stat().st_size == row["bytes"] and digest(file) == row["sha256"]
                counts["checkout_exact"] += 1
            elif optional_runtime and scope(path):
                # Only copy the scoped public bytes read by the unchanged guard.
                raw = prior.read()
                assert item.size == len(raw) == row["bytes"]
                assert hashlib.sha256(raw).hexdigest() == row["sha256"]
                destination = optional_runtime[0] / path
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(raw)
                counts["prior_exact"] += 1
            else:
                assert item.size == row["bytes"] and hashlib.file_digest(prior, "sha256").hexdigest() == row["sha256"]
                counts["prior_exact"] += 1
            rebuilt.add(path)
            counts["web_exact"] += path.startswith("web/")
            counts["guard_input_exact"] += scope(path)
assert prior_only == {"regulatory-delivery.json"}
assert rebuilt == set(expect)
assert counts == {"checkout_exact": 3, "prior_exact": 3779, "web_exact": 3773, "guard_input_exact": 427}
print(json.dumps(dict(counts, complete_failed_seal=len(rebuilt), prior_marker_excluded=True), sort_keys=True))
