"""Bounded, aggregate-only diagnosis of the CMS update metadata candidate guard.

Read the exact retained archive once. No source literals, row identifiers,
narratives, candidate rows, publisher access, Azure writes or public promotion.
The existing candidate guard remains unchanged.
"""
import argparse
from collections import Counter
from contextlib import closing
import json
import os
from pathlib import Path
import re
import tempfile

import azure_national_archive as a
from build_combined import require, readonly, sha
from scripts import archive_cms_hospital_reference_hcahps as h
from scripts import build_cms_held_factual_candidate as candidate
from scripts import qualify_cms_hospital_held_fields as held

SAFE = ("", "Hospital.csv", "12-Nov-26")
FIELD_NAMES = ("location", "filename", "date")
PUNCTUATION = {
    "apostrophe": "'", "colon": ":", "semicolon": ";",
    "equals": "=", "hash": "#", "percent": "%", "at_sign": "@",
    "backslash": "\\", "question": "?", "exclamation": "!",
    "curly_braces": "{}", "double_quote": '"', "asterisk": "*",
    "unicode_dash": "\u2010\u2011\u2012\u2013\u2014",
    "unicode_quote": "\u2018\u2019\u201c\u201d",
}
ALLOWED = " ._()-&,/[]+"


def accepted(values):
    try:
        candidate.update_guard(values)
        return True
    except ValueError:
        return False


def filename_reasons(value):
    reasons = set()
    if not 0 < len(value) <= 240 or not value.strip():
        reasons.add("blank_or_length")
    if ".." in value:
        reasons.add("consecutive_periods")
    for name, pattern in held.PATTERNS.items():
        if re.search(pattern, value):
            reasons.add("pattern_" + name)
    bad = {c for c in value if not c.isalnum() and c not in ALLOWED}
    if bad:
        reasons.add("disallowed_character")
        recognized = set()
        for name, chars in PUNCTUATION.items():
            hit = bad.intersection(chars)
            if hit:
                reasons.add("character_" + name)
                recognized.update(hit)
        if any(c.isspace() for c in bad):
            reasons.add("character_other_whitespace")
            recognized.update(c for c in bad if c.isspace())
        if bad - recognized:
            reasons.add("character_other")
    return reasons


def profile(rows):
    require(accepted(SAFE), "synthetic guard control")
    counts = {name: Counter({"pass": 0, "fail": 0}) for name in FIELD_NAMES}
    reasons, joint = Counter(), Counter({"pass": 0, "fail": 0})
    n = 0
    for values in rows:
        require(len(values) == 3 and all(type(v) is str for v in values),
                "metadata shape")
        n += 1
        outcomes = []
        for i, name in enumerate(FIELD_NAMES):
            isolated = list(SAFE)
            isolated[i] = values[i]
            ok = accepted(isolated)
            outcomes.append(ok)
            counts[name]["pass" if ok else "fail"] += 1
        whole = accepted(values)
        require(whole == all(outcomes), "isolated guard parity")
        joint["pass" if whole else "fail"] += 1
        flags = filename_reasons(values[1])
        require(bool(flags) == (not outcomes[1]), "filename predicate parity")
        reasons.update(flags)
    require(all(sum(v.values()) == n for v in counts.values())
            and sum(joint.values()) == n, "aggregate population")
    return {"rows": n, "field_guard_counts": {k: dict(v) for k,v in counts.items()},
            "whole_guard_counts": dict(joint),
            "filename_failure_reason_counts": dict(sorted(reasons.items())),
            "reason_counts_may_overlap": True}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--receipt", type=Path, required=True)
    args = p.parse_args()
    try:
        require(not args.receipt.exists()
                and not args.receipt.resolve().is_relative_to(candidate.ROOT),
                "fresh external receipt")
        pin = candidate.proof("updates")
        a.run_key(os.environ)
        os.umask(0o077)
        store = h.storage.SourceAzure(os.environ)
        try:
            store.private()
            national = h.storage.national_manifest(store)
            with tempfile.TemporaryDirectory(prefix="cms-update-guard-") as td:
                root = Path(td)
                rec = h.restore(store, national, held.UPDATES, pin["source"], root, set())
                require(rec["summary"]["projected_rows_sha256"] == pin["literal"]
                        and {f["path"]: f["sha256"] for f in rec["files"]}
                        == {"projection.sqlite3": pin["db"], "audit.json": pin["audit"]},
                        "exact archive pins")
                dbpath = root / "restored.sqlite3"
                fields = h.scope(held.UPDATES)[2]
                withheld = fields.index(candidate.FAMILIES["updates"][1])
                with closing(readonly(dbpath)) as db:
                    def rows():
                        for row in h.table_read(db):
                            v = h.validate_row(held.UPDATES, row, set())
                            yield v[:withheld] + v[withheld+1:]
                    result = profile(rows())
                require(result["rows"] == pin["rows"] and sha(dbpath) == pin["db"],
                        "source population and unchanged archive")
            h.ext.unchanged(store, national)
        finally:
            store.close()
        result.update(status="PASS", dataset=held.UPDATES, source_sha256=pin["source"],
                      private_literal_sha256=pin["literal"], projection_sha256=pin["db"],
                      publisher_downloads=0, azure_writes=0, public_promotion=False,
                      hold_lifted=False, candidate_guard_changed=False)
        with args.receipt.open("xb") as out:
            out.write(a.encode(result))
        print("CMS_UPDATE_GUARD_EVIDENCE", json.dumps(result, sort_keys=True))
    except Exception:
        p.exit(1, "CMS update guard evidence stopped; no source values emitted.\n")


if __name__ == "__main__":
    main()
