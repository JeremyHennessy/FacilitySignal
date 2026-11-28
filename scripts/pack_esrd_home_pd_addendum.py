"""Pure, offline packaging for an independently permitted Q3 2026 CMS display release.

No source fetch, CLI, file writer or publish step. Input pages are ephemeral. A
separately approved one-pass runner must admit the exact version/access/byte caps,
read only those pages, then have the returned bytes independently reviewed.
"""
from collections import Counter
from hashlib import sha256
import json
import re

from scripts.qualify_dialysis_service_projection import corroboration

VERSION = "8b2c0a70-7e47-4b0f-a592-e51eb315cead"
PERIOD = "2026-07-01/2026-09-30"
SOURCE = "50b3fd74d88e08d2eaaf60e11a9230175acae0045b9fe9f803b91be8b8359dd2"
DICTIONARY = "bd68d76dc72ee5c3b3249c459644ff2ed90c8e8cf6e182b76742ec53164c0594"
DIRECTORY = "e8343f678ec1780ac49047f162754657f60eaa3f61b1d4f48ea4b55d39d4008a"
BASE = "9617a05946fc165416c1c69c937eaeb4d82f29871bd7f04a88413664c80cb738"
DIRECTORY_ROWS, APPROVED_ROWS = 7471, 2194
HOME, CENTER = "sp_home_trng_sprt_pd_sw", "prtnl_dlys_srvc_sw"
COLS = frozenset(("prvdr_num", "prvdr_type_id", "state_cd", "st_adr", "city_name", "zip_cd", HOME, CENTER))
STATES = {"Yes": "reported_yes", "No": "reported_no", "Not Available": "not_available"}
PAGES = (
    (3000, 576808, "9e5ae6a997d21f00295f12fa321617a68cd72a9111beafd68f592191ed207975"),
    (3000, 574908, "d34c81573fa73469640c98107b41b18e785257fce775d32f20eaa398b168d870"),
    (2659, 513271, "4677a5bf4539121d55a7c982f8dee5a43fde8f8517ffaa85f42fb3977b23336e"),
)
STATES_OFFLINE = {"reported_yes": 981, "reported_no": 1197, "not_available": 16}
JOINT_OFFLINE = {
    ("reported_yes", "reported_yes"): 111, ("reported_yes", "reported_no"): 870,
    ("reported_no", "reported_yes"): 15, ("reported_no", "reported_no"): 1182,
    ("not_available", "not_available"): 16,
}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def checked_json(raw, size, digest):
    require(type(raw) is bytes and 0 < len(raw) <= size and sha256(raw).hexdigest() == digest, "Exact input digest/size mismatch")
    def pairs(items):
        keys = dict(items)
        require(len(keys) == len(items), "Duplicate JSON key")
        return keys
    return json.loads(raw, object_pairs_hook=pairs)


def _project(pages, pins, directory, approved, expected_states, expected_joint):
    require(len(directory) > 0 and len(approved) > 0 and set(approved) <= set(directory), "Invalid approved cohort")
    require(type(pages) in (tuple, list) and len(pages) == len(pins), "Need exactly the bounded in-memory pages")
    rows_by_id = {}
    joint = Counter()
    last = ""
    for raw, (expected_rows, size, digest) in zip(pages, pins, strict=True):
        require(type(raw) is bytes and len(raw) == size, "Exact publisher page size changed")
        rows = checked_json(raw, size, digest)
        require(type(rows) is list and len(rows) == expected_rows, "Exact publisher page row count changed")
        for row in rows:
            require(type(row) is dict and row.keys() == COLS and all(type(v) is str for v in row.values()), "Unexpected source schema")
            ident = row["prvdr_num"]
            require(re.fullmatch(r"[A-Z0-9]{6}(?:[A-Z0-9]{4})?", ident) is not None and last < ident
                    and row["prvdr_type_id"] == "7", "Duplicate, unordered or non-ESRD source row")
            last = ident
            require(row[HOME] in STATES and row[CENTER] in STATES, "Unexpected service token")
            if ident not in approved:
                continue
            home, center = STATES[row[HOME]], STATES[row[CENTER]]
            require(corroboration(directory[ident], row) == "corroborated"
                    and approved[ident][CENTER]["state"] == center, "Approved identity or existing field drifted")
            rows_by_id[ident] = home
            joint[home, center] += 1
        del raw, rows
    require(set(rows_by_id) == set(approved) and Counter(rows_by_id.values()) == expected_states
            and joint == expected_joint, "Approved cohort/state reconciliation failed")
    return rows_by_id


def build_addendum(pages, directory_bytes, base_bytes):
    """Return canonical reviewed-candidate bytes; never log, write or activate."""
    directory = checked_json(directory_bytes, 1_129_911, DIRECTORY)
    base = checked_json(base_bytes, 451_056, BASE)
    require(directory["source"] == "dialysis" and directory["release"] == "2026-10-28"
            and directory["row_count"] == len(directory["records"]) == DIRECTORY_ROWS, "Directory contract changed")
    require(base["registry"] == "iqies" and base["period"] == PERIOD and base["source_sha256"] == SOURCE
            and base["dictionary_sha256"] == DICTIONARY and base["public_dialysis_sha256"] == DIRECTORY
            and len(base["records"]) == APPROVED_ROWS, "Approved baseline contract changed")
    directory_by_id = {r["ccn"]: r for r in directory["records"]}
    require(len(directory_by_id) == DIRECTORY_ROWS, "Nonunique approved directory")
    records = _project(pages, PAGES, directory_by_id, base["records"], STATES_OFFLINE, JOINT_OFFLINE)
    addendum = {"format_version": 1, "api_version": VERSION, "registry": "iqies", "period": PERIOD,
                "field": HOME, "source_sha256": SOURCE, "dictionary_sha256": DICTIONARY,
                "public_dialysis_sha256": DIRECTORY, "approved_evidence_sha256": BASE, "records": records}
    return (json.dumps(addendum, sort_keys=True, separators=(",", ":"))+"\n").encode("ascii")
