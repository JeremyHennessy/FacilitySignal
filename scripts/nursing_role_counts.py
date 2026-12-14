"""Private FS-039 provider counts. One historical organizational role row is one observation.

The retained projection and October directory are the only data inputs. No owner
names, addresses, dates of association, percentages, source ordinals, individual
owners, fiscal joins or regulatory attribution belong in this delivery.
"""
from collections import Counter, defaultdict
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import TemporaryDirectory

import azure_national_archive as archive
from build_combined import require
from scripts import readback_nursing_reported_roles as source
from scripts.azure_inventory import verify_inventory
from scripts.azure_verified_extension import read_small
from scripts.regulatory_blob_delivery import PREFIX, decode

roles = source.roles
WORKFLOW = "JeremyHennessy/FacilitySignal/.github/workflows/nursing-role-counts.yml@refs/heads/main"
DIGEST = "35196113e562cc3d862021742f60b0b55c571689ccc4b722f3f74b940208f1aa"
SIZE = 483626
PAYLOAD = PREFIX + "/" + DIGEST + "/files"
FILE = "nursing-organization-role-counts.json"
OBJECT = PAYLOAD + "/" + FILE
COMPLETE = PREFIX + "/" + DIGEST + "/complete.json"
PIN = {"path": FILE, "bytes": SIZE, "sha256": DIGEST}
FIELDS = ["state", "ccn", "organization_role_row_counts"]


def trusted(env):
    run, commit = archive.run_key(env)
    require(env.get("GITHUB_EVENT_NAME") == "push" and env.get("GITHUB_WORKFLOW_REF") == WORKFLOW
            and env.get("GITHUB_JOB") in ("deliver","readback") and env.get("GITHUB_RUN_ATTEMPT") == "1",
            "reviewed main workflow and first attempt only")
    return run, commit


def scope():
    path = roles.ROOT/"research/product_data_utilization_20261201.json"
    policy = json.loads(path.read_bytes())["fs039_private_role_count_scope_20261214"]
    require(sha256(archive.encode(policy)).hexdigest() ==
            "2e44eef0cd95cb72a1da32a365d5ff390a92751adb32ca1e82be4ee2ba00dfc7" and
            policy["public_serving"] is False and policy["fields"] == FIELDS and
            policy["retained_columns_sha256"] == source.COLUMN_PIN and
            policy["archive_receipt_sha256"] == roles.RECEIPT and
            policy["publisher_sha256"] == roles.old.PIN and policy["directory_sha256"] == roles.DIRECTORY and
            policy["projection_sha256"] == DIGEST and policy["projection_bytes"] == SIZE,
            "separate private source-use scope")


def metadata():
    reported = roles.receipt()["summary"]["source_reported_roles"]
    require(len(reported) == 11 and sum(reported.values()) == 71270 and set(reported) <= roles.old.q.ROLES,
            "role scope")
    return dict(dataset="y2hd-n93e", release=roles.old.RELEASE, processing_date=roles.PROCESSED,
                publisher_sha256=roles.old.PIN, directory_sha256=roles.DIRECTORY,
                fields=FIELDS, roles=sorted(reported))


def group(rows, directory, labels):
    """Reject duplicate cells. Missing providers never become synthetic zero rows."""
    groups = defaultdict(dict)
    for st,ccn,role,count in rows:
        key = st,ccn
        require(key in directory and role in labels and role not in groups[key]
                and type(count) is int and count > 0, "invalid provider-role count")
        groups[key][role] = count
    return [[s,c,[groups[s,c].get(role,0) for role in labels]] for s,c in sorted(groups)]


def validate(raw):
    require(len(raw) == SIZE and sha256(raw).hexdigest() == DIGEST, "provider-role projection identity")
    doc = decode(raw)
    rows = doc.pop("records")
    require(doc == metadata() and len(rows) == 12052, "private field allowlist")
    keys = {(r["state"],r["ccn"]) for r in roles.read("web/public-directory/nursing.json",
                                                       roles.DIRECTORY)["records"]}
    seen, totals = set(), Counter()
    pairs = multi = repeats = 0
    for st,ccn,counts in rows:
        require((st,ccn) in keys and (st,ccn) not in seen and len(counts) == 11 and
                all(type(n) is int and n >= 0 for n in counts) and sum(counts) > 0, "row domain")
        seen.add((st,ccn))
        totals.update(dict(zip(doc["roles"],counts,strict=True)))
        positive = sum(n > 0 for n in counts)
        pairs += positive
        multi += positive > 1
        repeats += max(counts) > 1
    require(totals == roles.receipt()["summary"]["source_reported_roles"] and
            (len(keys-seen),pairs,multi,repeats) == (2634,31034,9598,7346), "coverage")
    return dict(provider_keys=len(seen), source_observations=sum(totals.values()), roles=len(totals),
                provider_role_pairs=pairs, multiple_roles=multi, repeated_role_rows_at_providers=repeats,
                directory_without_organization_rows=len(keys-seen))


def build(db):
    source.compare(db,roles.receipt())
    head = metadata()
    directory = {(r["state"],r["ccn"]) for r in roles.read("web/public-directory/nursing.json",
                                                           roles.DIRECTORY)["records"]}
    grouped = db.execute("SELECT state, ccn, role, count(*) FROM organization_role GROUP BY state, ccn, role")
    records = group(grouped,directory,head["roles"])
    raw = (json.dumps(dict(head,records=records),separators=(",",":"),sort_keys=True)+"\n").encode()
    validate(raw)
    return raw


def materialize(folder,env):
    path = folder/"retained.sqlite3"
    with closing(source.inv.ReadOnlyAzure(env)) as reader:
        source.restore(reader,path)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
        return build(db)


class RoleStore(archive.Azure):
    def blob(self,name):
        require(name in (OBJECT,COMPLETE), "exact private delivery only")
        return self.container.get_blob_client(name)

    def list(self,prefix):
        require(prefix == PAYLOAD, "exact delivery inventory only")
        for p in self.container.list_blobs(name_starts_with=prefix+"/",include=["metadata"]):
            yield {"name":p.name,"bytes":p.size,"etag":str(p.etag),
                   "folder":str((p.metadata or {}).get("hdi_isfolder","")).lower()=="true"}

    def create(self,name,stream,size,kind):
        require(self.writable and name in (OBJECT,COMPLETE), "no write outside delivery")
        return super().create(name,stream,size,kind)

    def delete_probe(self,*args):
        raise ValueError("immutable role delivery")

    writable = False


def payload(store):
    head = store.head(OBJECT)
    require(head["bytes"] == SIZE, "unexpected size")
    raw = bytearray()
    for chunk in store.chunks(OBJECT,head["etag"]):
        raw.extend(chunk)
        require(len(raw) <= SIZE, "oversized delivery")
    counts = validate(bytes(raw))
    verify_inventory(store,PAYLOAD,[PIN],{OBJECT:head["etag"]})
    return head["etag"], counts


def receipt(run,commit,etag,counts):
    return dict(domain="FACILITYSIGNAL_PRIVATE_FS039_PROVIDER_ROLE_COUNTS",format_version=1,
                run=run,commit=commit,status="COMPLETE",files=[PIN],payload_prefix=PAYLOAD,
                payload_etag=etag,source_receipt_sha256=roles.RECEIPT,retained_columns_sha256=source.COLUMN_PIN,
                source_sha256=roles.old.PIN,directory_sha256=roles.DIRECTORY,release=roles.old.RELEASE,
                counts=counts, public_serving=False, property_title_verified=False, native_accepted=False)


def verify(store):
    store.private()
    rec,digest,head = read_small(store,COMPLETE)
    require(re.fullmatch(r"bootstrap-[0-9]+-1",rec["run"]) and re.fullmatch("[0-9a-f]{40}",rec["commit"]),
            "invalid receipt lineage")
    etag,counts = payload(store)
    expected = receipt(rec["run"],rec["commit"],etag,counts)
    require(rec == expected and sha256(archive.encode(expected)).hexdigest() == digest and
            store.head(COMPLETE) == head, "receipt mismatch or drift")
    store.private()
    return dict(status="PASS",receipt_sha256=digest,projection_sha256=DIGEST,projection_bytes=SIZE,
                source_sha256=roles.old.PIN,retained_columns_sha256=source.COLUMN_PIN,counts=counts,
                origin_run=rec["run"],origin_commit=rec["commit"],public_serving=False,
                names_in_projection=0,association_dates_in_projection=0,individual_rows_in_projection=0,
                publisher_downloads=0,public_rows=0)


def publish(store,produce,run,commit):
    store.private()
    writes = 0
    if not store.exists(COMPLETE):
        if not store.exists(OBJECT):
            raw = produce()
            validate(raw)
            store.private()
            archive.put_bytes(store,OBJECT,raw)
            writes += 1
        etag,counts = payload(store)
        store.private()
        archive.put_bytes(store,COMPLETE,archive.encode(receipt(run,commit,etag,counts)))
        writes += 1
    return verify(store), writes


def main():
    run,commit = trusted(os.environ)
    scope()
    tmp = Path(os.environ["RUNNER_TEMP"]).resolve()
    require(tmp.is_dir() and not tmp.is_relative_to(roles.ROOT),"isolated runner directory")
    job = os.environ["GITHUB_JOB"]
    os.umask(0o077)
    with TemporaryDirectory(dir=tmp) as folder, closing(RoleStore(os.environ)) as store:
        if job == "deliver":
            store.writable = True
            result,writes = publish(store,lambda:materialize(Path(folder),os.environ),run,commit)
        else:
            result,writes = verify(store),0
            require(result["receipt_sha256"] == os.environ["EXPECTED_RECEIPT"],"independent receipt pin")
    evidence = dict(result,verified_by=job,verification_run=run,verification_commit=commit,new_objects=writes)
    with (tmp/(job+"-fs039-aggregate.json")).open("xb") as f:
        f.write(archive.encode(evidence))
    if job == "deliver":
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as out:
            out.write("receipt="+result["receipt_sha256"]+"\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        raise SystemExit("Private provider-role verification stopped. No row output.") from None
