"""Retain the pinned Massachusetts index JSON privately. Never follow a document URL."""
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory
from urllib.request import build_opener, HTTPRedirectHandler

from scripts.water_history_tables import check, ROOT

KEY = "massdep-selected-pws-index"
PIN = "68ef39ca382d90091286b7dcdccfbf36c9d6c0caee50bf19cd76d240c815dd64"
WORKFLOW = "JeremyHennessy/FacilitySignal/.github/workflows/massdep-index.yml@refs/heads/main"


def contract():
    raw = (ROOT/"research/massdep_index_20261215.json").read_bytes()
    check(sha256(raw).hexdigest() == PIN, "MassDEP contract drift")
    return json.loads(raw)


def project(objects):
    rule = contract()
    check(objects.keys() == rule["objects"].keys(), "wrong cohort")
    systems, refs, held = [], [], Counter()
    for key, (size, digest) in rule["objects"].items():
        raw = objects[key]
        check(len(raw) == size and sha256(raw).hexdigest() == digest, "index hash mismatch")
        doc = json.loads(raw)
        check(str(doc["pws"]["id"]) == key, "PWS mismatch")
        systems.append((key, doc["pws"]["status"]))
        for group in doc["documents"]:
            kind = group["type"]
            for item in group["files"]:
                if kind in ("lcr", "sli"):
                    held[kind] += 1
                    continue
                check(kind in ("asr", "ccr", "cert", "wqr", "cms") and item["revoked"] is False,
                      "unreviewed reference")
                period = str(item["year"])
                check(re.fullmatch(r"[0-9]{4}-[0-9]{4}" if kind == "cms" else r"[0-9]{4}", period),
                      "unreviewed period")
                refs.append((key, kind, period))
    totals = dict(Counter(kind for _, kind, _ in refs))
    states = dict(Counter(status for _, status in systems))
    check(states == dict(ACTIVE=12, INACTIVE=5, DECLASSIFIED=7) and
          totals == dict(asr=116, ccr=92, cert=138, wqr=50, cms=25) and
          len(set(refs)) == len(refs) == 421 and held == dict(lcr=10, sli=10), "cohort drift")
    summary = dict(status=states, eligible=totals, held=dict(held), public_rows=0,
                   with_references=len({r[0] for r in refs}), provider_links=0)
    return systems, sorted(refs), summary


def write_db(path, objects):
    systems, refs, summary = project(objects)
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript("""
            CREATE TABLE originals(id TEXT PRIMARY KEY, raw BLOB NOT NULL);
            CREATE TABLE systems(id TEXT PRIMARY KEY, status TEXT);
            CREATE TABLE refs(id TEXT, kind TEXT, period TEXT, PRIMARY KEY(id,kind,period));
        """)
        db.executemany("INSERT INTO originals VALUES(?,?)", objects.items())
        db.executemany("INSERT INTO systems VALUES(?,?)", systems)
        db.executemany("INSERT INTO refs VALUES(?,?,?)", refs)
    return summary


def replay(path):
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro", uri=True)) as db:
        check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "database integrity")
        systems, refs, summary = project(dict(db.execute("SELECT id,raw FROM originals")))
        check(db.execute("SELECT * FROM systems ORDER BY id").fetchall() == systems and
              db.execute("SELECT * FROM refs ORDER BY id,kind,period").fetchall() == refs,
              "derived index drift")
        return summary


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("unexpected index redirect")


def collect(folder, rule):
    folder.mkdir()
    opener = build_opener(NoRedirect())
    for key, (size, digest) in rule["objects"].items():
        url = f"https://raw.githubusercontent.com/massgov/MassDEP/{rule['commit']}/{rule['path']}/{key}.json"
        with opener.open(url, timeout=40) as response:
            raw = response.read(size+1)
            check(response.status == 200 and len(raw) == size and sha256(raw).hexdigest() == digest,
                  "unexpected index response")
        (folder/(key+".json")).write_bytes(raw)


def main(env):
    import azure_national_archive as archive
    from build_combined import sha
    from scripts import azure_source_archive as storage, azure_verified_extension as ext

    class Reader(storage.SourceAzure):
        def create(self, *args, **kwargs):
            raise ValueError("read only")

    run, commit = archive.run_key(env)
    job, stage = env["GITHUB_JOB"], env["WATER_STAGE"]
    check(env["GITHUB_EVENT_NAME"] == "push" and env["GITHUB_WORKFLOW_REF"] == WORKFLOW
          and env["GITHUB_RUN_ATTEMPT"] == "1" and
          (job == "deliver" and stage in ("inventory", "collect", "verify") or
           job == "readback" and stage == "verify"), "trusted stage only")
    os.umask(0o077)
    root = Path(env["RUNNER_TEMP"]).resolve()
    check(not root.is_relative_to(ROOT), "temporary storage only")
    rule = contract()
    folder = root/"massdep-input"
    if stage == "collect":
        check("AZURE_STORAGE_KEY" not in env, "credential separation")
        return collect(folder, rule)
    cls = storage.SourceAzure if job == "deliver" and stage == "verify" else Reader
    with closing(cls(env)) as store, TemporaryDirectory(dir=root) as tmp:
        base = ext.national_manifest(store)
        prior = storage.existing(store, KEY, PIN)
        if stage == "inventory":
            ext.unchanged(store, base)
            store.private()
            with open(env["GITHUB_OUTPUT"], "a") as out:
                print("acquire="+("yes" if prior is None else "no"), file=out)
            return
        meta = dict(sha256=PIN, publisher=rule["publisher"], revision=rule["commit"], scope=rule["scope"])
        target = Path(tmp)
        if prior is None:
            check(job == "deliver", "missing archive")
            db = target/"projection.sqlite3"
            summary = write_db(db, {k: (folder/(k+".json")).read_bytes() for k in rule["objects"]})
            check(summary == replay(db), "local parity")
            audit = dict(summary=summary, publisher=meta, projection_sha256=sha(db),
                         projection_bytes=db.stat().st_size, public_promotion=False, reuse_review="pending")
            storage.publish(store, KEY, meta, db, audit, target, base)
        rec = storage.existing(store, KEY, PIN)
        name = storage.prefix_for(KEY, PIN)+"/complete.json"
        before, pin, head = ext.read_small(store, name, env["RECEIPT"] if job == "readback" else None)
        check(rec == before and rec["publisher"] == meta and rec["public_promotion"] is False,
              "archive identity")
        dest = target/"restored"
        dest.mkdir()
        for item in rec["files"]:
            ext.fetch_verified(store, rec["payload_prefix"]+"/"+item["path"], item, dest/item["path"])
        db = dest/"projection.sqlite3"
        audit = json.loads((dest/"audit.json").read_bytes())
        summary = replay(db)
        check(summary == rec["summary"] == audit["summary"] and audit["projection_sha256"] == sha(db)
              and audit["projection_bytes"] == db.stat().st_size and audit["publisher"] == meta
              and audit["public_promotion"] is False and ext.read_small(store, name, pin)[2] == head,
              "archive parity")
        ext.unchanged(store, base)
        store.private()
    if job == "deliver":
        with open(env["GITHUB_OUTPUT"], "a") as out:
            print("receipt="+pin, file=out)
    proof = dict(run=run, commit=commit, job=job, receipt_sha256=pin, contract_sha256=PIN,
                 verified=True, created=prior is None, summary=summary, public_promotion=False)
    (root/"massdep-counts.json").write_bytes(archive.encode(proof))


if __name__ == "__main__":
    main(os.environ)
