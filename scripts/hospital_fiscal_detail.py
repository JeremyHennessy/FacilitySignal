"""Private derivatives of the sealed FY2024 accounting projection.

The two components allow independent review of directly matched financial
statement fields and standard cost centre columns. No source downloads, no
contract labour field, no controls or individual records in job output.
"""
from collections import Counter
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import re

from scripts import hospital_property_admission as base

source = base.source
hp = base.hp
archive = source.archive
require = source.require
STATEMENT = ("Depreciation Cost", "Total Costs", "Total Patient Revenue", "Net Patient Revenue",
             "Less Total Operating Expense", "Net Income")
CENTRES = tuple(f"A:{line}:{col}" for line in range(6, 11) for col in range(1, 4))
PARTS = {"statement.json": STATEMENT, "cost-centres.json": CENTRES}
HOLD = "Contract Labor: Direct Patient Care"
POLICY = "ebbd5baebddfeb61223edd88b4dc9f62318a9865010b8a4d664f00a58436324a"
DOMAIN = "FACILITYSIGNAL_PRIVATE_HOSPITAL_FISCAL_DETAIL"


def scope():
    old = base.policy()["proofs"][1]
    doc = hp.decode((base.ROOT/"research/hospital_property_cost_semantics_20261129.json").read_bytes())
    review = doc["fiscal_detail_20261214"]
    require(sha256(hp.encode(review)).hexdigest() == POLICY and review["public_serving"] is False
            and review["components"] == {name:list(fields) for name, fields in PARTS.items()}
            and review["source_receipt"] == base.RECEIPT and review["excluded"] == [HOLD]
            and hp.OTHER == CENTRES + STATEMENT + (HOLD,) and not old["counts"]["non_integral"],
            "private component selection")
    return source.scope()


def header(fields):
    return dict(version=1, form="CMS-2552-10", keys=list(hp.KEYS), order=list(fields),
                cells={n:hp.coordinates()[n] for n in fields}, puf=hp.PUF, archive=hp.h.SOURCE,
                cohort=hp.CAPACITY, certificate=hp.CERT)


def select(raw, context):
    """Validate the parent before projecting. Preserve each signed literal and absent cell."""
    hp.validate(raw, *context)
    rows = hp.decode(raw)["records"]
    return {name:hp.encode(dict(header(fields), records=[
        [ident, [values[hp.ORDER.index(n)] for n in fields]] for ident, values, _ in rows]))
        for name, fields in PARTS.items()}


def validate(raw, name, context):
    fields = PARTS[name]
    doc = hp.decode(raw)
    rows = doc.pop("records")
    cohort, proof = context
    expected = hp.certified_states(proof)
    require(doc == header(fields) and len(rows) == len(cohort) == 3561 and
            hp.encode(dict(doc, records=rows)) == raw, "projection schema")
    states = {n:Counter() for n in fields}
    controls = {str(line):Counter() for line in range(6, 11)} if fields == CENTRES else {}
    for (ident, values), x in zip(rows, cohort, strict=True):
        require(ident == [x[k] for k in hp.KEYS] and type(values) is list, "report and dates")
        for field, v in zip(fields, values, strict=True):
            require(v is None or (type(v) is str and re.fullmatch(r"[+-]?[0-9]+(?:\.0*)?", v)
                    and abs(Decimal(v)) <= 9007199254740991), "signed whole-dollar domain")
            states[field]["absent" if v is None else hp.h.cells.value_state(v)] += 1
        for i, line in enumerate(controls):
            a, b, total = values[3*i:3*i+3]
            # A blank field is never a reported zero. Only sum complete triples.
            if a is b is total is None:
                result = "all_absent"
            elif None in (a, b, total):
                result = "partial"
            else:
                result = "equal" if Decimal(a)+Decimal(b) == Decimal(total) else "different"
            controls[line][result] += 1
    require(states == {n:expected[n] for n in fields}, "retained source signed coverage")
    reported = sum(len(rows)-c["absent"] for c in states.values())
    return dict(reports=len(rows), fields=len(fields), reported=reported,
                absent=len(rows)*len(fields)-reported, states=states, column_checks=controls)


def parent(store, context):
    """Read two immutable files and their completion receipt, never the 19M-cell archive."""
    store.bind(base.PROJECTION)
    store.private()
    rec, _, head = source.read_small(store, store.complete, base.RECEIPT)
    pin = base.policy()["proofs"][1]
    require(rec["files"] == pin["parts"] and rec["payload_prefix"] == store.payload and
            rec["status"] == "COMPLETE" and rec["policy_sha256"] == source.POLICY and
            rec["counts"] == pin["counts"] and rec["run"] == pin["origin_run"] and
            rec["commit"] == pin["origin_commit"], "accounting lineage")
    parts = []
    for path, part, etag in zip((store.obj, store.reserved), rec["files"], rec["payload_etags"], strict=True):
        before = store.head(path)
        require(before == dict(bytes=part["bytes"], etag=etag), "accounting head")
        buf = bytearray()
        for chunk in store.chunks(path, etag):
            buf.extend(chunk)
            require(len(buf) <= before["bytes"], "accounting size")
        require(archive.bytes_record(part["path"], buf) == part and store.head(path) == before,
                "accounting readback")
        parts.append(bytes(buf))
    raw = hp.reassemble(*parts)
    require(sha256(raw).hexdigest() == base.PROJECTION and store.head(store.complete) == head,
            "source projection drift")
    store.private()
    return select(raw, context)


class DetailStore(source.Store):
    def bind(self, digest):
        super().bind(digest)
        require(digest != base.PROJECTION, "separate output location")
        self.obj, self.reserved = [self.payload+"/"+name for name in PARTS]


def deliver(store, parts, context, run, commit, expected=None):
    """Each job independently rebuilds from the source and checks every stored byte."""
    require(list(parts) == list(PARTS), "exact component selection")
    pins = [archive.bytes_record(n, raw) for n, raw in parts.items()]
    counts = {n:validate(raw, n, context) for n, raw in parts.items()}
    require(sum(c["reported"] for c in counts.values()) == 59579, "reported values")
    digest = sha256(hp.encode(dict(files=pins, policy=POLICY))).hexdigest()
    store.bind(digest)
    store.private()
    if expected is not None:
        require(expected[0] == digest and re.fullmatch("[0-9a-f]{64}", expected[1]) and
                not store.writable, "readback scope")
    sealed = store.exists(store.complete)
    require(sealed or (expected is None and store.writable), "missing completion")
    writes, heads = 0, {}
    for path, pin in zip((store.obj, store.reserved), pins, strict=True):
        if not sealed and not store.exists(path):
            store.private()
            archive.put_bytes(store, path, parts[pin["path"]])
            writes += 1
        heads[path] = archive.verify(store, path, pin)
    source.verify_inventory(store, store.payload, pins, heads)
    body = dict(domain=DOMAIN, format_version=1, status="COMPLETE", payload_prefix=store.payload,
                files=pins, payload_etags=list(heads.values()), counts=counts, policy_sha256=POLICY,
                projection_sha256=digest, source_receipt_sha256=base.RECEIPT, public_serving=False)
    if not sealed:
        store.private()
        archive.put_bytes(store, store.complete, archive.encode(dict(body, run=run, commit=commit)))
        writes += 1
    rec, receipt, head = source.read_small(store, store.complete, expected[1] if expected else None)
    require(re.fullmatch(r"bootstrap-[0-9]+-1", rec["run"]) and re.fullmatch("[a-f0-9]{40}", rec["commit"])
            and rec == dict(body, run=rec["run"], commit=rec["commit"])
            and sha256(archive.encode(rec)).hexdigest() == receipt and store.head(store.complete) == head,
            "fiscal detail receipt")
    store.private()
    return dict(status="PASS", parts=pins, counts=counts, policy_sha256=POLICY, projection_sha256=digest,
                receipt_sha256=receipt, source_receipt_sha256=base.RECEIPT, origin_run=rec["run"],
                origin_commit=rec["commit"], new_objects=writes, public_rows=0, publisher_downloads=0,
                public_serving=False, verification_run=run, verification_commit=commit)


def main(env):
    run, commit = source.trusted(env)
    tmp = Path(env["RUNNER_TEMP"]).resolve()
    require(tmp.is_dir() and not tmp.is_relative_to(base.ROOT), "private runner directory")
    os.umask(0o077)
    context = scope()
    job = env["GITHUB_JOB"]
    expected = None if job == "deliver" else (env["EXPECTED_PROJECTION"], env["EXPECTED_RECEIPT"])
    with closing(source.Store(env)) as reader:
        parts = parent(reader, context)
    with closing(DetailStore(env)) as store:
        store.writable = job == "deliver"
        proof = deliver(store, parts, context, run, commit, expected)
    if job == "deliver":
        with Path(env["GITHUB_OUTPUT"]).open("a") as out:
            print("receipt="+proof["receipt_sha256"], file=out)
            print("projection="+proof["projection_sha256"], file=out)
    with (tmp/(job+"-hospital-accounting-aggregate.json")).open("xb") as f:
        f.write(archive.encode(dict(proof, verified_by=job)))


if __name__ == "__main__":
    try:
        main(os.environ)
    except Exception as exc:
        import traceback
        lines = [x.lineno for x in traceback.extract_tb(exc.__traceback__) if x.filename == __file__]
        raise SystemExit("Hospital fiscal projection stopped "+type(exc).__name__+" "+str(lines)) from None
    print("PRIVATE_FISCAL_DETAIL_CHECK_PASSED")
