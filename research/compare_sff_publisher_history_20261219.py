#!/usr/bin/env python3
"""Compare two pinned CMS Special Focus publications; aggregate-only stdout."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from qualify_sff_publisher_edition_20261219 import (
    DIR_SHA, PDF_SHA, decision, digest, indexed_directory, parse, require,
)

OCT = (
    "b2857bf3cda8ac86da7e97f3fd9b2f3c5bad8fcadb229f6dc8cbf923c0059370",
    "October 28, 2026",
    "AABBBCDDDDDDDDD",
    (49,39,49,49,31,3,50,50,50,50,50,50,50,50,40),
    (51,53),
)

def memberships(rows, exact, states):
    found = defaultdict(set)
    covered = Counter()
    occurrence_keys = set()
    for table, state, ccn, page, ordinal in rows:
        require((page,ordinal) not in occurrence_keys, "Duplicate source occurrence locator")
        occurrence_keys.add((page,ordinal))
        require(table not in found[(state,ccn)], "Duplicate status within edition/key")
        found[(state,ccn)].add(table)
        covered[(table,decision(state,ccn,exact,states))] += 1
    return found, covered

def compare(before, after):
    overlap = before.keys() & after.keys()
    changes = Counter()
    for key in before.keys() | after.keys():
        old = "".join(sorted(before.get(key, ()))) or "not_listed"
        new = "".join(sorted(after.get(key, ()))) or "not_listed"
        changes[old+" -> "+new] += 1
    return {
        "previous_keys": len(before),
        "latest_keys": len(after),
        "union_keys": len(before.keys() | after.keys()),
        "keys_in_both_editions": len(overlap),
        "same_table_set_in_both": sum(before[k] == after[k] for k in overlap),
        "changed_table_set_in_both": sum(before[k] != after[k] for k in overlap),
        "previous_edition_only": len(before.keys() - after.keys()),
        "latest_edition_only": len(after.keys() - before.keys()),
        "table_set_comparison": dict(changes),
    }

def check_fixtures():
    before={("AA","000123"):{"A","D"},("AA","000456"):{"D"},("AA","000789"):{"D"}}
    after={("AA","000123"):{"A"},("AA","000456"):{"D"},("BB","000789"):{"D"}}
    x=compare(before,after)
    require(x["changed_table_set_in_both"]==1 and x["same_table_set_in_both"]==1, "Table-set fixture")
    require(x["table_set_comparison"]=={"AD -> A":1,"D -> D":1,"D -> not_listed":1,"not_listed -> D":1}, "Exact identity fixture")
    require(x["previous_edition_only"]==1 and x["latest_edition_only"]==1, "Not-listed fixture")
    try:
        memberships([("A","AA","000123",4,1),("A","AA","000123",5,1)],Counter(),{})
    except ValueError as e:
        require("Duplicate status" in str(e), "Unexpected rejection")
    else:
        raise ValueError("Duplicate status accepted")

def safe_counter(counter):
    out=defaultdict(dict)
    for (table,disposition),amount in counter.items():
        out[table][disposition]=amount
    return out

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("october_pdf","december_pdf","directory"):
        parser.add_argument(arg,type=Path)
    a=parser.parse_args()
    check_fixtures()
    digest(a.october_pdf,OCT[0]);digest(a.december_pdf,PDF_SHA)
    exact,states=indexed_directory(digest(a.directory,DIR_SHA))
    old_rows=parse(a.october_pdf,states,updated=OCT[1],sequence=OCT[2],expected_rows=OCT[3],first_column_x=OCT[4])
    new_rows=parse(a.december_pdf,states)
    before,previous=memberships(old_rows,exact,states)
    after,latest=memberships(new_rows,exact,states)
    result=compare(before,after)
    result.update({
        "source_dates":["2026-10-28","2026-12-02"],
        "source_pdf_sha256":[OCT[0],PDF_SHA],
        "directory_sha256":DIR_SHA,
        "previous_rows":len(old_rows),"latest_rows":len(new_rows),
        "previous_exact_directory_associations_by_table":safe_counter(previous),
        "latest_exact_directory_associations_by_table":safe_counter(latest),
        "output_scope":"aggregate publication difference only; not a certification or enforcement transition",
    })
    require(sum(result["table_set_comparison"].values())==result["union_keys"],"Comparison dropped exact keys")
    print(json.dumps(result,sort_keys=True,indent=2))

if __name__=="__main__":
    main()
