"""Pure offline canonical projection of counts; never requests or writes ZIP rows."""
from collections import Counter
from hashlib import sha256
import csv
import io
import json

from scripts import qualify_national_hospice_service_zips as s
from scripts import hospice_zip_transport_guard as guard

SOURCE_SHA="0e53dd46581968b23d11bd2e2a04ea8a62c33d5cd4396b0424ddc3aff0c54598"
COUNTS={"source_rows":278274,"public_directory_clean_matched_providers":5790,
        "public_directory_clean_provider_unique_zip_rows":258138,
        "public_directory_never_seen":680,"source_duplicate_literal_rows_all_scopes":0,
        "public_directory_with_match_but_contested":0,"public_directory_seen_but_without_eligible_zip":0}


def build(raw,directory,proof,before,after,*,pins=s.EXACT,body_sha=SOURCE_SHA,expected=COUNTS):
    s.require(type(raw) is bytes and len(raw)==pins.size and sha256(raw).hexdigest()==body_sha,
              "Known November national source digest drift")
    audit=guard.finish(raw,directory,proof,before,after,pins)
    s.require(all(audit[k]==n for k,n in expected.items()),"National count/cohort replay drift")
    ids=s.directory_rows(directory,pins)
    r=csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True)
    s.require(tuple(next(r))==s.HEADERS,"Unexpected source fields")
    counts=Counter()
    for state,ccn,zipcode in r:
        if ccn not in ids:
            continue
        s.require(ids[ccn]==state and s.ZIP5.fullmatch(zipcode) is not None,"Matched record no longer exact")
        counts[ccn]+=1
    s.require(len(counts)==expected["public_directory_clean_matched_providers"]
              and sum(counts.values())==expected["public_directory_clean_provider_unique_zip_rows"]
              and counts[s.TARGET]==s.TARGET_ZIPS,"Final count-only output reconciliation failed")
    out={"format_version":1,"dataset":"95rg-2usp","publisher_release":s.RELEASE,"publisher_modified":s.MODIFIED,
         "source_sha256":body_sha,"public_hospice_directory_sha256":pins.directory_sha,"source_rows":audit["source_rows"],
         "qualified_provider_count":len(counts),"qualified_distinct_provider_zip_rows":sum(counts.values()),
         "unmatched_directory_count":len(ids)-len(counts),"records":dict(counts)}
    return (json.dumps(out,sort_keys=True,separators=(",",":"))+chr(10)).encode("ascii")
