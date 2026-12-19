#!/usr/bin/env python3
"""Offline, edition-specific FDA directory locator for an exact CMS hospital key."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

from qualify_fda_mqsa_directory_20261219 import (
    CMS_RELEASE, CMS_SHA, FDA_SHA, TEXT_SHA, fields, loc, match, need, pin, words,
)

KEY = re.compile(r"([A-Z]{2}):([A-Z0-9]{6})\Z")
SOURCE = "https://www.accessdata.fda.gov/premarket/ftparea/public.zip"

def inputs(fda, cms):
    pin(fda, FDA_SHA)
    pin(cms, CMS_SHA)
    with ZipFile(BytesIO(fda)) as z:
        need(z.namelist() == ["public.txt"], "Unexpected FDA archive contents")
        member = z.read("public.txt")
    pin(member, TEXT_SHA)
    facts = json.loads(cms)
    hospital = facts["records"]
    need(facts["source"] == "hospital" and facts["release"] == CMS_RELEASE
         and facts["row_count"] == len(hospital) == 5435, "Unexpected CMS scope")
    need(len(fields(member)) == 9136, "Unexpected FDA scope")
    return member, hospital

class DossierLocator:
    def __init__(self, member, hospitals):
        self.hospitals = {}
        self.fda_at, self.cms_at = defaultdict(list), defaultdict(list)
        self.hospital_rows = hospitals
        self.fda_rows = fields(member)
        chunks = member.splitlines(keepends=True)
        need(len(chunks) == len(self.fda_rows), "Not one physical line for each record")
        self.member_sha = sha256(member).hexdigest()
        offset = 0
        for i, (row, chunk) in enumerate(zip(self.fda_rows, chunks), 1):
            key = loc(" ".join(row[1:4]), row[4], row[5], row[6])
            need(key is not None, "Invalid FDA source location")
            self.fda_at[key].append((row, i, offset, len(chunk), sha256(chunk).hexdigest()))
            offset += len(chunk)
        need(offset == len(member), "Incomplete FDA member")
        for h in hospitals:
            key = h["state"] + ":" + h["ccn"]
            need(KEY.fullmatch(key) is not None and key not in self.hospitals,
                 "Invalid or duplicate CMS provider key")
            address = loc(h["address"], h["city"], h["state"], h["zip"])
            self.hospitals[key] = (h, address)
            if address is not None:
                self.cms_at[address].append(key)

    def read(self, provider):
        out = {"locator": None, "same_facility_verified": False,
               "current_certification_verified": False}
        if not isinstance(provider, str) or KEY.fullmatch(provider) is None:
            return dict(out, status="invalid_provider_identity")
        if provider not in self.hospitals:
            return dict(out, status="provider_not_in_pinned_directory")
        h, a = self.hospitals[provider]
        if a is None:
            return dict(out, status="missing_exact_cms_location")
        near = self.fda_at.get(a, ())
        if not near:
            return dict(out, status="no_exact_fda_location_in_this_edition")
        if len(near) != 1 or len(self.cms_at[a]) != 1:
            return dict(out, status="ambiguous_reported_location")
        row, line, offset, length, digest = near[0]
        if row[6][5:] and h["zip"][5:] and row[6] != h["zip"]:
            return dict(out, status="conflicting_published_zip_plus_four")
        if words(row[0]) != words(h["name"]):
            return dict(out, status="unique_location_different_recorded_name")
        return dict(out, status="exact_location_and_name_candidate_only",
                    locator={"publisher_archive": SOURCE, "member": "public.txt",
                             "member_sha256": self.member_sha, "line_1_based": line,
                             "byte_offset_0_based": offset, "byte_length": length,
                             "line_sha256": digest})

def check(member, hospitals):
    index = DossierLocator(member, hospitals)
    counts = Counter()
    seen = set()
    exact_lines = member.splitlines(keepends=True)
    for h in hospitals:
        key = h["state"] + ":" + h["ccn"]
        result = index.read(key)
        counts[result["status"]] += 1
        need(not result["same_facility_verified"] and not result["current_certification_verified"],
             "Unproven equivalence or certification")
        locat = result["locator"]
        if not locat:
            continue
        num = locat["line_1_based"]
        offset = locat["byte_offset_0_based"]
        chunk = member[offset:offset + locat["byte_length"]]
        need(chunk == exact_lines[num - 1] and sha256(chunk).hexdigest() == locat["line_sha256"]
             and locat["member_sha256"] == TEXT_SHA and num not in seen,
             "The exact one-to-one locator failed independent read-back")
        seen.add(num)
        source, = fields(chunk)
        need(words(source[0]) == words(h["name"])
             and loc(" ".join(source[1:4]), source[4], source[5], source[6])
             == loc(h["address"], h["city"], h["state"], h["zip"]), "Returned the wrong occurrence")
    expected, _, _ = match(index.fda_rows, hospitals)
    need(len(seen) == expected["unique_location_and_recorded_name_candidate_only"] == 609,
         "Difference from retained FDA-first reverse audit")
    need(counts["unique_location_different_recorded_name"] ==
         expected["unique_location_different_recorded_name"], "Inconsistent mismatched name count")
    neg = 0
    def eq(x, y):
        nonlocal neg
        need(x == y, "Negative-control mismatch")
        neg += 1
    for bad in (None, "99:111111", "AA:00123", "aa:001234", "AA:001234 ", "AA:001234\n"):
        eq(index.read(bad)["status"], "invalid_provider_identity")
    eq(index.read("AA:999999")["status"], "provider_not_in_pinned_directory")
    try:
        DossierLocator(member, [hospitals[0], hospitals[0]])
    except ValueError:
        neg += 1
    else:
        raise AssertionError("duplicate provider accepted")
    return {"cms_keys_checked": len(hospitals), "candidate_line_readbacks": len(seen),
            "reverse_provider_dispositions": counts, "negative_controls": neg,
            "verified_same_facility_links": 0, "verified_current_certifications": 0,
            "application_admitted": False}

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("fda_zip", type=Path)
    cli.add_argument("cms_directory", type=Path)
    cli.add_argument("--provider")
    a = cli.parse_args()
    member, hospital = inputs(a.fda_zip.read_bytes(), a.cms_directory.read_bytes())
    if a.provider is not None:
        out = DossierLocator(member, hospital).read(a.provider)
    else:
        out = check(member, hospital)
    print(json.dumps(out, sort_keys=True, indent=2))

if __name__ == "__main__":
    main()
