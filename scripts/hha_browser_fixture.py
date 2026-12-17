"""Exact browser fixture for the currently admitted CMS home-health edition."""
import hashlib
import json

HHA_MANIFEST = "5f9b09fa60bec68d849215a0a2fd01cb89893220a4664b1e483079fa03cb2243"
HHA_STATE = "SD"
HHA_ORDINALS = (88133, 88112, 130155)


def read_hha_browser_fixture(read_bytes):
    """Select the same fixture as the previous ordered scan, without probing nine unrelated shards."""
    raw = read_bytes("manifest.json")
    if hashlib.sha256(raw).hexdigest() != HHA_MANIFEST:
        raise ValueError("HHA browser fixture manifest edition changed")
    manifest = json.loads(raw)
    if (len(manifest["shards"]), manifest["summary"]["source_observations"],
            len(manifest["source"]["fields"])) != (55, 134770, 30):
        raise ValueError("HHA browser fixture manifest shape changed")
    info = manifest["shards"][HHA_STATE]
    raw = read_bytes(f"shards/{HHA_STATE}.json")
    if len(raw) != info["bytes"] or hashlib.sha256(raw).hexdigest() != info["sha256"]:
        raise ValueError("HHA browser fixture shard does not match its manifest")
    rows = json.loads(raw)["rows"]
    if len(rows) != info["rows"] or any(len(x) != 30 or x[1] != HHA_STATE for x in rows):
        raise ValueError("HHA browser fixture shard shape or jurisdiction changed")
    selected = [[x for x in rows if x[0] == ordinal] for ordinal in HHA_ORDINALS]
    if any(len(group) != 1 for group in selected):
        raise ValueError("HHA browser fixture ordinal missing or duplicated")
    linked, unresolved, unlinked = (group[0] for group in selected)
    if not (linked[27] is True and linked[4] == "437019" and linked[24] == "nonmemo_tag"
            and unresolved[24] == "unresolved_tag_kind"
            and unlinked[4] is None and unlinked[27] is False):
        raise ValueError("HHA browser fixture no longer exercises the required cases")
    return manifest, HHA_STATE, rows, linked, unresolved, unlinked
