"""Admit only the measured ten-variable projection of historical nursing reports."""
from contextlib import closing
from hashlib import sha256
import json
import os

from build_combined import require,sha
from scripts import nursing_citation_admission as citations
from scripts import snf_expense_projection as source

ROOT=source.s.ROOT
POLICY="research/snf_expense_admission_20261214.json"
DECISION="3189577fd9dfd5cad7fc01e3f574fcbadd05b37b565e30b86218ea9987e18c10"
DIGEST="f3d7547a84713553d25f863c07eb4e00ac8561d8e84a69b83c1762794ca4ffc7"
ORIGIN="verified-snf-expense-projection"
DIRECTORY="web/cms-snf-expenses/"
PATH=DIRECTORY+"statement.json"
FILE=dict(path=PATH,bytes=1760243,sha256=DIGEST,origin=ORIGIN)
LINEAGE=dict(decision_sha256=DECISION,receipt_sha256=source.RECEIPT,projection_sha256=DIGEST,
             reports=13408,providers=12894,measures=10,reported=128160,absent=5865,held=55)


def policy(root=ROOT):
    path=root/POLICY
    require(path.is_file() and not path.is_symlink() and sha(path)==DECISION,"expense policy")
    doc=json.loads(path.read_bytes())
    proof=doc["projection"]
    prior=source.scope()
    require(proof["commit"]=="00f39ddacf0b484b757602b6b0cc68b42fba6bec"
            and proof["run"]=="bootstrap-49384542771-1" and proof["receipt_sha256"]==source.RECEIPT
            and proof["status"]=="PASS" and proof["reports"]==13408 and proof["reported"]==128160
            and proof["public_admission"] is doc["raw_authorized"] is doc["private_delivery_file_authorized"] is False
            and proof["public_rows"]==proof["azure_writes"]==proof["publisher_downloads"]==0
            and doc["header"]==source.header() and doc["prior_scope_sha256"]==source.PIN
            and proof["sha256"]==DIGEST and proof["bytes"]==FILE["bytes"] and doc["file"]==PATH,"prior evaluation")
    states=proof["states"]
    require(set(states)==set(source.LABELS) and all(sum(x.values())==13408 for x in states.values())
            and sum(x.get("subscripts",0) for x in states.values())==55
            and sum(x.get("absent",0) for x in states.values())==5865,"values and exclusions")
    for i,key in enumerate(source.LABELS[:5]):
        require(states[key]["subscripts"]==prior["counts"]["trial_balance"][source.s.NAMES[i]]["subscripts"],
                "excluded centers")
    return proof


def validate(raw):
    require(len(raw)==FILE["bytes"] and sha256(raw).hexdigest()==DIGEST,"expense file")
    doc=json.loads(raw)
    rows=doc.pop("records")
    require(doc==source.header(),"expense metadata")
    proof=policy()
    require(source.summarize(rows,source.s.authority())=={k:proof[k] for k in ("reports","states","reported")},
            "expense states")


def check_manifest(m,required=False):
    entries=[x for x in m["files"] if x["origin"]==ORIGIN or x["sha256"] in (source.PRIVATE,DIGEST)
             or x["path"].startswith((DIRECTORY,"product/cms-snf-expenses/")) or
             x["path"].endswith("/"+source.delivery.FILE)]
    if not entries and "snf_statement" not in m and not required:
        return False
    policy()
    require(entries==[FILE] and m.get("snf_statement")==LINEAGE and citations.check_manifest(m,required=True),
            "ineligible expense output")
    return True


def append_projection(out,root,m):
    env=os.environ
    source.delivery.archive.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF")==
            "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") in ("push","workflow_dispatch") and env.get("GITHUB_JOB")=="prepare",
            "guarded main preparation")
    proof=policy(root)
    dest=out/DIRECTORY
    require(root.resolve()==ROOT and not out.resolve().is_relative_to(ROOT) and not out.is_symlink()
            and not (out/"web").is_symlink() and not dest.exists() and not dest.is_symlink()
            and not (root/DIRECTORY).exists() and not check_manifest(m),"expense file boundary")
    m["files"].append(dict(FILE))
    m["snf_statement"]=dict(LINEAGE)
    check_manifest(m,required=True)
    with closing(source.Reader(env)) as store:
        raw,counts=source.evaluate(source.read(store))
    require(counts=={k:proof[k] for k in counts},"reproduced expense evidence")
    validate(raw)
    dest.mkdir()
    with (out/PATH).open("xb") as f:
        f.write(raw)
    require(sha(out/PATH)==DIGEST,"written expense file")
    m["runtime_files"]+=1
    m["runtime_bytes"]+=len(raw)
