"""Replay the dated, aggregate-only Q4 2026 CMS hospice PECOS bridge offline.

Reads only explicitly supplied, exact-byte publisher inputs. No network, raw
rows, people, identifiers, associations, addresses, percentages, or public UI
output. An equal CCN/practice-state pair is candidate grain, not site identity.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://data.cms.gov"
PERIOD = "2026-10-01/2026-12-31"
GUIDANCE = BASE + "/sites/default/files/2026-07/Hospice_Data_Guidance_0.pdf"
ENROLLMENT = {
    "csv": BASE + "/sites/default/files/2026-10/e9ba26c4-dca7-4c06-8ab8-06521b46bd4f/Hospice_Enrollments_2026.09.29.csv",
    "sha256": "cedea131bb00cc14ccc77440176574796bce5222817a301fe1c7cc00d121850b",
    "bytes": 1116482, "rows": 5690, "columns": 20,
}
OWNERS = {
    "csv": BASE + "/sites/default/files/2026-10/6dd81674-c8fa-4314-9023-eb24163e9353/Hospice_All_Owners_2026.09.29.csv",
    "sha256": "23de741ded45d49bb889fb2df3d8330d0884bf241c876d42cd47d93cf1ba208f",
    "bytes": 13412078, "rows": 70717, "columns": 38,
}
DIRECTORY = {
    "edition": "2026-11-20", "rows": 6470, "bytes": 992670,
    "sha256": "3e1cf8b371d40e78ad387a76da5487115c455279087b7672a21bfdc3847b1bb4",
    "catalog": "yc9t-dgbk",
}
E_FIELDS = ("ENROLLMENT ID", "ASSOCIATE ID", "CCN", "STATE", "ENROLLMENT STATE",
            "PROVIDER TYPE CODE", "MULTIPLE NPI FLAG")
O_FIELDS = ("TYPE - OWNER", "ENROLLMENT ID", "ASSOCIATE ID",
            "ASSOCIATE ID - OWNER", "ROLE CODE - OWNER")
EID = re.compile(r"[OI][A-Z0-9]{14}")
PAC = re.compile(r"[0-9]{10}")
CCN = re.compile(r"(?:[A-Z0-9]{6}|[0-9]{6}[A-Z])")
NUMERIC = re.compile(r"[0-9]{6}")
SUFFIX = re.compile(r"[0-9]{6}[A-Z]")
STATE = set("AK AL AR AS AZ CA CO CT DC DE FL GA GU HI IA ID IL IN KS KY LA MA MD ME MI MN MO MP MS MT NC ND NE NH NJ NM NV NY OH OK OR PA PR PW RI SC SD TN TX UT VA VI VT WA WI WV WY".split())
ROLES = set("01 03 25 34 35 36 37 38 39 40 41 42 43 44".split())
BRIDGE_STATES = ("blank_ccn", "invalid_ccn", "blank_practice_state", "invalid_practice_state",
                 "no_literal_directory_ccn", "same_ccn_other_state", "ambiguous_directory_pair",
                 "ambiguous_enrollment_pair", "exact_candidate")
ROLE_STATES = ("invalid_role_or_identifier", "no_enrollment_id", "ambiguous_enrollment_id",
               "conflicting_provider_pac", "duplicate_role_key", "no_exact_directory_candidate",
               "exact_candidate")


def read_exact(path, pin):
    with path.open("rb") as f:
        data = f.read(pin["bytes"] + 1)
    if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise ValueError("Exact input byte count or SHA-256 mismatch")
    return data


def projected_csv(data, fields, pin):
    # The pinned publisher CSVs contain non-UTF-8 free text. Latin-1 is a
    # lossless byte mapping; projected identity/role tokens remain ASCII.
    reader = csv.reader(io.StringIO(data.decode("latin-1"), newline=""), strict=True)
    header = next(reader)
    if len(header) != pin["columns"] or len(set(header)) != len(header) or not set(fields) <= set(header):
        raise ValueError("Unexpected publisher CSV columns")
    indices = [header.index(f) for f in fields]
    count = 0
    for row in reader:
        if len(row) != len(header):
            raise ValueError("Malformed publisher CSV")
        count += 1
        if fields == O_FIELDS and row[indices[0]] != "O":
            yield (row[indices[0]], "", "", "", "")
        else:
            yield tuple(row[i] for i in indices)
    if count != pin["rows"]:
        raise ValueError("Unexpected publisher row count")


def aggregate(enrollments, owners, directory):
    e_count = Counter()
    ccn_shape = Counter()
    state_comparison = Counter()
    directory_states = defaultdict(set)
    pairs = Counter()
    for ccn, state in directory:
        if not CCN.fullmatch(ccn) or state not in STATE:
            raise ValueError("Invalid pinned directory identity")
        pairs[ccn, state] += 1
        directory_states[ccn].add(state)

    by_eid = defaultdict(list)
    enrollment_pair = Counter()
    for eid, pac, ccn, state, enroll_state, specialty, multi in enrollments:
        if specialty != "00-08":
            raise ValueError("Unexpected enrollment specialty")
        e_count["rows"] += 1
        e_count["multiple_npi_flag_y"] += multi == "Y"
        e_count["blank_practice_state"] += not state
        e_count["blank_ccn"] += not ccn
        ccn_shape["blank" if not ccn else "numeric6" if NUMERIC.fullmatch(ccn) else
                  "lettered6" if len(ccn) == 6 and CCN.fullmatch(ccn) else
                  "lettered_suffix7" if SUFFIX.fullmatch(ccn) else "invalid"] += 1
        comp = "unavailable" if not state or not enroll_state else "same" if state == enroll_state else "different"
        state_comparison[comp] += 1
        if CCN.fullmatch(ccn) and state in STATE:
            enrollment_pair[ccn, state] += 1
        if not EID.fullmatch(eid):
            e_count["invalid_enrollment_id"] += 1
            continue
        by_eid[eid].append((pac, ccn, state, enroll_state))

    chosen = {eid: rows[0] for eid, rows in by_eid.items() if len(rows) == 1 and PAC.fullmatch(rows[0][0])}
    e_count["invalid_unambiguous_enrollment_pac"] = sum(len(rows) == 1 and not PAC.fullmatch(rows[0][0]) for rows in by_eid.values())
    e_count["duplicate_eid_groups"] = sum(len(rows) > 1 for rows in by_eid.values())
    e_count["duplicate_eid_rows"] = sum(len(rows) for rows in by_eid.values() if len(rows) > 1)
    e_count["conflicting_duplicate_eid_groups"] = sum(len(set(rows)) > 1 for rows in by_eid.values())
    exact = set()
    e_status = Counter(dict.fromkeys(BRIDGE_STATES, 0))
    exact_shapes, exact_states = Counter(), Counter()
    for eid, (_, ccn, state, enroll_state) in chosen.items():
        pair = ccn, state
        status = ("blank_ccn" if not ccn else "invalid_ccn" if not CCN.fullmatch(ccn) else
                  "blank_practice_state" if not state else "invalid_practice_state" if state not in STATE else
                  "no_literal_directory_ccn" if ccn not in directory_states else
                  "same_ccn_other_state" if not pairs[pair] else
                  "ambiguous_directory_pair" if pairs[pair] != 1 else
                  "ambiguous_enrollment_pair" if enrollment_pair[pair] != 1 else "exact_candidate")
        e_status[status] += 1
        if status == "exact_candidate":
            exact.add(eid)
            exact_shapes["numeric6" if NUMERIC.fullmatch(ccn) else "lettered_suffix7" if SUFFIX.fullmatch(ccn) else "lettered6"] += 1
            exact_states["enrollment_state_agrees" if state == enroll_state else "enrollment_state_disagrees" if enroll_state else "enrollment_state_missing"] += 1

    types = Counter(dict.fromkeys(("organization", "individual_excluded", "other_type_excluded"), 0))
    status = Counter(dict.fromkeys(ROLE_STATES, 0))
    key_counts = Counter()
    for typ, eid, provider_pac, owner_pac, role in owners:
        if typ != "O":
            types["individual_excluded" if typ == "I" else "other_type_excluded"] += 1
            continue
        types["organization"] += 1
        if not EID.fullmatch(eid) or not PAC.fullmatch(provider_pac) or not PAC.fullmatch(owner_pac) or role not in ROLES:
            status["invalid_role_or_identifier"] += 1
        elif eid not in by_eid:
            status["no_enrollment_id"] += 1
        elif len(by_eid[eid]) != 1:
            status["ambiguous_enrollment_id"] += 1
        elif eid not in chosen or chosen[eid][0] != provider_pac:
            status["conflicting_provider_pac"] += 1
        else:
            key_counts[eid, owner_pac, role] += 1

    dir_with_org = set()
    eligible_roles = Counter()
    strict_scope = Counter()
    for (eid, _, role), n in key_counts.items():
        if n != 1:
            status["duplicate_role_key"] += n
        elif eid not in exact:
            status["no_exact_directory_candidate"] += 1
        else:
            status["exact_candidate"] += 1
            eligible_roles[role] += 1
            dir_with_org.add(eid)
            strict_scope["missing" if not chosen[eid][3] else "agree" if chosen[eid][2] == chosen[eid][3] else "not_agree"] += 1

    if e_count["rows"] != sum(e_status.values()) + e_count["duplicate_eid_rows"] + e_count["invalid_enrollment_id"] + e_count["invalid_unambiguous_enrollment_pac"]:
        raise ValueError("Enrollment conservation")
    if sum(status.values()) != types["organization"] or sum(eligible_roles.values()) != status["exact_candidate"]:
        raise ValueError("Organizational role conservation")
    return {
        "directory": {"rows": sum(pairs.values()), "unique_literal_ccn_state_pairs": len(pairs),
                      "exact_candidates": len(exact), "no_exact_candidate": len(pairs) - len(exact),
                      "with_eligible_org_role": len(dir_with_org)},
        "enrollments": {"counts": dict(e_count), "ccn_shape": dict(ccn_shape),
                        "enrollment_vs_practice_state": dict(state_comparison),
                        "bridge_disposition": dict(e_status), "exact_candidate_ccn_shape": dict(exact_shapes),
                        "exact_candidate_enrollment_vs_practice_state": dict(exact_states)},
        "owner_rows": {"types": dict(types), "organization_disposition": dict(status),
                       "exact_candidate_org_role_codes": dict(eligible_roles),
                       "exact_role_enrollment_vs_practice_state": dict(strict_scope),
                       "exact_candidates_without_eligible_org_role": len(exact - dir_with_org)},
    }


def replay(enrollment, owners, directory):
    provider = json.loads(read_exact(directory, DIRECTORY))
    if (provider["source"], provider["release"], provider["row_count"], len(provider["records"])) != (
        "hospice", DIRECTORY["edition"], DIRECTORY["rows"], DIRECTORY["rows"]
    ):
        raise ValueError("Directory lineage mismatch")
    data = aggregate(projected_csv(read_exact(enrollment, ENROLLMENT), E_FIELDS, ENROLLMENT),
                     projected_csv(read_exact(owners, OWNERS), O_FIELDS, OWNERS),
                     ((r["ccn"], r["state"]) for r in provider["records"]))
    return {
        "status": "QUALIFIED_AGGREGATE_ONLY", "source_id": "FS-050", "guidance": GUIDANCE,
        "publisher_period": PERIOD, "catalog_title_date": "2026-10-01",
        "catalog_modified": "2026-10-19", "paired_csv_filename_date": "2026-09-29",
        "inputs": {"enrollments": ENROLLMENT, "all_owners": OWNERS, "public_directory": DIRECTORY},
        "result": data,
        "limits": [
            "Exact, one-to-one literal CCN and provider practice-state intersection only. No CCN normalization or imputation; enrollment state is a separate comparison.",
            "Owner eligibility is type O with exact enrollment ID and corroborating provider PAC ID; organizational roles are not equity-only. No individual relationships or owner identities retained.",
            "A source observation is not verified operation, physical site, current control, legal title, ultimate parent, or absence of owners. Source self-report, differing vintages, multiple NPIs and incomplete coverage apply.",
        ],
        "raw_inputs_retained_by_tool": False, "published_provider_or_role_rows": 0,
        "azure_reads_or_writes": 0, "reuse_review": "pending", "public_promotion": False,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--enrollments", type=Path, required=True)
    cli.add_argument("--owners", type=Path, required=True)
    cli.add_argument("--directory", type=Path, default=ROOT / "web/public-directory/hospice.json")
    args = cli.parse_args()
    print(json.dumps(replay(args.enrollments, args.owners, args.directory), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
