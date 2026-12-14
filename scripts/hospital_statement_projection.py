"""Read only the previously verified 740,211-byte hospital reporting component.

Produce a reproducible field projection in memory. No identities, periods,
amounts, or raw files are written by the private qualification workflow.
"""
from collections import Counter
from contextlib import closing
from decimal import Decimal
from hashlib import sha256
import os
from pathlib import Path
import re

from scripts import hospital_property_admission as prop
from scripts import hospital_fiscal_detail as partition

source = prop.source
hp = source.hp
require = source.require
WORKFLOW = "JeremyHennessy/FacilitySignal/.github/workflows/hospital-statement-review.yml@refs/heads/main"
CATEGORIES = ("maintenance", "plant", "laundry", "housekeeping", "dietary")
DIRECT = ("depreciation", "costs", "patient_revenue", "net_patient_revenue",
          "operating_expenses", "net_income", "contract_direct")
CODE = tuple(f"{name}_{field}" for name in CATEGORIES for field in ("salaries", "other", "total")) + DIRECT
NAMES = tuple(f"A:{i}:{j}" for i in range(6, 11) for j in range(1, 4)) + (
    "Depreciation Cost", "Total Costs", "Total Patient Revenue", "Net Patient Revenue",
    "Less Total Operating Expense", "Net Income", "Contract Labor: Direct Patient Care")
COORDINATES = [("A000000", f"{i:03}00", f"{j:03}00") for i in range(6, 11) for j in range(1, 4)] + [
    ("A700003", "00300", "00900"), ("C000001", "20200", "00300"),
    ("G300000", "00100", "00100"), ("G300000", "00300", "00100"),
    ("G300000", "00400", "00100"), ("G300000", "02900", "00100"),
    ("S300002", "01100", "00400")]
EXPECTED_CHECKS = dict(rate=dict(exact=56, absent=3505), wage=dict(equal=1558, incomplete=2003))


def trusted(env):
    run, head = source.archive.run_key(env)
    require(env.get("GITHUB_WORKFLOW_REF") == WORKFLOW and env.get("GITHUB_JOB") == "evaluate"
            and env.get("GITHUB_EVENT_NAME") == "push" and env.get("GITHUB_RUN_ATTEMPT") == "1",
            "trusted single-use measurement")
    return run, head


class Reader(source.Store):
    def blob(self, name):
        require(name in (self.reserved, self.complete), "only the accounting part and its receipt")
        return super().blob(name)

    def create(self, *args):
        raise ValueError("read only")

    def list(self, *args):
        raise ValueError("no listing")


def read_component(store):
    evidence = prop.policy()["proofs"][1]
    pin = evidence["parts"][1]
    store.bind(prop.PROJECTION)
    store.private()
    rec, _, head = source.read_small(store, store.complete, prop.RECEIPT)
    require(rec["status"] == "COMPLETE" and rec["domain"] == "FACILITYSIGNAL_PRIVATE_HOSPITAL_PERIOD_ACCOUNTING"
            and rec["files"] == evidence["parts"] and rec["counts"] == evidence["counts"]
            and rec["policy_sha256"] == source.POLICY and rec["payload_prefix"] == store.payload
            and rec["commit"] == evidence["origin_commit"] and rec["run"] == evidence["origin_run"]
            and rec["public_serving"] is False and pin["sha256"] == prop.RESERVED,
            "approved accounting origin")
    before = store.head(store.reserved)
    require(before == dict(bytes=pin["bytes"], etag=rec["payload_etags"][1]), "accounting receipt")
    data = bytearray()
    for part in store.chunks(store.reserved, before["etag"]):
        data.extend(part)
        require(len(data) <= pin["bytes"], "accounting limit")
    require(store.head(store.reserved) == before and store.head(store.complete) == head, "source drift")
    store.private()
    require(len(data) == pin["bytes"] and sha256(data).hexdigest() == prop.RESERVED, "component readback")
    return bytes(data)


def number(value):
    if value is None:
        return None
    require(type(value) is str and len(value) <= 32 and re.fullmatch(r"[+-]?[0-9]+(?:\.0*)?", value),
            "integer source amount")
    n = int(Decimal(value))
    require(abs(n) <= 9007199254740991, "safe exact value")
    return n


def subtotal(salary, other, total):
    if None in (salary, other, total):
        return "incomplete"
    return "equal" if salary + other == total else "disagrees"


def header():
    coordinates = hp.coordinates()
    require(hp.OTHER == NAMES and all(coordinates[n] == [list(c)] for n, c in zip(NAMES, COORDINATES, strict=True))
            and len(set(CODE)) == 22, "exact original cells")
    return dict(version=1, form="CMS-2552-10", period_index=hp.CAPACITY, numeric_source=hp.h.SOURCE,
                puf=hp.PUF, currency="USD", keys=list(hp.KEYS), fields=list(CODE),
                cells=[list(x) for x in COORDINATES])


def evaluate(raw):
    proof = prop.policy()["proofs"][1]
    require(len(raw) == proof["parts"][1]["bytes"] and sha256(raw).hexdigest() == prop.RESERVED, "private component")
    doc = hp.decode(raw)
    require(hp.encode(doc) == raw and set(doc) == {"order","checks","records"} and doc["order"] == list(NAMES)
            and doc["checks"] == proof["counts"]["checks"] == EXPECTED_CHECKS, "private data contract")
    cohort, prior = partition.scope()
    certified = hp.certified_states(prior)
    require(len(cohort) == 3561 and len({x["report_key"] for x in cohort}) == len(cohort), "report membership")
    rows = []
    states = {k:Counter() for k in NAMES}
    sums = {category:Counter() for category in CATEGORIES}
    for x, (key, values) in zip(cohort, doc["records"], strict=True):
        require(key == x["report_key"] and type(values) is list, "ordered report identity")
        row = []
        for name, v in zip(NAMES, values, strict=True):
            amount = number(v)
            state = "absent" if amount is None else "negative" if amount < 0 else "positive" if amount > 0 else "zero"
            states[name][state] += 1
            row.append(amount)
        for i, name in enumerate(CATEGORIES):
            sums[name][subtotal(*row[3*i:3*i+3])] += 1
        rows.append([[x[k] for k in hp.KEYS], row])
    require(all(states[n] == certified[n] == proof["counts"]["states"][n] for n in NAMES),
            "certificate and independent delivery coverage")
    count = 3561 * len(CODE) - sum(c["absent"] for c in states.values())
    require(count == 61138 and count + prop.LINEAGE["reported_amounts"] == proof["counts"]["cells"],
            "disjoint population")
    # Cross-check original decimal literals separately from the exact integer view.
    # This partition deliberately excludes direct care, assessed in its own column.
    independent = {}
    for part, fields in partition.PARTS.items():
        records = [[identity, [v[NAMES.index(n)] for n in fields]]
                   for (identity, _), (_, v) in zip(rows, doc["records"], strict=True)]
        projected = hp.encode(dict(partition.header(fields), records=records))
        check = partition.validate(projected, part, (cohort, prior))
        require(all(states[n] == check["states"][n] for n in fields), "partition parity")
        independent[part] = {k:v for k,v in check.items() if k!="states"}
    require(sum(r["reported"] for r in independent.values())==59579 and
            states[partition.HOLD]=={"positive":1559,"absent":2002}, "disjoint direct-care observations")
    for i, category in enumerate(CATEGORIES, 6):
        control = independent["cost-centres.json"]["column_checks"][str(i)]
        require(sums[category]["equal"]==control["equal"] and sums[category]["disagrees"]==control["different"]
                and sums[category]["incomplete"]==control["partial"]+control["all_absent"], "independent arithmetic")
    output = hp.encode(dict(header(), records=rows))
    digest = sha256(output).hexdigest()
    require(digest not in (prop.PROJECTION, prop.RESERVED, prop.FILE["sha256"]), "distinct derived projection")
    return output, dict(reports=len(rows), providers=proof["counts"]["providers"], signed_counts=states,
                        partition_controls=independent, trial_balance=sums, populated=count, checks=EXPECTED_CHECKS,
                        receipt_sha256=prop.RECEIPT, component_sha256=prop.RESERVED,
                        projection_sha256=digest, projection_bytes=len(output))


def main(env):
    run, commit = trusted(env)
    path = Path(env["RUNNER_TEMP"]).resolve()
    require(path.is_dir() and not path.is_relative_to(hp.h.ROOT), "temporary evidence only")
    os.umask(0o077)
    with closing(Reader(env)) as store:
        _, summary = evaluate(read_component(store))
    with (path / "statement-aggregate.json").open("xb") as f:
        f.write(hp.encode(dict(summary, run=run, commit=commit, publisher_downloads=0,
                               azure_writes=0, public_admission=False, public_rows=0)))


if __name__ == "__main__":
    try:
        main(os.environ)
    except Exception as error:
        import traceback
        lines = [f.lineno for f in traceback.extract_tb(error.__traceback__) if f.filename == __file__]
        raise SystemExit("Private accounting check stopped " + type(error).__name__ + " " + str(lines)) from None
    print("Statement coverage and trial balance checks completed with aggregate output only.")
