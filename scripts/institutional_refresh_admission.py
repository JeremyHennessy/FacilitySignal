"""Admit only the reviewed factual edition after independent Azure replay."""
from contextlib import closing
from hashlib import sha256
import os

from build_combined import require
from scripts import deliver_institutional_refresh as delivery
from scripts import institutional_refresh as refresh
from scripts import water_admission as original

ROOT, projection = original.ROOT, original.projection
POLICY = "research/institutional_refresh_admission_20261216.json"
DECISION = "650a23280027438708c27cb59bb594367815d5ee8b8aac286621d64b142c1698"
DIRECTORY = "web/nyc-property-refresh/"
PATH = DIRECTORY+"evidence.json"
ORIGIN = "verified-institutional-refresh"
DIGEST = "02a8d34a68d6fda12e92fd944c34364440a45d00046897bb6b7f402742427c5b"
FILE = dict(path=PATH, origin=ORIGIN, sha256=DIGEST, bytes=5685061)


def policy():
    raw = (ROOT/POLICY).read_bytes()
    require(sha256(raw).hexdigest() == DECISION, "refresh decision")
    document = refresh.w.decode(raw)
    a, b = document["delivery"], document["readback"]
    require(document["sources"] == list(refresh.TARGETS) and document["retain_previous"] is True
            and document["admit_raw"] is False and document["approved_file"] == FILE
            and a["job"] == "deliver" and a["new_objects"] == 3 and a["verified"] is True
            and dict(a,job="readback",new_objects=0) == b and b["origin_commit"] == b["verification_commit"]
            and b["verification_run"] == b["origin_run"] and b["policy"] == refresh.PIN
            and b["linked_sha256"] == DIGEST and b["summary"]["bytes"] == FILE["bytes"]
            and b["summary"]["parent"] == original.DIGEST and not b["summary"]["public_serving"]
            and b["summary"]["public_rows"] == 0, "unverified refreshed evidence")
    return b


def check_manifest(m, required=False):
    entries = [x for x in m["files"] if x["origin"] == ORIGIN or x["sha256"] == DIGEST
               or x["path"].startswith((DIRECTORY,"product/nyc-property-refresh/"))
               or x["path"].split("/")[-1] in (refresh.SOURCE,refresh.LINKED)]
    if not entries and "institutional_refresh" not in m and not required:
        return False
    proof = policy()
    require(entries == [FILE] and m.get("institutional_refresh") == DECISION
            and original.check_manifest(m,required=True)
            and all(x["sha256"] != proof["source_sha256"] for x in m["files"]), "refresh scope")
    return True


def validate(raw):
    require(len(raw) == FILE["bytes"] and sha256(raw).hexdigest() == DIGEST, "refresh digest")
    d = refresh.w.decode(raw)
    summary = policy()["summary"]
    require(d["summary"] == summary["census"] and len(d["sites"]) == 239
            and len(d["properties"]) == 225, "city cohort")
    for sid in refresh.TARGETS:
        rows = [r for g in d["properties"].values() for r in g.get(sid,[])]
        fields = (projection if sid in refresh.review.CITY_RECORDS else original.history).HEADERS[sid]
        require(d["columns"][sid] == ["row",*fields]
                and len(rows) == len({r[0] for r in rows}) == summary["changes"][sid]["current_rows"]
                and all(len(r) == len(fields)+1 for r in rows), "source rows")
    return d


class Reader(delivery.Store):
    def create(self,*args,**kwargs):
        raise ValueError("read-only refresh")


def append_projection(out,root,m):
    env = os.environ
    delivery.archive.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF") ==
            "JeremyHennessy/FacilitySignal/.github/workflows/regulatory-pages-deployment.yml@refs/heads/main"
            and env.get("GITHUB_EVENT_NAME") in ("push","workflow_dispatch")
            and env.get("GITHUB_JOB") == "prepare", "protected preparation only")
    dest = out/DIRECTORY
    require(root.resolve() == ROOT and not out.resolve().is_relative_to(ROOT)
            and not out.is_symlink() and not (out/"web").is_symlink()
            and not dest.exists() and not dest.is_symlink() and not (root/DIRECTORY).exists()
            and not check_manifest(m) and original.check_manifest(m,required=True), "separate runtime")
    proof = policy()
    with closing(Reader(env)) as store:
        store.cohort = (out/original.PATH).read_bytes()
        original.validate(store.cohort)
        store.bind(proof["source_sha256"])
        verified = delivery.verify(store,proof["receipt_sha256"])
        require(all(proof[k] == v for k,v in verified.items()), "private replay drift")
        head = store.head(store.reserved)
        require(head["bytes"] == FILE["bytes"], "private size")
        raw = b"".join(store.chunks(store.reserved,head["etag"]))
        require(store.head(store.reserved) == head, "projection changed")
        delivery.read_small(store,store.complete,proof["receipt_sha256"])
        store.private()
    validate(raw)
    dest.mkdir()
    with (out/PATH).open("xb") as f:
        f.write(raw)
    m["files"].append(dict(FILE))
    m["institutional_refresh"] = DECISION
    m["runtime_bytes"] += len(raw)
    m["runtime_files"] += 1
    check_manifest(m,required=True)
