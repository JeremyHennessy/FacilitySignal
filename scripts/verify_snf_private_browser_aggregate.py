"""Independently verify the one approved FacilitySignal cost-report test.

This is an offline reviewer. Feed it GitHub's run, attempt jobs and artifact
metadata independently from the ZIP. It never calls Actions, Azure or CMS.
It must not receive the restored runtime or any raw financial records.
"""
import argparse
import hashlib
import io
import json
import re
import stat
import sys
import zipfile
import zlib
from datetime import datetime
from pathlib import Path

REPOSITORY = "JeremyHennessy/FacilitySignal"
WORKFLOW_ID = 450312471
REPOSITORY_ID = 1472106767
WORKFLOW = ".github/workflows/snf-private-browser-qualification.yml"
EXPECTED_MAIN = "b03ec1736483eaea2c461ffabc594d0fa2b35d0b"
ARTIFACT = "snf-private-browser-aggregate-only"
MEMBER = "snf-private-browser-aggregate.json"
SHA = re.compile(r"[0-9a-f]{64}\Z")
MAX_ZIP = 65536
MAX_JSON = 4096
MAX_GITHUB = 1048576
CHECKS = [
    "positive", "missing", "no_cohort", "mismatched_report",
    "disabled_without_pin", "exact_historical_period", "exact_return",
    "individual_brief", "combined_nursing_brief", "mixed_brief",
    "source_csv_parity", "public_share_isolated_with_private_preview_pin",
]
STEPS = (
    "Require exact trusted main and clean checkout",
    "Restore existing admitted runtime and stage exact private projection (read only)",
    "Execute exact private browser and CSV checks without Azure credentials",
    "Remove isolated runtime and downloaded evidence before artifact handling",
    "Run actions/upload-artifact@v4",
)

class Refused(ValueError):
    """Only a fixed reason code is safe to show."""

def require(value, code):
    if not value:
        raise Refused(code)

def records(v):
    return isinstance(v, list) and all(isinstance(r, dict) for r in v)

def integer(x):
    return type(x) is int and x > 0

def same_str(x, y):
    return type(x) is str and x == y

def only_zero(x):
    return type(x) is int and x == 0

def mapping(x):
    return x if isinstance(x, dict) else {}

def has_sha(x):
    return type(x) is str and SHA.fullmatch(x) is not None

def clock(value):
    require(isinstance(value, str) and value.endswith("Z"), "BAD_TIMESTAMP")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise Refused("BAD_TIMESTAMP") from None

def parse_json(b, cap=MAX_JSON):
    require(isinstance(b, bytes) and 0 < len(b) <= cap, "JSON_SIZE")
    def strict(pairs):
        answer = {}
        for k, v in pairs:
            require(k not in answer, "DUPLICATE_KEY")
            answer[k] = v
        return answer
    def bad_constant(_):
        raise Refused("BAD_JSON")
    try:
        d = json.loads(b.decode("utf-8"), object_pairs_hook=strict, parse_constant=bad_constant)
    except Refused:
        raise
    except (UnicodeError, ValueError, RecursionError):
        raise Refused("BAD_JSON") from None
    require(isinstance(d, dict), "JSON_NOT_OBJECT")
    return d

def read_member(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries = z.infolist()
            require(len(entries) == 1 and entries[0].filename == MEMBER
                    and entries[0].orig_filename == MEMBER and not z.comment, "ZIP_CONTENTS")
            x = entries[0]
            mode = stat.S_IFMT(x.external_attr >> 16)
            require(not x.is_dir() and mode in (0, stat.S_IFREG) and not x.flag_bits & 1
                    and x.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    and 0 < x.file_size <= MAX_JSON and not x.comment, "UNSAFE_ZIP_ENTRY")
            with z.open(x) as src:
                body = src.read(MAX_JSON + 1)
                require(len(body) == x.file_size, "ZIP_ENTRY_LENGTH")
    except Refused:
        raise
    except (zipfile.BadZipFile, ValueError, EOFError, OSError, RuntimeError, zlib.error):
        raise Refused("BAD_ZIP") from None
    return parse_json(body)

def verify(run, jobs, artifacts, data, current_main):
    require(current_main == EXPECTED_MAIN, "MAIN_MOVED")
    require(all(isinstance(x, dict) for x in (run, jobs, artifacts)), "BAD_METADATA")
    run_id = run.get("id")
    require(integer(run_id) and run.get("workflow_id") == WORKFLOW_ID
            and run.get("path") == WORKFLOW and run.get("event") == "workflow_dispatch"
            and mapping(run.get("actor")).get("login") == "JeremyHennessy"
            and mapping(run.get("triggering_actor")).get("login") == "JeremyHennessy"
            and mapping(run.get("repository")).get("full_name") == REPOSITORY
            and mapping(run.get("head_repository")).get("full_name") == REPOSITORY
            and run.get("head_branch") == "main" and run.get("head_sha") == EXPECTED_MAIN,
            "WRONG_RUN_IDENTITY")
    require(type(run.get("run_attempt")) is int and run["run_attempt"] == 1
            and run.get("status") == "completed" and run.get("conclusion") == "success",
            "RUN_NOT_ACCEPTABLE")

    all_jobs = jobs.get("jobs")
    require(records(all_jobs) and len(all_jobs) == jobs.get("total_count") == 1, "JOB_SET")
    job = all_jobs[0]
    require(job.get("name") == "private_browser" and integer(job.get("id"))
            and job.get("run_id") == run_id and job.get("head_sha") == EXPECTED_MAIN
            and type(job.get("run_attempt")) is int and job["run_attempt"] == 1
            and job.get("status") == "completed" and job.get("conclusion") == "success",
            "WRONG_JOB")
    steps = job.get("steps")
    require(records(steps), "STEP_SET")
    selected = []
    for name in STEPS:
        ms = [x for x in steps if x.get("name") == name]
        require(len(ms) == 1 and ms[0].get("status") == "completed"
                and ms[0].get("conclusion") == "success" and integer(ms[0].get("number")),
                "REQUIRED_STEP_NOT_PASSED")
        selected.append(ms[0])
    ns = [s["number"] for s in selected]
    require(ns == sorted(set(ns)), "STEP_ORDER")
    time_pairs = [(clock(s.get("started_at")), clock(s.get("completed_at"))) for s in selected]
    require(all(a <= b for a, b in time_pairs)
            and all(a[1] <= b[0] for a, b in zip(time_pairs, time_pairs[1:])), "STEP_TIME_ORDER")

    raw = artifacts.get("artifacts")
    require(records(raw) and len(raw) == artifacts.get("total_count") == 1, "ARTIFACT_SET")
    item = raw[0]
    parent = mapping(item.get("workflow_run"))
    rid = mapping(run["repository"]).get("id")
    require(rid == REPOSITORY_ID and mapping(run["head_repository"]).get("id") == rid
            and integer(item.get("id")) and item.get("name") == ARTIFACT
            and item.get("expired") is False and parent.get("id") == run_id
            and parent.get("head_branch") == "main" and parent.get("head_sha") == EXPECTED_MAIN
            and parent.get("head_repository_id") == rid == parent.get("repository_id"),
            "WRONG_ARTIFACT_PROVENANCE")
    created = clock(item.get("created_at"))
    require(time_pairs[-2][1] <= created <= time_pairs[-1][1], "ARTIFACT_BEFORE_CLEANUP_OR_WRONG_UPLOAD")
    require(isinstance(data, bytes) and 0 < len(data) <= MAX_ZIP
            and integer(item.get("size_in_bytes")) and item["size_in_bytes"] == len(data),
            "ARTIFACT_SIZE")
    digest = hashlib.sha256(data).hexdigest()
    require(item.get("digest") == "sha256:" + digest, "ARTIFACT_DIGEST")

    receipt = read_member(data)
    fields = {
        "status", "commit", "run", "attempt", "projection_sha256", "staging_receipt_sha256",
        "trusted_delivery_receipt_sha256", "reports", "widths", "checks", "azure_writes",
        "publisher_downloads", "public_serving_allowed", "native_accepted",
    }
    require(set(receipt) == fields, "RECEIPT_SCHEMA")
    require(receipt["status"] == "PASS_PRIVATE_SCOPED_BROWSER"
            and same_str(receipt["commit"], EXPECTED_MAIN) and same_str(receipt["run"], str(run_id))
            and same_str(receipt["attempt"], "1"), "RECEIPT_WRONG_RUN")
    require(receipt["projection_sha256"] == "ce2d72f7e76a7a5d6543deeed4c440816d90d898b4b835a31691c1c851b49016"
            and receipt["trusted_delivery_receipt_sha256"] == "b05a98bcfe47c88d8823063ec5811f293b244d5f6967b4dd6214851812604e9b"
            and has_sha(receipt["staging_receipt_sha256"]), "RECEIPT_SOURCE_PIN")
    require(type(receipt["reports"]) is int and receipt["reports"] == 13408
            and type(receipt["widths"]) is list and all(type(x) is int for x in receipt["widths"])
            and receipt["widths"] == [390, 1440] and receipt["checks"] == CHECKS,
            "RECEIPT_CHECK_MATRIX")
    require(receipt["public_serving_allowed"] is False and receipt["native_accepted"] is False
            and only_zero(receipt["azure_writes"]) and only_zero(receipt["publisher_downloads"]),
            "RECEIPT_BOUNDARY")
    return {
        "status": "VERIFIED_PRIVATE_QUALIFICATION_ONLY",
        "run_id": run_id, "attempt": 1, "artifact_id": item["id"],
        "artifact_sha256": digest, "commit": EXPECTED_MAIN,
        "reports": 13408, "widths": [390, 1440], "checks": len(CHECKS),
        "public_serving_allowed": False, "native_accepted": False,
    }

def read_limited(path, cap):
    with Path(path).open("rb") as f:
        value = f.read(cap + 1)
    require(len(value) <= cap, "INPUT_SIZE")
    return value

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("run", "jobs", "artifacts", "zip", "main"):
        p.add_argument("--" + name, required=True)
    a = p.parse_args(argv)
    try:
        d = [parse_json(read_limited(x, MAX_GITHUB), MAX_GITHUB) for x in (a.run, a.jobs, a.artifacts)]
        result = verify(*d, read_limited(a.zip, MAX_ZIP), a.main)
    except (Refused, OSError) as e:
        reason = str(e) if isinstance(e, Refused) else "INPUT_UNREADABLE"
        print(json.dumps({"status": "REFUSED", "reason": reason}, sort_keys=True))
        return 2
    print(json.dumps(result, sort_keys=True))
    return 0

if __name__ == "__main__":
    sys.exit(main())
