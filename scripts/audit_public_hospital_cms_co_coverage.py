"""Independent HPT/FS-181 co-coverage audit of the admitted FacilitySignal Pages artifact.

No network, mutable input, identities in output, date guesses, or legal event join.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile

COMMIT = "b03ec1736483eaea2c461ffabc594d0fa2b35d0b"
TAR_SHA = "5ab00ae66d9b2e857d1524f3745a82c7769bf8ebe49b905ca933fe02e0b5da0c"
HPT = "web/cms-hpt-enforcement"
NOTICES = "web/cms-public-certification-notices"
CERT = "web/cms-certification"
DIR = "web/public-directory/hospital.json"
CCN = re.compile(r"[0-9A-Z]{6}\Z")
STATE = re.compile(r"[A-Z]{2}\Z")
NOTICE_TYPES = ("Hospital", "Critical Access Hospital (CAH)")
HPT_ACTIONS = {"Administrative Closure", "CAP Request", "CMP Notice", "Closure Notice", "Met Requirements", "Warning Notice"}

HPT_FIELDS = (
    "source_ordinal", "source_row_sha256", "case_id", "reported_hospital_name",
    "reported_address", "reported_city", "reported_state", "action", "action_date_raw",
    "action_category", "action_date_iso", "action_date_state", "directory_association",
    "directory_candidates",
)
NOTICE_FIELDS = (
    "source_ordinal", "notice_date", "reported_provider_type", "reported_state",
    "qualified_action", "reported_identifier_shape", "association_state",
    "registry_candidate", "directory_candidate",
)
DATE_STATES = {"ambiguous", "both_same", "mdy_only"}


class Invalid(ValueError):
    pass

def require(ok, why):
    if not ok:
        raise Invalid(why)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def ordinal(x):
    return type(x) is int and x >= 1

def literal_key(a):
    return (isinstance(a, list) and len(a) == 3 and a[0] == "hospital"
            and isinstance(a[1], str) and STATE.fullmatch(a[1])
            and isinstance(a[2], str) and CCN.fullmatch(a[2]))

def pinned(raw, pin):
    require(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "published shard hash")
    return json.loads(raw)

def matrix(directory, notices, actions, registry):
    keys = set()
    for row in directory:
        key = ["hospital", row["state"], row["ccn"]]
        require(literal_key(key) and tuple(key) not in keys, "directory identity")
        keys.add(tuple(key))

    notice_items = {}
    seen_notice = set()
    for row in notices:
        require(isinstance(row, list) and len(row) == 9, "notice shape")
        no, _, provider_type, state, kind, __, status, reg, key = row
        require(ordinal(no) and no not in seen_notice, "duplicate notice ordinal")
        seen_notice.add(no)
        if not (isinstance(key, list) and key and key[0] == "hospital"):
            continue
        require(literal_key(key) and tuple(key) in keys and key[1] == state, "notice directory identity")
        require(status == "registry_and_directory_candidate" and provider_type in NOTICE_TYPES
                and kind in ("Termination Notice", "Rescission of Termination Notice"), "notice review scope")
        require(isinstance(reg, list) and len(reg) == 4 and ordinal(reg[1])
                and reg == ["qies", reg[1], key[2], state], "notice QIES pointer grammar")
        qies = registry.get((key[2], reg[1]))
        require(qies is not None and qies[:3] == [reg[1], state, "01"], "notice QIES provider identity")
        notice_items.setdefault(tuple(key), []).append(kind)

    eligible = {}
    rejection = Counter()
    all_count = 0
    cases = set()
    seen_hpt = set()
    for shard_state, row in actions:
        require(isinstance(row, list) and len(row) == 14, "HPT shape")
        no, _, case = row[:3]
        require(ordinal(no) and no not in seen_hpt and row[6] == shard_state, "HPT source grain")
        seen_hpt.add(no)
        require(isinstance(case, str) and 0 < len(case) <= 10 and case.isascii() and case.isdigit(), "HPT case identity")
        all_count += 1
        cases.add(case)
        status, candidates = row[12:14]
        require(isinstance(candidates, list), "HPT candidate shape")
        if status == "no_exact_candidate":
            require(not candidates, "HPT no-match invariant")
            rejection["no_exact_candidate"] += 1
            continue
        if status == "multiple_exact_candidates":
            require(len(candidates) >= 2, "HPT ambiguous shape")
            rejection["multiple_exact_candidates"] += 1
            if any(literal_key(v) and tuple(v) in notice_items for v in candidates):
                rejection["ambiguous_HPT_with_notice_candidate"] += 1
            continue
        require(status == "single_exact_candidate" and len(candidates) == 1, "HPT exact candidate invariant")
        key = candidates[0]
        if not (isinstance(key, list) and key and key[0] == "hospital"):
            rejection["non_hospital_directory_category"] += 1
            continue
        require(literal_key(key) and key[1] == shard_state and tuple(key) in keys, "HPT directory identity")
        action = row[9]
        require(action in HPT_ACTIONS, "HPT action category")
        require(row[11] in DATE_STATES, "HPT date classification")
        eligible.setdefault(tuple(key), []).append((case, action, row[11]))

    common = notice_items.keys() & eligible.keys()
    notice_unmatched = notice_items.keys() - common
    return {
        "status": "SCOPED_PUBLIC_CANDIDATE_CO_COVERAGE_ONLY",
        "association_rule": "hospital directory category + same reported jurisdiction + exact literal CCN",
        "legal_relationships_claimed": 0,
        "current_status_claims": 0,
        "hospital_directory_keys": len(keys),
        "notice_hospital_keys": len(notice_items),
        "notice_hospital_observations": sum(map(len, notice_items.values())),
        "notice_hospital_actions": dict(sorted(Counter(x for a in notice_items.values() for x in a).items())),
        "hpt_total_public_observations": all_count,
        "hpt_distinct_publisher_case_ids": len(cases),
        "hpt_single_candidate_hospital_keys": len(eligible),
        "hpt_single_candidate_hospital_observations": sum(map(len, eligible.values())),
        "hpt_single_candidate_hospital_provider_case_pairs": sum(len({x[0] for x in a}) for a in eligible.values()),
        "hpt_single_candidate_hospital_actions": dict(sorted(Counter(x[1] for a in eligible.values() for x in a).items())),
        "hpt_single_candidate_hospital_date_states": dict(sorted(Counter(x[2] for a in eligible.values() for x in a).items())),
        "hpt_excluded_counts": dict(sorted(rejection.items())),
        "same_directory_keys_both_sources": len(common),
        "notice_observations_at_same_directory_keys": sum(len(notice_items[k]) for k in common),
        "hpt_observations_at_same_directory_keys": sum(len(eligible[k]) for k in common),
        "notice_keys_without_eligible_hpt_match_in_this_edition": len(notice_unmatched),
    }

def report(path):
    with Path(path).open("rb") as f:
        require(hashlib.file_digest(f,"sha256").hexdigest() == TAR_SHA, "wrong protected Pages TAR")
    with tarfile.open(path, "r:") as t:
        entries = {}
        for m in t:
            p = PurePosixPath(m.name)
            require(not p.is_absolute() and ".." not in p.parts, "unsafe archive path")
            if m.isdir():
                continue
            require(m.isfile() and p.as_posix() not in entries, "unsafe/doubled artifact member")
            entries[p.as_posix()] = m
        def get(n):
            q = entries.get(n)
            require(q is not None and 0 < q.size <= 16*1024*1024, "public member missing or oversize")
            return t.extractfile(q).read()
        meta = json.loads(get("regulatory-delivery.json"))
        require(meta["source_commit"] == COMMIT and meta["workflow_run"] == "48865416757", "release identity")
        hpt = json.loads(get(f"{HPT}/manifest.json"))
        ntc = json.loads(get(f"{NOTICES}/manifest.json"))
        require(hpt["format_version"] == ntc["format_version"] == 1
                and tuple(hpt["source"]["fields"]) == HPT_FIELDS
                and tuple(ntc["source"]["fields"]) == NOTICE_FIELDS
                and ntc["source"]["directory_candidate_fields"] == ["directory_source", "reported_state", "ccn"]
                and ntc["source"]["registry_candidate_fields"] == ["registry", "source_ordinal", "reported_identifier", "reported_state"],
                "published row layouts changed")
        reg_bytes = get(f"{CERT}/manifest.json")
        reg = json.loads(reg_bytes)
        directory_bytes = get(DIR)
        directory = json.loads(directory_bytes)
        d_pin = hpt["directories"]["hospital"]
        require(d_pin == reg["directories"]["hospital"] and d_pin == {
            "records": len(directory["records"]), "release": directory["release"], "sha256": digest(directory_bytes),
        }, "hospital directory edition disagreement")
        require(digest(reg_bytes) == ntc["source"]["certification_manifest_sha256"], "QIES edition disagreement")
        n = pinned(get(f"{NOTICES}/shards/notices.json"), ntc["shards"]["notices"])
        require(n["source_sha256"] == ntc["source"]["source_sha256"]
                and len(n["rows"]) == ntc["summary"]["source_observations"] == ntc["shards"]["notices"]["rows"], "notice edition")
        desired = {x[8][2] for x in n["rows"] if literal_key(x[8])}
        qies = {}
        for name, pin in reg["shards"].items():
            if not re.fullmatch(r"qies-[0-9]{3}", name):
                continue
            obj = pinned(get(f"{CERT}/shards/{name}.json"), pin)
            require(obj["registry"] == "qies" and obj["bucket"] == name, "QIES shard identity")
            for ccn in desired & obj["records"].keys():
                row = obj["records"][ccn]["record"]
                require((ccn,row[0]) not in qies, "duplicate QIES source key")
                qies[(ccn,row[0])] = row
        aa = []
        for state, pin in sorted(hpt["shards"].items()):
            require(STATE.fullmatch(state), "HPT shard state")
            x = pinned(get(f"{HPT}/shards/{state}.json"),pin)
            require(x["source_sha256"] == hpt["source"]["source_sha256"]
                    and x["state"] == state and len(x["rows"]) == pin["rows"], "HPT edition")
            aa.extend((state,r) for r in x["rows"])
        require(len(aa) == hpt["summary"]["stored_rows"], "HPT national manifest count")
    result = matrix(directory["records"], n["rows"], aa, qies)
    require(result["hpt_distinct_publisher_case_ids"] == hpt["summary"]["distinct_nonblank_case_ids"],
            "HPT publisher case count")
    return dict(result,
                release_commit=COMMIT, pages_workflow_run=48865416757,
                hpt_edition=hpt["source"]["source_key"],
                notice_capture=ntc["source"]["source_capture"],
                hospital_directory_release=directory["release"],
                archived_runtime_tar_sha256=TAR_SHA)

if __name__ == "__main__":
    pp = argparse.ArgumentParser(description=__doc__)
    pp.add_argument("tar")
    args = pp.parse_args()
    print(json.dumps(report(args.tar),sort_keys=True,indent=2))
