"""Reconcile the released withheld CCN cohort without printing, writing or exporting any rows."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import urlopen

PIN = "222096b1bf7cfbfcb37c4c6375d6ba686c6e3ccdd7af47c542bfb91ad34d621a"
API = "https://data.cms.gov/provider-data/api/1/datastore/query/xubh-q36u/0"
QUERY = {
    "conditions[0][property]": "facility_id",
    "conditions[0][value]": "F",
    "conditions[0][operator]": "contains",
    "limit": 165,  # One more than the exact expected cohort: do not go to a further page.
    "properties[0]": "facility_id",
    "properties[1]": "hospital_type",
}
TYPES = ("Acute Care - Veterans Administration", "Acute Care - Department of Defense")


def local_cohort(raw):
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise ValueError("Released projection checksum changed")
    s = json.loads(raw)
    rows = s["records"]
    ids = [x["ccn"] for x in rows]
    if s["source"] != "hospital" or s["release"] != "2026-11-12" or s["row_count"] != 5435:
        raise ValueError("Unexpected directory scope")
    if len(ids) != 5435 or len(set(ids)) != 5435:
        raise ValueError("Directory is missing or has duplicate identifiers")
    numeric = sum(re.fullmatch(r"[0-9]{6}", x) is not None for x in ids)
    withheld = {x for x in ids if re.fullmatch(r"[0-9]{5}F", x)}
    if numeric != 5271 or len(withheld) != 164 or numeric + len(withheld) != len(ids):
        raise ValueError("Unexpected identifier shape partition")
    return withheld, {"numeric": numeric, "literal_f_suffix_held": len(withheld), "directory_sha256": PIN}


def corroborate(d, expected):
    rows = d["results"]
    if d["count"] != len(expected) or len(rows) != len(expected):
        raise ValueError("Unexpected CMS query result count")
    if any(set(r) != {"facility_id", "hospital_type"} for r in rows):
        raise ValueError("Unexpected CMS projection")
    ids = [r["facility_id"] for r in rows]
    if len(set(ids)) != len(expected) or set(ids) != expected:
        raise ValueError("Exact literal membership did not match")
    counts = Counter(r["hospital_type"] for r in rows)
    if set(counts) != set(TYPES):
        raise ValueError("Unrecognized or missing publisher type")
    return {"exact_membership": True, "returned_count": len(rows), "counts": dict(counts)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--directory", type=Path, required=True)
    p.add_argument("--corroborate-cms-types", action="store_true",
                   help="Run one read-only bounded request of the official two-field CMS API projection")
    args = p.parse_args()
    try:
        expected, result = local_cohort(args.directory.read_bytes())
        if args.corroborate_cms_types:
            with urlopen(API + "?" + urlencode(QUERY), timeout=24) as response:
                body = response.read(524289)
            if len(body) > 524288:
                raise ValueError("Response exceeded 512 KiB")
            result["publisher_subtypes"] = corroborate(json.loads(body), expected)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (ValueError, OSError, KeyError, TypeError, AttributeError):
        p.exit(2, "Cohort qualification failed; no rows or counts emitted.\n")


if __name__ == "__main__":
    main()
