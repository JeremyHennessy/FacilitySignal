"""Confirm lossless recovery of the two October 2026 source members in memory.

Read only the verified projection, companion and context. No ZIP dependency,
row file, upload, network access or permission to serve reconstructed rows.
"""
import argparse
from collections import Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import re

from scripts import nursing_original_field_projection as origin
from scripts.verify_nursing_original_indicator_candidate import (
    BASE, BASE_PIN, CANDIDATE_PIN, MEMBERS, FIELDS, demand,
)

FIRST = ("CMS Certification Number (CCN)", "Provider Name", "Provider Address",
         "City/Town", "State", "ZIP Code", "Survey Date")
BODY = ("Survey Type", "Deficiency Prefix", "Deficiency Category", "Deficiency Tag Number")
LAST = ("Deficiency Description", "Scope Severity Code", "Deficiency Corrected",
        "Correction Date", *FIELDS, "Location", "Processing Date")
COLUMNS = {
    "health_citations": (*FIRST, "Survey Footnote", *BODY, *LAST),
    "fire_citations": (*FIRST, *BODY, "Tag Version", *LAST),
}
SIZES = {"health_citations":165372053, "fire_citations":69355711}


def literal_fields(family, provider, base, context):
    """Reassemble without trimming text, filling dates or converting source identifiers."""
    day, kind, tag, category, desc, severity, correction, _, corrected, status = base
    demand(re.fullmatch("[A-Z][0-9]{4}", tag), "unrecognized tag shape")
    demand((corrected is None and status == "blank") or
           (type(corrected) is str and status in ("on_or_before_release","after_release")),
           "lossy date cannot be reconstructed")
    if corrected:
        demand((date.fromisoformat(corrected) > date(2026,10,28)) == (status == "after_release"),
               "correction date flag")
    row = {"CMS Certification Number (CCN)":provider["ccn"], "Provider Name":provider["name"],
           "State":provider["state"],"Survey Date":day,"Survey Type":kind,"Deficiency Prefix":tag[0],
           "Deficiency Category":category,"Deficiency Tag Number":tag[1:],"Deficiency Description":desc,
           "Scope Severity Code":severity,"Deficiency Corrected":correction or "","Correction Date":corrected or ""}
    demand(len(context) == 12 and not row.keys() & context.keys(), "ambiguous context")
    row.update(context)
    demand(set(row) == set(COLUMNS[family]) and all(type(v) is str for v in row.values()), "literal fields")
    return tuple(row[k] for k in COLUMNS[family])


def line(fields, header=False):
    """Publisher-specific bytes for hashing only. Not a spreadsheet export."""
    demand(len(fields) == 24, "original field width")
    cells = ['"'+v.replace('"','""')+'"' if header or i<6 or any(c in v for c in ',"\r\n') else v
             for i,v in enumerate(fields)]
    return (",".join(cells)+"\r\n").encode("utf-8")


def verify(projection, family):
    _, pin, count = MEMBERS[family]
    encoded = [None] * (count + 1)
    encoded[0] = line(COLUMNS[family], header=True)
    dates, combinations, disputes = Counter(), Counter(), Counter()
    for bucket, meta in sorted(projection.base["shards"].items()):
        base = origin.pinned_json(BASE/"shards"/(bucket+".json"),meta)
        source = origin.pinned_json(projection.candidate/"shards"/(bucket+".json"),
                                    projection.manifest["shards"][bucket])
        demand(source["bucket"] == base["bucket"] == bucket and
               source["records"].keys() == base["records"].keys(), "membership changed")
        for ccn, data in base["records"].items():
            provider = projection.providers[ccn]
            for row, literal in zip(data[family], source["records"][ccn][family], strict=True):
                context = origin.omitted_fields(provider, projection.positions, family, literal)
                ordinal = literal[0]
                demand(encoded[ordinal] is None, "duplicate position")
                encoded[ordinal] = line(literal_fields(family,provider,row,context))
                dates[row[9]] += 1
                combinations["".join(literal[2:5])] += 1
                disputes["".join(literal[5:7])] += 1
    h = hashlib.sha256()
    n = 0
    for b in encoded:
        demand(b is not None, "absent original position")
        h.update(b)
        n += len(b)
    demand(n == SIZES[family] and h.hexdigest() == pin, "whole source member drift")
    return dict(rows=count, fields=24, cells=count*24, bytes=n, sha256=h.hexdigest(),
                correction_dates=dict(dates),standard_complaint_infection=dict(combinations),idr_iidr=dict(disputes))


def check(companion, sidecar):
    p = origin.OriginalFieldProjection(companion, sidecar)
    return dict(status="EXACT_CSV_MEMBER_BYTES_REPRODUCED_PRIVATE_ONLY",edition="2026-10-28",
                base_pack_sha256=BASE_PIN, companion_manifest_sha256=CANDIDATE_PIN,
                context_sha256=origin.digest(sidecar.read_bytes()),
                families={f:verify(p,f) for f in MEMBERS},raw_exports=0,azure_writes=0,
                publisher_downloads=0,public_serving_allowed=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("companion",type=Path)
    parser.add_argument("sidecar",type=Path)
    opts = parser.parse_args()
    print(json.dumps(check(opts.companion,opts.sidecar),sort_keys=True,indent=2))
