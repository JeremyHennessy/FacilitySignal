"""Read-only Pages admission of a derived 22-field FY2024 hospital statement."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path

from scripts import hospital_fiscal_detail as detail
from scripts import hospital_statement_projection as statement

base = detail.base
hp = base.hp
require = detail.require
ROOT = base.ROOT
POLICY = "research/hospital_fiscal_detail_admission_20261214.json"
DECISION = "e0a6906da0d3fc50f69acbca2f0f0874e786b37115ee4309a6959ad27c9217c4"
RECEIPT = base.RECEIPT
PROJECTION = "6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36"
ORIGIN = "verified-hospital-fiscal-detail"
DIRECTORY = "web/cms-hospital-fiscal-detail/"
PINS = [
    {
        "path": "statement.json",
        "sha256": "6a4aacb73dfd4fb9e1e4c7036869fc4e56b7981206c2ab7bafc38a98993a1b36",
        "bytes": 768498
    }
]
FILES = [dict(p, origin=ORIGIN, path=DIRECTORY+p["path"]) for p in PINS]
LINEAGE = dict(decision_sha256=DECISION, receipt_sha256=RECEIPT, projection_sha256=PROJECTION,
               components=PINS, reports=3561, provider_records=3508, measures=22, reported_amounts=61138)


def policy(root=ROOT):
    path = root/POLICY
    require(path.is_file() and not path.is_symlink() and base.sha(path) == DECISION, "fiscal policy")
    d = hp.decode(path.read_bytes())
    b = d["measurement"]
    source = base.policy(root)["proofs"][1]
    scope = root/"research/operating_statement_source_scope_20261214.json"
    require(base.sha(scope) == d["source_scope_sha256"] ==
            "bc95caffd9b733c5362727af3fa6a01804de0b0497a7c85ae08ccfcfc4b6e0a8"
            and hp.decode(scope.read_bytes())["projection_schema"] == d["fields"] == statement.header()
            and d["currency"] == "USD" and d["approved"] is True and d["scope"] == FILES
            and d["prior_decision_sha256"] == base.DECISION and d["raw_component"] is False
            and PINS == [dict(path="statement.json",sha256=PROJECTION,bytes=b["projection_bytes"])]
            and b["public_rows"] == b["publisher_downloads"] == b["azure_writes"] == 0
            and b["public_admission"] is False and b["component_sha256"] == base.RESERVED
            and b["receipt_sha256"] == RECEIPT and b["projection_sha256"] == PROJECTION
            and b["reports"] == 3561 and b["providers"] == 3508 and b["populated"] == 61138
            and b["signed_counts"] == {k:source["counts"]["states"][k] for k in statement.NAMES}
            and b["checks"] == statement.EXPECTED_CHECKS and set(b["trial_balance"]) == set(statement.CATEGORIES)
            and all(not t.get("disagrees") and sum(t.values())==3561 and t["equal"]>0
                    for t in b["trial_balance"].values()), "fiscal proof")
    return b


def validate(raw, index):
    proof = policy()
    require(index == 0 and len(raw) == proof["projection_bytes"] and sha256(raw).hexdigest() == PROJECTION,
            "fiscal projection bytes")
    doc = hp.decode(raw)
    rows = doc.pop("records")
    require(doc == statement.header() and len(rows)==3561, "statement fields")
    cohort, _ = detail.scope()
    from collections import Counter
    states = {name:Counter() for name in statement.NAMES}
    totals = {name:Counter() for name in statement.CATEGORIES}
    for (identity, values), x in zip(rows,cohort,strict=True):
        require(identity == [x[k] for k in hp.KEYS] and type(values) is list,"statement report")
        for field, v in zip(statement.NAMES,values,strict=True):
            require(v is None or (type(v) is int and abs(v) <= 9007199254740991),"whole reported dollars")
            states[field]["absent" if v is None else "negative" if v<0 else "zero" if v==0 else "positive"]+=1
        for i, name in enumerate(statement.CATEGORIES):
            totals[name][statement.subtotal(*values[3*i:3*i+3])]+=1
    require(states == proof["signed_counts"] and totals == proof["trial_balance"],"statement reproduction")
    return rows


def check_manifest(m, required=False):
    entries = [x for x in m["files"] if x["origin"] == ORIGIN or
               x["path"].startswith((DIRECTORY, "product/cms-hospital-fiscal-detail/")) or
               x["sha256"] in {PROJECTION, *(p["sha256"] for p in PINS)}]
    if not entries and "hospital_detail" not in m and not required:
        return False
    policy()
    require(entries == FILES and m.get("hospital_detail") == LINEAGE and base.check_manifest(m, required=True),
            "ineligible fiscal detail manifest")
    return True


def retrieve(store):
    proof = policy()
    raw, totals = statement.evaluate(statement.read_component(store))
    require(totals == {k:proof[k] for k in totals}, "projection no longer matches the approved analysis")
    validate(raw, 0)
    return [raw]


def append_projection(out, root, m):
    env = os.environ
    detail.archive.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF") ==
            "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") in ("push", "workflow_dispatch") and env.get("GITHUB_JOB") == "prepare",
            "guarded preparation")
    policy(root)
    dest = out/DIRECTORY
    require(root.resolve() == ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
            and not (out/"web").is_symlink() and not dest.exists() and not dest.is_symlink()
            and not (root/DIRECTORY).exists() and not check_manifest(m)
            and base.sha(out/base.PATH) == base.FILE["sha256"], "fiscal delivery boundary")
    m["files"].extend(FILES)
    m["hospital_detail"] = dict(LINEAGE)
    check_manifest(m, required=True)
    with closing(statement.Reader(env)) as store:
        payloads = retrieve(store)
    dest.mkdir()
    for entry, raw in zip(FILES, payloads, strict=True):
        path = out/entry["path"]
        with path.open("xb") as f:
            f.write(raw)
        require(base.sha(path) == entry["sha256"], "fiscal output drift")
        m["runtime_files"] += 1
        m["runtime_bytes"] += len(raw)
