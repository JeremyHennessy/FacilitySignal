"""Exact browser fixture for the currently admitted CMS home-health edition."""
import hashlib
import json
import re
from urllib.parse import urljoin, urlsplit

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


def national_hha_request_failures(events, base, jurisdictions):
    """Keep only transport outcomes for the admitted, same-origin HHA manifest and shards."""
    return national_qcor_request_failures(events, base, jurisdictions, "hha")


def national_qcor_request_failures(events, base, jurisdictions, dataset):
    """The two admitted national QCOR paths are explicit; never accept a caller-supplied path."""
    pack = {"hha": "cms-qcor-hha-factual", "hospice": "cms-qcor-hospice"}[dataset]
    root = urlsplit(urljoin(base, f"../web/{pack}/"))
    allowed = {"manifest.json"} | {f"shards/{state}.json" for state in jurisdictions
                                  if re.fullmatch(r"[A-Z]{2}", state)}
    result = []
    for event in events:
        url = urlsplit(event["path"])
        if (url.scheme, url.netloc) != (root.scheme, root.netloc) or not url.path.startswith(root.path):
            continue
        path = url.path[len(root.path):]
        if path not in allowed:
            continue
        status, failure = event.get("status"), event.get("failure")
        if type(status) is int and 400 <= status <= 599:
            result.append({"path": path, "status": status})
        elif failure is not None:
            code = failure if isinstance(failure, str) and re.fullmatch(r"net::ERR_[A-Z0-9_]+", failure) else "request_failed"
            result.append({"path": path, "failure": code})
    return result[-20:]
